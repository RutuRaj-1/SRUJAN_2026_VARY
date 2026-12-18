"""Authenticated conversational intent extraction & review-gated discovery endpoint."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.v1.sessions import _extract_guest_token, _raise_http_for_error, get_session_service
from app.config import Settings, get_settings
from app.exceptions import FirestoreNotConfiguredError, FirestoreUnavailableError
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.discovery import DiscoverySearchRequest, DiscoverySearchResponse
from app.schemas.enums import SupportedLocale
from app.services.llm import LLMReasoningService
from app.services.rate_limit import RateLimitExceededError, SessionRateLimiter
from app.services.retrieval import CatalogueRetrievalService
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_llm_service(settings: Settings = Depends(get_settings)) -> LLMReasoningService:
    """Resolve configurable Sarvam + Gemini + deterministic fallback reasoning adapter."""
    return LLMReasoningService(settings)


def get_retrieval_service(request: Request) -> CatalogueRetrievalService:
    """Resolve review-gated Firestore catalogue retrieval service."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return CatalogueRetrievalService(FirestoreRepository(manager))


def get_discovery_rate_limiter(request: Request) -> SessionRateLimiter:
    """Resolve app-scoped per-session discovery rate limiter."""
    limiter = getattr(request.app.state, "discovery_rate_limiter", None)
    if limiter is None:
        limiter = SessionRateLimiter(max_requests=30, window_seconds=60.0)
        request.app.state.discovery_rate_limiter = limiter
    return limiter


@router.post(
    "/discovery/search",
    response_model=DiscoverySearchResponse,
    summary="Extract multilingual intent and retrieve reviewed matching schemes",
)
async def search_discovery_schemes(
    payload: DiscoverySearchRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    llm_service: LLMReasoningService = Depends(get_llm_service),
    retrieval_service: CatalogueRetrievalService = Depends(get_retrieval_service),
    rate_limiter: SessionRateLimiter = Depends(get_discovery_rate_limiter),
) -> DiscoverySearchResponse:
    """Verify session ownership, enforce rate limit, extract intent, and retrieve reviewed schemes."""
    resolved_session_id = (x_session_id or "").strip()
    if not resolved_session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Session-Id header is required.",
        )

    try:
        verified_session = session_service.get_verified_session(resolved_session_id, guest_token)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise

    try:
        rate_limiter.check_and_record(verified_session.id)
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    active_locale: SupportedLocale = payload.language_code or verified_session.locale

    intent, fallback_used = await llm_service.extract_intent(
        query=payload.query,
        locale=active_locale,
        explicit_state_code=payload.state_code,
        domain_hint=payload.domain_hint,
    )

    try:
        return retrieval_service.search(
            session_id=verified_session.id,
            intent=intent,
            locale=active_locale,
            limit=payload.limit,
            fallback_used=fallback_used,
        )
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheme catalogue datastore is currently unavailable.",
        ) from exc
