"""Health check endpoint."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request

from app.config import Settings, get_settings
from app.schemas.health import DependencyReadiness, HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def get_health(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service readiness and non-secret dependency availability."""
    request_id = getattr(request.state, "request_id", "unknown")
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        default_locale=settings.default_locale,
        supported_locales=list(settings.supported_locales),
        demo_mode=settings.demo_mode,
        dependencies=DependencyReadiness(
            firestore_configured=settings.firestore_configured,
            firestore_emulator=bool(settings.firestore_emulator_host),
            sarvam_configured=settings.sarvam_configured,
            gemini_configured=settings.gemini_configured,
        ),
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        request_id=request_id,
    )
