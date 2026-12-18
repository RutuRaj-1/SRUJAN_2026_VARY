"""Health check response schemas."""

from typing import Literal
from pydantic import BaseModel

FirestoreState = Literal["unconfigured", "configured", "connected", "unavailable"]
FirestoreAuthMode = Literal["none", "emulator", "service_account", "adc"]


class DependencyReadiness(BaseModel):
    """Non-secret readiness indicators for external integrations."""

    firestore_configured: bool
    firestore_emulator: bool
    firestore_connected: bool
    firestore_state: FirestoreState
    firestore_auth_mode: FirestoreAuthMode
    sarvam_configured: bool
    gemini_configured: bool


class HealthResponse(BaseModel):
    """Response payload for GET /api/v1/health."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    default_locale: str
    supported_locales: list[str]
    demo_mode: bool
    dependencies: DependencyReadiness
    timestamp_utc: str
    request_id: str
