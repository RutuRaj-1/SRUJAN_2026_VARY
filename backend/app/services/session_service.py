"""Server-verified guest session creation, resumption, update, and deletion service."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any

from app.exceptions import DocumentNotFoundError, RepositoryAccessError
from app.repositories.base import (
    BatchOperation,
    DocumentRepository,
    QueryFilter,
    QueryOptions,
)
from app.repositories.firestore import MAX_FIRESTORE_BATCH_SIZE
from app.repositories.validated_store import ValidatedFirestoreStore
from app.schemas.session import SessionDoc
from app.schemas.session_api import (
    SessionCreateRequest,
    SessionCreateResponse,
    SessionDeleteResponse,
    SessionPublicView,
    SessionUpdateRequest,
)
from app.security.boundary import AccessContext, validate_identifier

_GUEST_SESSION_TTL = timedelta(days=7)


class SessionExpiredError(RepositoryAccessError):
    """Raised when a session's expiry timestamp has passed."""


def hash_guest_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a guest session bearer token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_guest_token(raw_token: str, expected_hash: str | None) -> bool:
    """Verify raw guest bearer token in constant time against stored SHA-256 hash."""
    if not raw_token or not expected_hash:
        return False
    candidate_hash = hash_guest_token(raw_token)
    return hmac.compare_digest(candidate_hash, expected_hash)


def _to_public_view(session: SessionDoc, confirmed_facts_count: int = 0) -> SessionPublicView:
    return SessionPublicView(
        id=session.id,
        owner_id=session.owner_id,
        locale=session.locale,
        voice_output_enabled=session.voice_output_enabled,
        consent_accepted=session.consent_accepted,
        active_stage=session.active_stage,
        confirmed_need_query=session.confirmed_need_query,
        confirmed_domain_id=session.confirmed_domain_id,
        confirmed_state_code=session.confirmed_state_code,
        candidate_scheme_ids=session.candidate_scheme_ids,
        candidate_scheme_version_ids=session.candidate_scheme_version_ids,
        skipped_fact_keys=session.skipped_fact_keys,
        selected_scheme_id=session.selected_scheme_id,
        selected_scheme_version_id=session.selected_scheme_version_id,
        active_plan_id=session.active_plan_id,
        confirmed_facts_count=confirmed_facts_count,
        created_at=session.created_at,
        updated_at=session.updated_at,
        expires_at=session.expires_at,
    )


