"""Guest citizen session endpoints with server-verified token ownership."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.exceptions import (
    DocumentNotFoundError,
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
    RepositoryAccessError,
    RepositoryValidationError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.session_api import (
    SessionCreateRequest,
    SessionCreateResponse,
    SessionDeleteResponse,
    SessionPublicView,
    SessionUpdateRequest,
)
from app.services.session_service import GuestSessionService, SessionExpiredError

router = APIRouter()


def get_session_service(request: Request) -> GuestSessionService:
    """Construct GuestSessionService backed by the app-scoped FirestoreClientManager."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    repository = FirestoreRepository(manager)
    return GuestSessionService(repository)


def _extract_guest_token(
    authorization: str | None = Header(default=None),
    x_session_token: str | None = Header(default=None, alias="X-Session-Token"),
) -> str:
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip()
    if x_session_token and x_session_token.strip():
        return x_session_token.strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing or invalid session bearer token.",
    )


def _raise_http_for_error(exc: Exception) -> None:
    if isinstance(exc, SessionExpiredError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    if isinstance(exc, RepositoryAccessError):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    if isinstance(exc, DocumentNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, (RepositoryValidationError, ValueError)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    if isinstance(exc, (FirestoreNotConfiguredError, FirestoreUnavailableError)):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Session persistence backend is currently unavailable.",
        ) from exc
    raise exc


@router.post(
    "/sessions",
    response_model=SessionCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new guest citizen session",
)
async def create_session(
    payload: SessionCreateRequest,
    service: GuestSessionService = Depends(get_session_service),
) -> SessionCreateResponse:
    """Create a Firestore-backed guest session and return its one-time bearer token."""
    try:
        return service.create_guest_session(payload)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise


@router.get(
    "/sessions/{session_id}",
    response_model=SessionPublicView,
    summary="Resume and verify an existing guest session",
)
async def get_session(
    session_id: str,
    guest_token: str = Depends(_extract_guest_token),
    service: GuestSessionService = Depends(get_session_service),
) -> SessionPublicView:
    """Verify session ownership via bearer token and return persisted session state."""
    try:
        return service.get_verified_session(session_id, guest_token)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise


@router.patch(
    "/sessions/{session_id}",
    response_model=SessionPublicView,
    summary="Update locale, voice preference, consent, or active stage",
)
async def update_session(
    session_id: str,
    payload: SessionUpdateRequest,
    guest_token: str = Depends(_extract_guest_token),
    service: GuestSessionService = Depends(get_session_service),
) -> SessionPublicView:
    """Update citizen session metadata while preserving confirmed facts and journey progress."""
    try:
        return service.update_verified_session(session_id, guest_token, payload)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise


@router.delete(
    "/sessions/{session_id}",
    response_model=SessionDeleteResponse,
    summary="Delete a verified guest session",
)
async def delete_session(
    session_id: str,
    guest_token: str = Depends(_extract_guest_token),
    service: GuestSessionService = Depends(get_session_service),
) -> SessionDeleteResponse:
    """Delete caller's own session after verifying bearer token ownership."""
    try:
        return service.delete_verified_session(session_id, guest_token)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise
