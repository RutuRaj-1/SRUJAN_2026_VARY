"""Health check endpoint."""

from datetime import datetime, timezone
import json
from pathlib import Path
from fastapi import APIRouter, Depends, Query, Request

from app.config import Settings, get_settings
from app.repositories.firebase_client import FirestoreClientManager
from app.schemas.health import DependencyReadiness, HealthResponse

router = APIRouter()
_QR_DIR = Path(__file__).resolve().parents[4] / "data" / "qr"


def get_firestore_manager(request: Request) -> FirestoreClientManager:
    """Resolve app-scoped FirestoreClientManager from FastAPI state."""
    return request.app.state.firestore_manager


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def get_health(
    request: Request,
    probe: bool = Query(
        default=False,
        description="Run a read-only Firestore connectivity check without writing data.",
    ),
    settings: Settings = Depends(get_settings),
    firestore_manager: FirestoreClientManager = Depends(get_firestore_manager),
) -> HealthResponse:
    """Return service readiness and non-secret dependency availability."""
    request_id = getattr(request.state, "request_id", "unknown")
    fs_status = firestore_manager.get_status(probe=probe)
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        default_locale=settings.default_locale,
        supported_locales=list(settings.supported_locales),
        demo_mode=settings.demo_mode,
        dependencies=DependencyReadiness(
            firestore_configured=fs_status.configured,
            firestore_emulator=fs_status.emulator,
            firestore_connected=fs_status.state == "connected",
            firestore_state=fs_status.state,
            firestore_auth_mode=fs_status.auth_mode,
            sarvam_configured=settings.sarvam_configured,
            gemini_configured=settings.gemini_configured,
        ),
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        request_id=request_id,
    )


@router.get("/health/qr", summary="Serve generated PWA installation QR from data/qr directory")
async def get_pwa_qr() -> dict[str, str | bool | None]:
    """Return the locally generated HTTPS PWA QR SVG and URL from data/qr if present."""
    svg_path = _QR_DIR / "jansetu-pwa-qr.svg"
    meta_path = _QR_DIR / "jansetu-pwa-qr.json"
    if not svg_path.is_file():
        return {"available": False, "url": None, "svg": None}

    svg_markup = svg_path.read_text(encoding="utf-8")
    url_val: str | None = None
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            raw_url = meta.get("url")
            if isinstance(raw_url, str) and raw_url.startswith("https://"):
                url_val = raw_url
        except Exception:
            url_val = None

    return {"available": True, "url": url_val, "svg": svg_markup}
