"""Authenticated deterministic eligibility evaluation endpoint."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.v1.sessions import _extract_guest_token, _raise_http_for_error, get_session_service
from app.exceptions import FirestoreNotConfiguredError, FirestoreUnavailableError
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.eligibility import EligibilityEvaluateRequest, EligibilityEvaluateResponse
from app.services.eligibility import EligibilityEvaluationService
from app.services.rate_limit import RateLimitExceededError, SessionRateLimiter
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_eligibility_service(request: Request) -> EligibilityEvaluationService:
    """Resolve deterministic eligibility evaluation service backed by Firestore."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return EligibilityEvaluationService(FirestoreRepository(manager))


def get_eligibility_rate_limiter(request: Request) -> SessionRateLimiter:
    """Resolve app-scoped per-session eligibility evaluation rate limiter."""
    limiter = getattr(request.app.state, "eligibility_rate_limiter", None)
    if limiter is None:
        limiter = SessionRateLimiter(max_requests=30, window_seconds=60.0)
        request.app.state.eligibility_rate_limiter = limiter
    return limiter


@router.post(
    "/eligibility/evaluate",
    response_model=EligibilityEvaluateResponse,
    summary="Run deterministic tri-state eligibility screening on confirmed session facts",
)
async def evaluate_eligibility(
    payload: EligibilityEvaluateRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    eligibility_service: EligibilityEvaluationService = Depends(get_eligibility_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> EligibilityEvaluateResponse:
    """Verify session ownership, recheck publication/freshness gates, and evaluate rules."""
    resolved_session_id = (x_session_id or "").strip()
    if not resolved_session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Session-Id header is required.",
        )

    try:
        verified_session, scoped_context = session_service.get_verified_session_with_context(
            resolved_session_id,
            guest_token,
        )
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

    try:
        return eligibility_service.evaluate_session(
            session_doc=verified_session,
            context=scoped_context,
            scheme_ids=payload.scheme_ids,
        )
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Eligibility datastore is currently unavailable.",
        ) from exc
