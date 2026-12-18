"""Authenticated scheme shortlisting and scheme selection endpoints."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.v1.eligibility import _verify_session_and_rate_limit, get_eligibility_rate_limiter
from app.api.v1.sessions import _extract_guest_token, get_session_service
from app.exceptions import (
    DocumentNotFoundError,
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.enums import SupportedLocale
from app.schemas.shortlist import (
    SchemeShortlistResponse,
    SelectSchemeRequest,
    SelectSchemeResponse,
)
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService
from app.services.shortlist import SchemeShortlistService

router = APIRouter()


def get_shortlist_service(request: Request) -> SchemeShortlistService:
    """Resolve Firestore-backed personalized shortlisting service."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return SchemeShortlistService(FirestoreRepository(manager))


@router.get(
    "/schemes/shortlist",
    response_model=SchemeShortlistResponse,
    summary="Retrieve categorized, ranked shortlist of session candidate schemes",
)
async def get_scheme_shortlist(
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    shortlist_service: SchemeShortlistService = Depends(get_shortlist_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> SchemeShortlistResponse:
    """Verify session ownership, validate evaluation freshness, and return categorized schemes."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return shortlist_service.get_shortlist(
            session_doc=verified_session,
            context=scoped_context,
            locale=locale or verified_session.locale,
        )
    except (FirestoreNotConfiguredError, FirestoreUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheme shortlist datastore is currently unavailable.",
        ) from exc


@router.post(
    "/schemes/select",
    response_model=SelectSchemeResponse,
    summary="Persist explicitly selected scheme and active version on citizen session",
)
async def select_shortlisted_scheme(
    payload: SelectSchemeRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    shortlist_service: SchemeShortlistService = Depends(get_shortlist_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> SelectSchemeResponse:
    """Validate publication/version gates, persist selection, and advise safe next route."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return shortlist_service.select_scheme(
            session_doc=verified_session,
            context=scoped_context,
            scheme_id=payload.scheme_id,
            scheme_version_id=payload.scheme_version_id,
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
            detail="Scheme selection datastore is currently unavailable.",
        ) from exc
