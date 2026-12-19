"""Authenticated deterministic eligibility evaluation and adaptive questionnaire endpoints."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.v1.sessions import _extract_guest_token, _raise_http_for_error, get_session_service
from app.exceptions import (
    DocumentNotFoundError,
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.eligibility import EligibilityEvaluateRequest, EligibilityEvaluateResponse
from app.schemas.enums import SupportedLocale
from app.schemas.questionnaire import QuestionnaireStateResponse, SubmitAnswerRequest
from app.schemas.session import SessionDoc
from app.security.boundary import AccessContext
from app.services.eligibility import EligibilityEvaluationService
from app.services.questionnaire import AdaptiveQuestionnaireService
from app.services.rate_limit import RateLimitExceededError, SessionRateLimiter
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_eligibility_service(request: Request) -> EligibilityEvaluationService:
    """Resolve deterministic eligibility evaluation service backed by Firestore."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return EligibilityEvaluationService(FirestoreRepository(manager))


def get_questionnaire_service(request: Request) -> AdaptiveQuestionnaireService:
    """Resolve dynamic adaptive questionnaire service backed by Firestore."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return AdaptiveQuestionnaireService(FirestoreRepository(manager))


def get_eligibility_rate_limiter(request: Request) -> SessionRateLimiter:
    """Resolve app-scoped per-session eligibility evaluation rate limiter."""
    limiter = getattr(request.app.state, "eligibility_rate_limiter", None)
    if limiter is None:
        limiter = SessionRateLimiter(
            max_requests=90,
            window_seconds=60.0,
            message="Session request rate limit exceeded. Please retry shortly.",
        )
        request.app.state.eligibility_rate_limiter = limiter
    return limiter


def _verify_session_and_rate_limit(
    x_session_id: str | None,
    guest_token: str,
    session_service: GuestSessionService,
    rate_limiter: SessionRateLimiter,
) -> tuple[SessionDoc, AccessContext]:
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

    return verified_session, scoped_context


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
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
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


@router.get(
    "/eligibility/questions",
    response_model=QuestionnaireStateResponse,
    summary="Get prioritized, deduplicated unresolved eligibility questions for active session",
)
async def get_eligibility_questions(
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    questionnaire_service: AdaptiveQuestionnaireService = Depends(get_questionnaire_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> QuestionnaireStateResponse:
    """Verify session ownership, re-evaluate rules, and return prioritized unresolved questions."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return questionnaire_service.get_questionnaire_state(
            session_doc=verified_session,
            context=scoped_context,
            locale=locale or verified_session.locale,
        )
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Questionnaire datastore is currently unavailable.",
        ) from exc


@router.post(
    "/eligibility/answers",
    response_model=QuestionnaireStateResponse,
    summary="Confirm or skip an eligibility answer, invalidate stale checks, and recompute questions",
)
async def submit_eligibility_answer(
    payload: SubmitAnswerRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    questionnaire_service: AdaptiveQuestionnaireService = Depends(get_questionnaire_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> QuestionnaireStateResponse:
    """Validate confirmed answer against QuestionFieldDoc, persist FactDoc, and re-evaluate."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return questionnaire_service.submit_answer(
            session_doc=verified_session,
            context=scoped_context,
            payload=payload,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Questionnaire datastore is currently unavailable.",
        ) from exc
