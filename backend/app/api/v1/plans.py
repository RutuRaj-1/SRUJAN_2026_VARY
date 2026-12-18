"""Authenticated personalized application planner endpoints."""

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
from app.schemas.enums import SupportedLocale
from app.schemas.planner import (
    PlanGenerateRequest,
    PlanResponse,
    PlanTaskUpdateRequest,
)
from app.security.boundary import validate_identifier
from app.services.planner import ApplicationPlannerService, PlanRevisionConflictError
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_planner_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ApplicationPlannerService:
    """Resolve Firestore-backed personalized application planner service."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return ApplicationPlannerService(FirestoreRepository(manager), settings)


@router.post(
    "/plans/generate",
    response_model=PlanResponse,
    summary="Idempotently generate or reconcile personalized application roadmap",
)
async def generate_application_plan(
    payload: PlanGenerateRequest | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    planner_service: ApplicationPlannerService = Depends(get_planner_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> PlanResponse:
    """Build or refresh version-linked application plan combining eligibility & document readiness."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    req = payload or PlanGenerateRequest()
    if req.scheme_id is not None:
        try:
            validate_identifier(req.scheme_id, "scheme_id")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    try:
        return planner_service.generate_plan(
            session_doc=verified_session,
            context=scoped_context,
            scheme_id=req.scheme_id,
            locale=req.locale or verified_session.locale,
            force_regenerate=req.force_regenerate,
            idempotency_key=idempotency_key,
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
            detail="Application planner datastore is currently unavailable.",
        ) from exc


@router.get(
    "/plans/current",
    response_model=PlanResponse,
    summary="Retrieve active personalized application plan, recomputing on upstream state changes",
)
async def get_current_application_plan(
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    planner_service: ApplicationPlannerService = Depends(get_planner_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> PlanResponse:
    """Return active session plan, automatically reconciling eligibility/doc/version changes."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return planner_service.get_current_plan(
            session_doc=verified_session,
            context=scoped_context,
            locale=locale or verified_session.locale,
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
            detail="Application planner datastore is currently unavailable.",
        ) from exc


@router.patch(
    "/plans/{plan_id}/tasks/{task_id}",
    response_model=PlanResponse,
    summary="Confirm or update progress on a plan task with optimistic revision concurrency",
)
async def update_plan_task(
    plan_id: str,
    task_id: str,
    payload: PlanTaskUpdateRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    planner_service: ApplicationPlannerService = Depends(get_planner_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> PlanResponse:
    """Enforce session ownership, revision check, explicit confirmation, and prerequisite order."""
    try:
        validate_identifier(plan_id, "plan_id")
        validate_identifier(task_id, "task_id")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return planner_service.update_task(
            session_doc=verified_session,
            context=scoped_context,
            plan_id=plan_id,
            task_id=task_id,
            expected_revision=payload.expected_revision,
            next_status=payload.status,
            explicit_confirmation=payload.explicit_confirmation,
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
            detail="Application planner datastore is currently unavailable.",
        ) from exc
