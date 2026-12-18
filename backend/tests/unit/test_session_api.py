"""Unit tests for Prompt 11 guest session API ownership, token verification, and preservation."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.api.v1.sessions import get_session_service
from app.config import Settings
from app.exceptions import DocumentNotFoundError
from app.main import create_app
from app.repositories.base import BatchOperation, DocumentRepository, QueryOptions, TransactionSession
from app.security.boundary import AccessContext, authorize_collection_access
from app.services.session_service import GuestSessionService


class _InMemoryRepo(DocumentRepository):
    """Lightweight in-memory repository enforcing citizen access boundaries for unit tests."""

    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "sessions": {},
            "facts": {},
        }

    def create(
        self,
        collection: str,
        doc_id: str,
        data: dict[str, Any],
        context: AccessContext,
    ) -> dict[str, Any]:
        rec_session = doc_id if collection == "sessions" else data.get("session_id")
        authorize_collection_access(context, collection, "write", record_session_id=rec_session)
        store = self.docs.setdefault(collection, {})
        store[doc_id] = dict(data)
        return {"id": doc_id, **store[doc_id]}

    def get(
        self,
        collection: str,
        doc_id: str,
        context: AccessContext,
    ) -> dict[str, Any] | None:
        authorize_collection_access(context, collection, "read")
        raw = self.docs.get(collection, {}).get(doc_id)
        if raw is None:
            return None
        rec_session = doc_id if collection == "sessions" else raw.get("session_id")
        authorize_collection_access(
            context,
            collection,
            "read",
            record_session_id=rec_session,
            record_owner_id=raw.get("owner_id"),
        )
        return {"id": doc_id, **raw}

    def update(
        self,
        collection: str,
        doc_id: str,
        updates: dict[str, Any],
        context: AccessContext,
    ) -> dict[str, Any]:
        authorize_collection_access(context, collection, "write")
        store = self.docs.get(collection, {})
        if doc_id not in store:
            raise DocumentNotFoundError(f"{doc_id} not found")
        rec_session = doc_id if collection == "sessions" else store[doc_id].get("session_id")
        authorize_collection_access(
            context,
            collection,
            "write",
            record_session_id=rec_session,
            record_owner_id=store[doc_id].get("owner_id"),
        )
        store[doc_id].update(updates)
        return {"id": doc_id, **store[doc_id]}

    def delete(self, collection: str, doc_id: str, context: AccessContext) -> bool:
        authorize_collection_access(context, collection, "write")
        store = self.docs.get(collection, {})
        if doc_id not in store:
            return False
        rec_session = doc_id if collection == "sessions" else store[doc_id].get("session_id")
        authorize_collection_access(context, collection, "write", record_session_id=rec_session)
        del store[doc_id]
        return True

    def query(
        self,
        collection: str,
        context: AccessContext,
        options: QueryOptions | None = None,
    ) -> list[dict[str, Any]]:
        authorize_collection_access(context, collection, "read")
        items = list(self.docs.get(collection, {}).items())
        out: list[dict[str, Any]] = []
        for doc_id, data in items:
            if collection != "sessions" and context.actor_role == "citizen":
                if data.get("session_id") != context.session_id:
                    continue
            out.append({"id": doc_id, **data})
        return out

    def batch_write(self, operations: list[BatchOperation], context: AccessContext) -> int:
        count = 0
        for op in operations:
            if op.op == "delete":
                if self.delete(op.collection, op.doc_id, context):
                    count += 1
            elif op.op == "create" and op.data is not None:
                self.create(op.collection, op.doc_id, op.data, context)
                count += 1
            elif op.op == "set" and op.data is not None:
                self.docs.setdefault(op.collection, {})[op.doc_id] = dict(op.data)
                count += 1
            elif op.op == "update" and op.data is not None:
                self.update(op.collection, op.doc_id, op.data, context)
                count += 1
        return count

    def run_transaction(self, fn: Any) -> Any:  # type: ignore[override]
        return fn(TransactionSession())


def _make_client() -> tuple[TestClient, _InMemoryRepo]:
    repo = _InMemoryRepo()
    service = GuestSessionService(repo)
    app = create_app(Settings(app_env="test"))
    app.dependency_overrides[get_session_service] = lambda: service
    return TestClient(app), repo


def test_guest_session_create_resume_locale_switch_preserves_progress() -> None:
    client, repo = _make_client()

    create_resp = client.post(
        "/api/v1/sessions",
        json={
            "locale": "mr-IN",
            "voice_output_enabled": True,
            "consent_accepted": True,
            "active_stage": "need_intake",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    session_id = created["session"]["id"]
    token = created["guest_token"]

    assert session_id.startswith("sess_")
    assert "guest_token_hash" not in created["session"]
    assert created["session"]["locale"] == "mr-IN"
    assert created["session"]["voice_output_enabled"] is True
    assert created["session"]["active_stage"] == "need_intake"

    # Seed confirmed fact & scheme link on server to prove language switching never clears progress
    repo.docs["facts"]["fact_1"] = {
        "session_id": session_id,
        "fact_key": "residency_state",
        "value": "MH",
        "confirmed": True,
    }
    repo.docs["sessions"][session_id]["active_stage"] = "eligibility"
    repo.docs["sessions"][session_id]["selected_scheme_id"] = "demo_scheme_1"

    patch_resp = client.patch(
        f"/api/v1/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"locale": "hi-IN"},
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["locale"] == "hi-IN"
    assert updated["active_stage"] == "eligibility"
    assert updated["selected_scheme_id"] == "demo_scheme_1"
    assert updated["confirmed_facts_count"] == 1

    resume_resp = client.get(
        f"/api/v1/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resume_resp.status_code == 200
    assert resume_resp.json()["confirmed_facts_count"] == 1
    assert resume_resp.json()["locale"] == "hi-IN"


def test_cross_session_and_missing_token_authorization_blocked() -> None:
    client, repo = _make_client()

    s1 = client.post(
        "/api/v1/sessions",
        json={"locale": "en-IN", "voice_output_enabled": False, "consent_accepted": True},
    ).json()
    s2 = client.post(
        "/api/v1/sessions",
        json={"locale": "mr-IN", "voice_output_enabled": False, "consent_accepted": True},
    ).json()

    # Missing token -> 401
    assert client.get(f"/api/v1/sessions/{s1['session']['id']}").status_code == 401
    assert client.patch(f"/api/v1/sessions/{s1['session']['id']}", json={"locale": "hi-IN"}).status_code == 401
    assert client.delete(f"/api/v1/sessions/{s1['session']['id']}").status_code == 401

    # Wrong/cross-session token -> 403
    wrong_headers = {"Authorization": f"Bearer {s2['guest_token']}"}
    assert client.get(f"/api/v1/sessions/{s1['session']['id']}", headers=wrong_headers).status_code == 403
    assert (
        client.patch(
            f"/api/v1/sessions/{s1['session']['id']}",
            headers=wrong_headers,
            json={"locale": "hi-IN"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/sessions/{s1['session']['id']}", headers=wrong_headers).status_code == 403

    # Expired session (created 8 days ago, expired 1 day ago) -> 401
    sid = s1["session"]["id"]
    repo.docs["sessions"][sid]["created_at"] = (
        datetime.now(timezone.utc) - timedelta(days=8)
    ).isoformat()
    repo.docs["sessions"][sid]["updated_at"] = (
        datetime.now(timezone.utc) - timedelta(days=8)
    ).isoformat()
    repo.docs["sessions"][sid]["expires_at"] = (
        datetime.now(timezone.utc) - timedelta(days=1)
    ).isoformat()
    assert (
        client.get(
            f"/api/v1/sessions/{sid}",
            headers={"Authorization": f"Bearer {s1['guest_token']}"},
        ).status_code
        == 401
    )

    # Authorized delete removes session cleanly
    del_resp = client.delete(
        f"/api/v1/sessions/{s2['session']['id']}",
        headers={"Authorization": f"Bearer {s2['guest_token']}"},
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    assert (
        client.get(
            f"/api/v1/sessions/{s2['session']['id']}",
            headers={"Authorization": f"Bearer {s2['guest_token']}"},
        ).status_code
        == 404
    )


def test_patch_session_persists_need_requirements_and_candidates_without_confirming_facts() -> None:
    client, _ = _make_client()

    created = client.post(
        "/api/v1/sessions",
        json={
            "locale": "mr-IN",
            "voice_output_enabled": False,
            "consent_accepted": True,
            "active_stage": "need_intake",
        },
    ).json()
    sid = created["session"]["id"]
    token = created["guest_token"]

    patch_resp = client.patch(
        f"/api/v1/sessions/{sid}",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "confirmed_need_query": "मला ज्येष्ठ नागरिक पेन्शन योजना हवी आहे",
            "confirmed_domain_id": "social_welfare",
            "confirmed_state_code": "MH",
            "candidate_scheme_ids": ["sw_shravan_bal", "sw_sanjay_gandhi", "sw_shravan_bal"],
            "candidate_scheme_version_ids": ["sw_shravan_bal__v1", "sw_sanjay_gandhi__v1"],
            "selected_scheme_id": "sw_shravan_bal",
            "selected_scheme_version_id": "sw_shravan_bal__v1",
        },
    )
    assert patch_resp.status_code == 200
    body = patch_resp.json()
    assert body["confirmed_need_query"] == "मला ज्येष्ठ नागरिक पेन्शन योजना हवी आहे"
    assert body["confirmed_domain_id"] == "social_welfare"
    assert body["confirmed_state_code"] == "MH"
    assert body["candidate_scheme_ids"] == ["sw_shravan_bal", "sw_sanjay_gandhi"]
    assert body["candidate_scheme_version_ids"] == ["sw_shravan_bal__v1", "sw_sanjay_gandhi__v1"]
    assert body["selected_scheme_id"] == "sw_shravan_bal"
    assert body["confirmed_facts_count"] == 0

    # Explicit null clears optional domain/state filters cleanly
    clear_resp = client.patch(
        f"/api/v1/sessions/{sid}",
        headers={"Authorization": f"Bearer {token}"},
        json={"confirmed_domain_id": None, "confirmed_state_code": None},
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["confirmed_domain_id"] is None
    assert clear_resp.json()["confirmed_state_code"] is None
