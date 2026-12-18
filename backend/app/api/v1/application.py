"""Authenticated pre-submission readiness, submission confirmation, and status timeline endpoints."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.v1.eligibility import _verify_session_and_rate_limit, get_eligibility_rate_limiter
from app.api.v1.sessions import _extract_guest_token, get_session_service
from app.config import Settings, get_settings
from app.exceptions import (
    DocumentNotFoundError,
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
    RepositoryAccessError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.application import (
    ApplicationReadinessResponse,
    ApplicationStatusResponse,
    StatusEventCreateRequest,
    SubmissionConfirmRequest,
)
from app.schemas.enums import SupportedLocale
from app.security.boundary import validate_identifier
from app.services.application_readiness import ApplicationReadinessService
from app.services.planner import PlanRevisionConflictError
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_application_readiness_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ApplicationReadinessService:
    """Resolve Firestore-backed pre-submission readiness & follow-up timeline service."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return ApplicationReadinessService(FirestoreRepository(manager), settings)


@router.get(
    "/application/readiness",
    response_model=ApplicationReadinessResponse,
    summary="Compute consolidated pre-submission readiness and corrective recommendations",
)
async def get_application_readiness(
    scheme_id: str | None = None,
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    readiness_service: ApplicationReadinessService = Depends(get_application_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ApplicationReadinessResponse:
    """Combine eligibility, documents, prerequisites, tasks, and freshness into readiness category."""
    if scheme_id is not None:
        try:
            validate_identifier(scheme_id, "scheme_id")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return readiness_service.get_readiness(
            session_doc=verified_session,
            context=scoped_context,
            scheme_id=scheme_id,
            locale=locale or verified_session.locale,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application readiness datastore is currently unavailable.",
        ) from exc


@router.post(
    "/application/submission",
    response_model=ApplicationStatusResponse,
    summary="Record explicit citizen-confirmed submission with masked reference & provenance",
)
async def confirm_application_submission(
    payload: SubmissionConfirmRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    readiness_service: ApplicationReadinessService = Depends(get_application_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ApplicationStatusResponse:
    """Record citizen-reported submission event after readiness and explicit confirmation."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return readiness_service.confirm_submission(
            session_doc=verified_session,
            context=scoped_context,
            explicit_confirmation=payload.explicit_confirmation,
            expected_plan_revision=payload.expected_plan_revision,
            submission_channel=payload.submission_channel,
            submitted_at=payload.submitted_at,
            reference_number=payload.reference_number,
            locale=payload.locale or verified_session.locale,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PlanRevisionConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application submission datastore is currently unavailable.",
        ) from exc


@router.get(
    "/application/status",
    response_model=ApplicationStatusResponse,
    summary="Retrieve application follow-up timeline, masked reference, and provenance",
)
async def get_application_status(
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    readiness_service: ApplicationReadinessService = Depends(get_application_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ApplicationStatusResponse:
    """Return session-owned timeline events separating citizen-reported vs official status."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return readiness_service.get_status(
            session_doc=verified_session,
            context=scoped_context,
            locale=locale or verified_session.locale,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application status datastore is currently unavailable.",
        ) from exc


@router.post(
    "/application/status-events",
    response_model=ApplicationStatusResponse,
    summary="Append a follow-up correction or outcome event with strict provenance gate",
)
async def create_application_status_event(
    payload: StatusEventCreateRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    readiness_service: ApplicationReadinessService = Depends(get_application_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> ApplicationStatusResponse:
    """Append citizen status correction/outcome; blocks forged official_verified provenance."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return readiness_service.add_status_event(
            session_doc=verified_session,
            context=scoped_context,
            event_type=payload.event_type,
            status=payload.status,
            provenance=payload.provenance,
            reference_number=payload.reference_number,
            recorded_at=payload.recorded_at,
            locale=payload.locale or verified_session.locale,
        )
    except RepositoryAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application status datastore is currently unavailable.",
        ) from exc
