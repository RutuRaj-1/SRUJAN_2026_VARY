"""Request and sanitized response models for citizen session APIs."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.enums import DomainSlug, SupportedLocale, WorkflowStage
from app.security.boundary import validate_identifier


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
    confirmed_need_query: str | None = Field(default=None, max_length=1000)
    confirmed_domain_id: DomainSlug | None = None
    confirmed_state_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    candidate_scheme_ids: list[str] | None = Field(default=None, max_length=10)
    candidate_scheme_version_ids: list[str] | None = Field(default=None, max_length=10)
    skipped_fact_keys: list[str] | None = Field(default=None, max_length=64)
    selected_scheme_id: str | None = Field(default=None, max_length=128)
    selected_scheme_version_id: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _require_at_least_one_field(self) -> "SessionUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable session field must be provided.")
        if self.candidate_scheme_ids is not None:
            for sid in self.candidate_scheme_ids:
                validate_identifier(sid, "candidate_scheme_id")
        if self.candidate_scheme_version_ids is not None:
            for svid in self.candidate_scheme_version_ids:
                validate_identifier(svid, "candidate_scheme_version_id")
        if self.skipped_fact_keys is not None:
            for fkey in self.skipped_fact_keys:
                validate_identifier(fkey, "skipped_fact_key")
        if self.selected_scheme_id is not None:
            validate_identifier(self.selected_scheme_id, "selected_scheme_id")
        if self.selected_scheme_version_id is not None:
            validate_identifier(self.selected_scheme_version_id, "selected_scheme_version_id")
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
    confirmed_need_query: str | None = None
    confirmed_domain_id: DomainSlug | None = None
    confirmed_state_code: str | None = None
    candidate_scheme_ids: list[str] = Field(default_factory=list)
    candidate_scheme_version_ids: list[str] = Field(default_factory=list)
    skipped_fact_keys: list[str] = Field(default_factory=list)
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
