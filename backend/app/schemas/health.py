"""Health check response schemas."""

from typing import Literal
from pydantic import BaseModel


class DependencyReadiness(BaseModel):
    """Non-secret readiness indicators for external integrations."""

    firestore_configured: bool
    firestore_emulator: bool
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
