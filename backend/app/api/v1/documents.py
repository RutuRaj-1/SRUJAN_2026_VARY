"""Authenticated document readiness assessment and in-memory local OCR endpoints."""

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
    status,
)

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
from app.schemas.dependency_graph import DependencyResolutionResponse
from app.schemas.document_checks import (
    DocumentCheckSubmitRequest,
    DocumentRequirementsResponse,
    OcrExtractionPreviewResponse,
)
from app.schemas.enums import SupportedLocale
from app.security.boundary import validate_identifier
from app.services.dependency_graph import DependencyResolutionService
from app.services.document_checks import DocumentReadinessService
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService

router = APIRouter()


def get_document_readiness_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> DocumentReadinessService:
    """Resolve Firestore-backed document readiness & local OCR service."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return DocumentReadinessService(FirestoreRepository(manager), settings)


def get_dependency_resolution_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> DependencyResolutionService:
    """Resolve directed dependency graph traversal & prerequisite resolution service."""
    manager: FirestoreClientManager = request.app.state.firestore_manager
    return DependencyResolutionService(FirestoreRepository(manager), settings)


@router.get(
    "/documents/requirements",
    response_model=DocumentRequirementsResponse,
    summary="Retrieve scheme document groups, conditional applicability, and group readiness",
)
async def get_document_requirements(
    scheme_id: str | None = None,
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    doc_service: DocumentReadinessService = Depends(get_document_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> DocumentRequirementsResponse:
    """Verify session & scheme version, evaluate conditional docs, and compute group readiness."""
    if scheme_id is not None:
        try:
            scheme_id = validate_identifier(scheme_id, "scheme_id")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return doc_service.get_requirements(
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
            detail="Document requirements datastore is currently unavailable.",
        ) from exc


@router.post(
    "/documents/check",
    response_model=DocumentRequirementsResponse,
    summary="Persist manual or explicitly confirmed document readiness state and recompute summary",
)
async def submit_document_check(
    payload: DocumentCheckSubmitRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    doc_service: DocumentReadinessService = Depends(get_document_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> DocumentRequirementsResponse:
    """Validate scheme membership, mask sensitive fields, persist check, and recompute groups."""
    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return doc_service.submit_check(
            session_doc=verified_session,
            context=scoped_context,
            payload=payload,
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
            detail="Document check datastore is currently unavailable.",
        ) from exc


@router.post(
    "/documents/ocr-extract",
    response_model=OcrExtractionPreviewResponse,
    summary="Optionally extract masked fields in memory from a local synthetic/citizen upload",
)
async def extract_document_ocr_preview(
    document_type_id: str = Form(...),
    file: UploadFile = File(...),
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    doc_service: DocumentReadinessService = Depends(get_document_readiness_service),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> OcrExtractionPreviewResponse:
    """Process file strictly in memory; returns unconfirmed masked fields without saving raw bytes."""
    verified_session, _ = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )

    try:
        validated_doc_id = validate_identifier(document_type_id, "document_type_id")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    raw_bytes = await file.read()
    try:
        return doc_service.extract_local_ocr_preview(
            session_doc=verified_session,
            document_type_id=validated_doc_id,
            filename=file.filename or "document",
            content_type=file.content_type,
            raw_bytes=raw_bytes,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except OverflowError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)
        ) from exc


@router.get(
    "/documents/resolution",
    response_model=DependencyResolutionResponse,
    summary="Compute directed prerequisite dependency graph, cycles, shortest paths, and ordered resolution plan",
)
async def get_document_dependency_resolution(
    scheme_id: str | None = None,
    locale: SupportedLocale | None = None,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    resolution_service: DependencyResolutionService = Depends(
        get_dependency_resolution_service
    ),
    rate_limiter: SessionRateLimiter = Depends(get_eligibility_rate_limiter),
) -> DependencyResolutionResponse:
    """Verify session/scheme gates and compute topological acquisition plan for unmet docs."""
    if scheme_id is not None:
        try:
            scheme_id = validate_identifier(scheme_id, "scheme_id")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    verified_session, scoped_context = _verify_session_and_rate_limit(
        x_session_id, guest_token, session_service, rate_limiter
    )
    try:
        return resolution_service.resolve_dependencies(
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
            detail="Dependency resolution datastore is currently unavailable.",
        ) from exc
