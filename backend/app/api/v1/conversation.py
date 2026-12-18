"""Authenticated stage-aware conversational orchestrator endpoint."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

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
    ConversationMessageRequest,
    ConversationMessageResponse,
)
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


@router.post(
    "/conversation/message",
    response_model=ConversationMessageResponse,
    summary="Process one stage-aware multilingual citizen query over grounded records",
)
async def post_conversation_message(
    payload: ConversationMessageRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    orchestrator: ConversationalOrchestratorService = Depends(get_orchestrator_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ConversationMessageResponse:
    """Assemble verified grounding context, invoke Sarvam/Gemini or fallback, and propose gated actions."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return await orchestrator.handle_message(
            session_doc=verified_session,
            context=scoped_context,
            message=payload.message,
            stage=payload.stage,
            locale=payload.locale or verified_session.locale,
            recent_turns=payload.recent_turns,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversational grounding datastore is currently unavailable.",
        ) from exc