class GuestSessionService:
    """Manages Firestore-backed guest citizen sessions with server-enforced ownership."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository
        self._store = ValidatedFirestoreStore(repository)

    def create_guest_session(self, payload: SessionCreateRequest) -> SessionCreateResponse:
        """Mint a random session ID & guest bearer token, store its hash, and return view."""
        session_id = f"sess_{secrets.token_hex(12)}"
        raw_token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        expires_at = now + _GUEST_SESSION_TTL

        session_doc = SessionDoc(
            id=session_id,
            owner_id=None,
            guest_token_hash=hash_guest_token(raw_token),
            locale=payload.locale,
            voice_output_enabled=payload.voice_output_enabled,
            consent_accepted=payload.consent_accepted,
            active_stage=payload.active_stage,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
        )
        context = AccessContext(actor_role="citizen", session_id=session_id)
        created = self._store.create_scoped_record("sessions", session_doc, context)
        return SessionCreateResponse(
            session=_to_public_view(created, confirmed_facts_count=0),
            guest_token=raw_token,
        )

    def _load_and_verify(
        self,
        session_id: str,
        guest_token: str,
    ) -> tuple[SessionDoc, AccessContext, int]:
        validate_identifier(session_id, "session.id")
        context = AccessContext(actor_role="citizen", session_id=session_id)
        session = self._store.get_scoped_record("sessions", session_id, SessionDoc, context)
        if session is None:
            raise DocumentNotFoundError(f"Session '{session_id}' was not found.")
        if not verify_guest_token(guest_token, session.guest_token_hash):
            raise RepositoryAccessError("Unauthorized: invalid session credentials.")
        if session.expires_at <= datetime.now(timezone.utc):
            raise SessionExpiredError("Session has expired. Please start a new session.")

        fact_docs = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_id)]),
        )
        confirmed_count = sum(1 for item in fact_docs if item.get("confirmed") is True)
        return session, context, confirmed_count

    def get_verified_session(self, session_id: str, guest_token: str) -> SessionPublicView:
        """Resume and verify caller ownership of an existing guest session."""
        session, _, confirmed_count = self._load_and_verify(session_id, guest_token)
        return _to_public_view(session, confirmed_facts_count=confirmed_count)

    def get_verified_session_with_context(
        self, session_id: str, guest_token: str
    ) -> tuple[SessionDoc, AccessContext]:
        """Verify caller ownership and return internal SessionDoc and scoped AccessContext."""
        session, context, _ = self._load_and_verify(session_id, guest_token)
        return session, context

    def update_verified_session(
        self,
        session_id: str,
        guest_token: str,
        payload: SessionUpdateRequest,
    ) -> SessionPublicView:
        """Update locale/preferences/stage while preserving existing journey state & facts."""
        current, context, confirmed_count = self._load_and_verify(session_id, guest_token)
        now = datetime.now(timezone.utc)

        updates: dict[str, Any] = {"updated_at": now.isoformat()}
        if payload.locale is not None:
            updates["locale"] = payload.locale
        if payload.voice_output_enabled is not None:
            updates["voice_output_enabled"] = payload.voice_output_enabled
        if payload.consent_accepted is not None:
            updates["consent_accepted"] = payload.consent_accepted
        if payload.active_stage is not None:
            updates["active_stage"] = payload.active_stage
        fields_set = payload.model_fields_set
        if "confirmed_need_query" in fields_set:
            updates["confirmed_need_query"] = (
                payload.confirmed_need_query.strip() or None
                if payload.confirmed_need_query is not None
                else None
            )
        if "confirmed_domain_id" in fields_set:
            updates["confirmed_domain_id"] = payload.confirmed_domain_id
        if "confirmed_state_code" in fields_set:
            updates["confirmed_state_code"] = payload.confirmed_state_code
        if payload.candidate_scheme_ids is not None:
            updates["candidate_scheme_ids"] = list(dict.fromkeys(payload.candidate_scheme_ids))[:10]
        if payload.candidate_scheme_version_ids is not None:
            updates["candidate_scheme_version_ids"] = list(
                dict.fromkeys(payload.candidate_scheme_version_ids)
            )[:10]
        if payload.skipped_fact_keys is not None:
            updates["skipped_fact_keys"] = list(dict.fromkeys(payload.skipped_fact_keys))[:64]
        if "selected_scheme_id" in fields_set:
            updates["selected_scheme_id"] = payload.selected_scheme_id
        if "selected_scheme_version_id" in fields_set:
            updates["selected_scheme_version_id"] = payload.selected_scheme_version_id

        merged_dict = {**current.model_dump(mode="json"), **updates}
        SessionDoc.model_validate(merged_dict)
        updated_raw = self._repo.update("sessions", session_id, updates, context)
        updated_doc = SessionDoc.model_validate(updated_raw)
        return _to_public_view(updated_doc, confirmed_facts_count=confirmed_count)

    def delete_verified_session(
        self,
        session_id: str,
        guest_token: str,
    ) -> SessionDeleteResponse:
        """Verify ownership and purge session plus all child facts/checks/evaluations/plans/events."""
        _, context, _ = self._load_and_verify(session_id, guest_token)
        child_collections = (
            "facts",
            "document_checks",
            "evaluations",
            "plans",
            "plan_tasks",
            "status_events",
            "conversation_turns",
        )
        ops: list[BatchOperation] = []
        for col in child_collections:
            rows = self._repo.query(
                col,
                context,
                QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_id)]),
            )
            for row in rows:
                doc_id = row.get("id")
                if isinstance(doc_id, str) and doc_id:
                    ops.append(BatchOperation(op="delete", collection=col, doc_id=doc_id))
        ops.append(BatchOperation(op="delete", collection="sessions", doc_id=session_id))

        for idx in range(0, len(ops), MAX_FIRESTORE_BATCH_SIZE):
            self._repo.batch_write(ops[idx : idx + MAX_FIRESTORE_BATCH_SIZE], context)

        return SessionDeleteResponse(deleted=True, session_id=session_id)
