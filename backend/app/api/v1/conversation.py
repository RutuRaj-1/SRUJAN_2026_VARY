"""Authenticated stage-aware conversational orchestrator and persisted history endpoints."""

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status

from app.api.v1.eligibility import _verify_session_and_rate_limit, get_eligibility_rate_limiter
from app.api.v1.sessions import _extract_guest_token, get_session_service
from app.config import Settings, get_settings
from app.exceptions import (
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
    RepositoryAccessError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.conversation import (
    ConversationHistoryResponse,
    ConversationMessageRequest,
    ConversationMessageResponse,
)
from app.schemas.enums import SupportedLocale
from app.services.orchestrator import ConversationalOrchestratorService
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_orchestrator_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ConversationalOrchestratorService:
    """Resolve Firestore-backed grounded conversational orchestrator."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return ConversationalOrchestratorService(FirestoreRepository(manager), settings)


@router.get(
    "/conversation/history",
    response_model=ConversationHistoryResponse,
    summary="Restore privacy-filtered bounded chat history for the verified session",
)
def get_conversation_history(
    locale: SupportedLocale | None = Query(default=None),
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    orchestrator: ConversationalOrchestratorService = Depends(get_orchestrator_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ConversationHistoryResponse:
    """Load persisted conversation turns and rehydrate reviewed scheme snapshots in active locale."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return orchestrator.get_history(
            session_doc=verified_session,
            context=scoped_context,
            locale_override=locale,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversational history datastore is currently unavailable.",
        ) from exc


@router.post(
    "/conversation/message",
    response_model=ConversationMessageResponse,
    summary="Process one stage-aware multilingual citizen query over grounded records",
)
async def post_conversation_message(
    payload: ConversationMessageRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    orchestrator: ConversationalOrchestratorService = Depends(get_orchestrator_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ConversationMessageResponse:
    """Assemble verified grounding context, invoke Sarvam/Gemini or fallback, and persist bounded turns."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    resolved_msg_id = payload.client_message_id or idempotency_key
    try:
        return await orchestrator.handle_message(
            session_doc=verified_session,
            context=scoped_context,
            message=payload.message,
            stage=payload.stage,
            locale=payload.locale or verified_session.locale,
            recent_turns=payload.recent_turns,
            input_mode=payload.input_mode,
            client_message_id=resolved_msg_id,
            persist=payload.persist,
            include_discovery=payload.include_discovery,
            domain_hint=payload.domain_hint,
            state_code=payload.state_code,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversational grounding datastore is currently unavailable.",
        ) from exc
