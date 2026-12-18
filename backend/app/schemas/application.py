"""Strict Pydantic schemas for pre-submission readiness, citizen submission confirmation, and follow-up timeline."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.discovery import SchemeSourceReference
from app.schemas.document_checks import DocumentGroupReadiness, DocumentReadinessSummary
from app.schemas.enums import (
    ApplicationChannel,
    PlanStatus,
    StatusProvenance,
    SupportedLocale,
    TriStateResult,
)

ReadinessCategory = Literal["ready", "action_required", "unable_to_assess"]
FreshnessCheckStatus = Literal["fresh", "expiring_soon", "unverified_date", "stale", "expired"]


class ReadinessIssue(BaseModel):
    """Explicit readiness blocker or action item with safe corrective route."""

    model_config = ConfigDict(extra="forbid")

    issue_id: str
    category: Literal["selection", "freshness", "eligibility", "documents", "prerequisites", "tasks"]
    severity: Literal["blocker", "warning"]
    message: str
    recommended_route: Literal["/need", "/eligibility", "/schemes", "/apply", "/documents"]
    recommended_action_label: str


class SubmissionChannelInstructions(BaseModel):
    """Verified portal or offline submission instructions without fabricated timelines."""

    model_config = ConfigDict(extra="forbid")

    channel: ApplicationChannel
    issuing_authority: str
    official_url: str | None = None
    application_deadline: str | None = None
    processing_timeline_text: str | None = None
    grievance_channels: list[str] = Field(default_factory=list)
    official_tracking_links: list[str] = Field(default_factory=list)
    submission_notes: list[str] = Field(default_factory=list)


class ApplicationReadinessResponse(BaseModel):
    """Consolidated readiness evaluation returned by GET /api/v1/application/readiness."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    readiness_category: ReadinessCategory
    reasons: list[str] = Field(default_factory=list)
    issues: list[ReadinessIssue] = Field(default_factory=list)
    scheme_id: str | None = None
    scheme_version_id: str | None = None
    scheme_title: str | None = None
    source_freshness: FreshnessCheckStatus | None = None
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    eligibility_status: TriStateResult | None = None
    missing_eligibility_fields: list[str] = Field(default_factory=list)
    unmet_reason_codes: list[str] = Field(default_factory=list)
    document_summary: DocumentReadinessSummary | None = None
    document_groups: list[DocumentGroupReadiness] = Field(default_factory=list)
    unresolved_prerequisite_count: int = Field(default=0, ge=0)
    plan_id: str | None = None
    plan_revision: int | None = Field(default=None, ge=1)
    plan_status: PlanStatus | None = None
    mandatory_tasks_completed: int = Field(default=0, ge=0)
    mandatory_tasks_total: int = Field(default=0, ge=0)
    completed_task_titles: list[str] = Field(default_factory=list)
    pending_or_blocked_task_titles: list[str] = Field(default_factory=list)
    submission_instructions: SubmissionChannelInstructions | None = None
    can_record_submission: bool = False
    voice_summary_text: str
    disclaimer: str


class SubmissionConfirmRequest(BaseModel):
    """Payload for POST /api/v1/application/submission requiring explicit citizen confirmation."""

    model_config = ConfigDict(extra="forbid")

    explicit_confirmation: bool
    expected_plan_revision: int | None = Field(default=None, ge=1)
    submission_channel: ApplicationChannel | None = None
    submitted_at: datetime | None = None
    reference_number: str | None = Field(default=None, max_length=128)
    locale: SupportedLocale | None = None


class StatusEventCreateRequest(BaseModel):
    """Payload for POST /api/v1/application/status-events."""

    model_config = ConfigDict(extra="forbid")

    event_type: Literal["SUBMISSION_REPORTED", "CORRECTION_REPORTED", "OUTCOME_REPORTED"]
    status: Literal["SUBMISSION_REPORTED", "CORRECTION_REPORTED", "OUTCOME_REPORTED", "CLOSED"]
    provenance: StatusProvenance = "user_reported"
    reference_number: str | None = Field(default=None, max_length=128)
    recorded_at: datetime | None = None
    locale: SupportedLocale | None = None


class StatusEventView(BaseModel):
    """Timeline entry distinguishing citizen-reported vs officially verified status."""

    model_config = ConfigDict(extra="forbid")

    id: str
    plan_id: str
    session_id: str
    event_type: Literal[
        "STAGE_CHANGED",
        "PLAN_STATUS_CHANGED",
        "TASK_CONFIRMED",
        "SUBMISSION_REPORTED",
        "CORRECTION_REPORTED",
        "OUTCOME_REPORTED",
    ]
    status: PlanStatus
    provenance: StatusProvenance
    provenance_label: str
    is_official_verified: bool
    masked_reference: str | None = None
    scheme_id: str
    scheme_version_id: str
    recorded_at: datetime


class ApplicationStatusResponse(BaseModel):
    """Timeline, follow-up instructions, grievance/tracking links, and provenance summary."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    scheme_id: str
    scheme_version_id: str
    scheme_title: str
    plan_id: str
    plan_revision: int
    plan_status: PlanStatus
    submitted_at: datetime | None = None
    masked_reference: str | None = None
    latest_provenance: StatusProvenance | None = None
    events: list[StatusEventView] = Field(default_factory=list)
    follow_up_instructions: list[str] = Field(default_factory=list)
    processing_timeline_text: str | None = None
    grievance_channels: list[str] = Field(default_factory=list)
    official_tracking_links: list[str] = Field(default_factory=list)
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    voice_summary_text: str
    disclaimer: str
