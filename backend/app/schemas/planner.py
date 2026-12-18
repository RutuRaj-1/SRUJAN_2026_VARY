"""Strict Pydantic schemas for the personalized application planner & task progress API."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.discovery import SchemeSourceReference
from app.schemas.document_checks import DocumentReadinessSummary
from app.schemas.enums import (
    ApplicationChannel,
    StatusProvenance,
    SupportedLocale,
    TaskStatus,
    TriStateResult,
)
from app.schemas.session import PlanDoc


class PlanGenerateRequest(BaseModel):
    """Payload for POST /api/v1/plans/generate."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str | None = Field(default=None, min_length=1, max_length=128)
    locale: SupportedLocale | None = None
    force_regenerate: bool = False


class PlanTaskUpdateRequest(BaseModel):
    """Payload for PATCH /api/v1/plans/{plan_id}/tasks/{task_id} with optimistic concurrency."""

    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    status: TaskStatus
    explicit_confirmation: bool = True
    locale: SupportedLocale | None = None


class PlanTaskStepDetail(BaseModel):
    """Verified step or prerequisite action metadata attached to a roadmap task."""

    model_config = ConfigDict(extra="forbid")

    step_number: int | None = None
    description: str | None = None
    completion_criteria: str | None = None
    expected_input_type: (
        Literal["info_read", "portal_action", "document_check", "self_confirm"] | None
    ) = None
    official_deep_link: str | None = None
    illustration_ref: str | None = None
    issuing_authority: str | None = None
    offline_channel: str | None = None
    known_fee_inr: float | None = None
    known_timeline_text: str | None = None
    required_document_ids: list[str] = Field(default_factory=list)
    required_document_labels: list[str] = Field(default_factory=list)


class PlanTaskView(BaseModel):
    """Localized, dependency-aware task view returned in application plans."""

    model_config = ConfigDict(extra="forbid")

    id: str
    plan_id: str
    session_id: str
    owner_id: str | None = None
    order: int = Field(ge=1)
    task_type: Literal["application_step", "prerequisite_service", "document_group"]
    source_ref_id: str
    source_version_id: str
    title: dict[SupportedLocale, str]
    localized_title: str
    status: TaskStatus
    is_mandatory: bool
    depends_on_task_ids: list[str] = Field(default_factory=list)
    blocker_reason: str | None = None
    completion_provenance: StatusProvenance | None = None
    completed_at: datetime | None = None
    step_detail: PlanTaskStepDetail
    voice_explanation: str
    source_references: list[SchemeSourceReference] = Field(default_factory=list)


class EligibilitySnapshotSummary(BaseModel):
    """Confirmed eligibility context attached to a citizen's application plan."""

    model_config = ConfigDict(extra="forbid")

    evaluation_id: str | None = None
    overall_result: TriStateResult | None = None
    missing_fields: list[str] = Field(default_factory=list)
    unmet_reason_codes: list[str] = Field(default_factory=list)


class PlanResponse(BaseModel):
    """Complete personalized application roadmap & progress state."""

    model_config = ConfigDict(extra="forbid")

    plan: PlanDoc
    locale: SupportedLocale
    scheme_id: str
    scheme_version_id: str
    scheme_title: str
    application_portal_url: str | None = None
    application_channel: ApplicationChannel
    eligibility_summary: EligibilitySnapshotSummary
    readiness_summary: DocumentReadinessSummary
    tasks: list[PlanTaskView] = Field(default_factory=list)
    mandatory_total: int = Field(default=0, ge=0)
    mandatory_completed: int = Field(default=0, ge=0)
    optional_total: int = Field(default=0, ge=0)
    optional_completed: int = Field(default=0, ge=0)
    unresolved_prerequisite_count: int = Field(default=0, ge=0)
    can_proceed_to_review: bool = False
    recomputed: bool = False
    recompute_reasons: list[str] = Field(default_factory=list)
    preserved_completed_count: int = Field(default=0, ge=0)
    steps_published: bool = True
    voice_summary_text: str
    disclaimer: str
