"""Request and sanitized response models for citizen session APIs."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.enums import SupportedLocale, WorkflowStage


class SessionCreateRequest(BaseModel):
    """Payload to initialize a scoped guest citizen session."""

    model_config = ConfigDict(extra="forbid")

    locale: SupportedLocale = "mr-IN"
    voice_output_enabled: bool = False
    consent_accepted: bool = False
    active_stage: WorkflowStage = "locale"


class SessionUpdateRequest(BaseModel):
    """Partial update payload preserving existing facts and workflow progress."""

    model_config = ConfigDict(extra="forbid")

    locale: SupportedLocale | None = None
    voice_output_enabled: bool | None = None
    consent_accepted: bool | None = None
    active_stage: WorkflowStage | None = None

    @model_validator(mode="after")
    def _require_at_least_one_field(self) -> "SessionUpdateRequest":
        if (
            self.locale is None
            and self.voice_output_enabled is None
            and self.consent_accepted is None
            and self.active_stage is None
        ):
            raise ValueError("At least one updatable session field must be provided.")
        return self


class SessionPublicView(BaseModel):
    """Public citizen session state returned to the client without token hashes."""

    model_config = ConfigDict(extra="forbid")

    id: str
    owner_id: str | None = None
    locale: SupportedLocale
    voice_output_enabled: bool
    consent_accepted: bool
    active_stage: WorkflowStage
    selected_scheme_id: str | None = None
    selected_scheme_version_id: str | None = None
    active_plan_id: str | None = None
    confirmed_facts_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime
    expires_at: datetime


class SessionCreateResponse(BaseModel):
    """Response from POST /api/v1/sessions containing one-time guest bearer token."""

    model_config = ConfigDict(extra="forbid")

    session: SessionPublicView
    guest_token: str = Field(min_length=16)


class SessionDeleteResponse(BaseModel):
    """Response from DELETE /api/v1/sessions/{session_id}."""

    model_config = ConfigDict(extra="forbid")

    deleted: bool
    session_id: str
