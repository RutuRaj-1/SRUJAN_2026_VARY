"""Firestore schemas for citizen sessions, facts, document checks, evaluations, plans, and events."""

from datetime import date, datetime
import re
from typing import Any, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.enums import (
    DocumentStatus,
    DomainSlug,
    FactProvenance,
    FactValueType,
    PlanStatus,
    RuleCoverageLevel,
    StatusProvenance,
    SupportedLocale,
    TaskStatus,
    TriStateResult,
    WorkflowStage,
)
from app.security.boundary import validate_identifier

_UNMASKED_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")


class SessionDoc(BaseModel):
    """Firestore `sessions` collection document for scoped guest or saved sessions."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    guest_token_hash: str | None = Field(default=None, max_length=128)
    locale: SupportedLocale = "mr-IN"
    voice_output_enabled: bool = False
    consent_accepted: bool = False
    active_stage: WorkflowStage = "locale"
    confirmed_need_query: str | None = Field(default=None, max_length=1000)
    confirmed_domain_id: DomainSlug | None = None
    confirmed_state_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    candidate_scheme_ids: list[str] = Field(default_factory=list, max_length=10)
    candidate_scheme_version_ids: list[str] = Field(default_factory=list, max_length=10)
    skipped_fact_keys: list[str] = Field(default_factory=list, max_length=64)
    selected_scheme_id: str | None = Field(default=None, max_length=128)
    selected_scheme_version_id: str | None = Field(default=None, max_length=128)
    active_plan_id: str | None = Field(default=None, max_length=128)
    created_at: datetime
    updated_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def _validate_session(self) -> "SessionDoc":
        validate_identifier(self.id, "session.id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        if not self.owner_id and not (self.guest_token_hash and self.guest_token_hash.strip()):
            raise ValueError("Session must define owner_id or guest_token_hash.")
        if self.expires_at <= self.created_at:
            raise ValueError("Session expires_at must be after created_at.")
        if self.selected_scheme_id:
            validate_identifier(self.selected_scheme_id, "selected_scheme_id")
        if self.selected_scheme_version_id:
            validate_identifier(self.selected_scheme_version_id, "selected_scheme_version_id")
        if self.active_plan_id:
            validate_identifier(self.active_plan_id, "active_plan_id")
        for sid in self.candidate_scheme_ids:
            validate_identifier(sid, "candidate_scheme_id")
        for svid in self.candidate_scheme_version_ids:
            validate_identifier(svid, "candidate_scheme_version_id")
        for fkey in self.skipped_fact_keys:
            validate_identifier(fkey, "skipped_fact_key")
        return self


class FactDoc(BaseModel):
    """Firestore `facts` document storing confirmed/typed citizen attributes."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    fact_key: str = Field(min_length=1, max_length=128)
    value: Union[str, int, float, bool]
    value_type: FactValueType
    units: str | None = Field(default=None, max_length=32)
    provenance: FactProvenance
    confirmed: bool = False
    confirmed_at: datetime | None = None
    updated_at: datetime

    @model_validator(mode="after")
    def _validate_fact(self) -> "FactDoc":
        validate_identifier(self.id, "fact.id")
        validate_identifier(self.session_id, "session_id")
        validate_identifier(self.fact_key, "fact_key")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")

        if self.value_type == "boolean" and not isinstance(self.value, bool):
            raise ValueError("Fact with value_type='boolean' must have a bool value.")
        if self.value_type == "integer" and (
            isinstance(self.value, bool) or not isinstance(self.value, int)
        ):
            raise ValueError("Fact with value_type='integer' must have an int value.")
        if self.value_type == "number" and (
            isinstance(self.value, bool) or not isinstance(self.value, (int, float))
        ):
            raise ValueError("Fact with value_type='number' must have a numeric value.")
        if self.value_type in ("string", "enum", "date") and not isinstance(self.value, str):
            raise ValueError(f"Fact with value_type='{self.value_type}' must have a string value.")
        return self


class DocumentCheckDoc(BaseModel):
    """Firestore `document_checks` document tracking readiness without raw uploads."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    document_type_id: str = Field(min_length=1, max_length=128)
    status: DocumentStatus
    reported_available: bool | None = None
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    confirmed_fields: dict[str, Any] = Field(default_factory=dict)
    ocr_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    expiry_date: date | None = None
    mismatch_notes: list[str] = Field(default_factory=list)
    is_synthetic_sample: bool = False
    updated_at: datetime

    @model_validator(mode="after")
    def _validate_doc_check(self) -> "DocumentCheckDoc":
        validate_identifier(self.id, "document_check.id")
        validate_identifier(self.session_id, "session_id")
        validate_identifier(self.document_type_id, "document_type_id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        return self


class RuleEvaluationDetail(BaseModel):
    """Per-rule tri-state outcome with source reference and field attribution."""

    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(min_length=1, max_length=128)
    result: TriStateResult
    reason_code: str = Field(min_length=1, max_length=128)
    source_version_id: str = Field(min_length=1, max_length=128)
    satisfied_fields: list[str] = Field(default_factory=list)
    unmet_fields: list[str] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)


class EvaluationDoc(BaseModel):
    """Firestore `evaluations` document recording deterministic tri-state screening."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    scheme_id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str = Field(min_length=1, max_length=128)
    overall_result: TriStateResult
    coverage_level: RuleCoverageLevel
    rule_details: list[RuleEvaluationDetail] = Field(default_factory=list)
    fact_ids_used: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    contradictory_fields: list[str] = Field(default_factory=list)
    facts_fingerprint: str | None = Field(default=None, max_length=128)
    is_valid: bool = True
    invalidated_reason: str | None = Field(default=None, max_length=128)
    invalidated_at: datetime | None = None
    evaluated_at: datetime

    @model_validator(mode="after")
    def _validate_eval(self) -> "EvaluationDoc":
        validate_identifier(self.id, "evaluation.id")
        validate_identifier(self.session_id, "session_id")
        validate_identifier(self.scheme_id, "scheme_id")
        validate_identifier(self.scheme_version_id, "scheme_version_id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        return self


class PlanDoc(BaseModel):
    """Firestore `plans` document persisting citizen workflow progress and blockers."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    scheme_id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str = Field(min_length=1, max_length=128)
    evaluation_id: str | None = Field(default=None, max_length=128)
    revision: int = Field(default=1, ge=1)
    stage: WorkflowStage
    status: PlanStatus
    blocked_by_task_ids: list[str] = Field(default_factory=list)
    current_task_id: str | None = Field(default=None, max_length=128)
    readiness_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def _validate_plan(self) -> "PlanDoc":
        validate_identifier(self.id, "plan.id")
        validate_identifier(self.session_id, "session_id")
        validate_identifier(self.scheme_id, "scheme_id")
        validate_identifier(self.scheme_version_id, "scheme_version_id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        if self.evaluation_id:
            validate_identifier(self.evaluation_id, "evaluation_id")
        if self.current_task_id:
            validate_identifier(self.current_task_id, "current_task_id")
        return self


class PlanTaskDoc(BaseModel):
    """Firestore `plan_tasks` document tracking ordered application & prerequisite tasks."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    plan_id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    order: int = Field(ge=1)
    task_type: Literal["application_step", "prerequisite_service", "document_group"]
    source_ref_id: str = Field(min_length=1, max_length=128)
    source_version_id: str = Field(min_length=1, max_length=128)
    title: dict[SupportedLocale, str]
    status: TaskStatus
    depends_on_task_ids: list[str] = Field(default_factory=list)
    blocker_reason: str | None = Field(default=None, max_length=512)
    completion_provenance: StatusProvenance | None = None
    completed_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_task(self) -> "PlanTaskDoc":
        validate_identifier(self.id, "plan_task.id")
        validate_identifier(self.plan_id, "plan_id")
        validate_identifier(self.session_id, "session_id")
        validate_identifier(self.source_ref_id, "source_ref_id")
        validate_identifier(self.source_version_id, "source_version_id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.title.get(locale, "").strip():
                raise ValueError(f"PlanTask title missing for locale {locale}.")
        return self


class StatusEventDoc(BaseModel):
    """Firestore `status_events` document separating self-reported vs verified progress."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    plan_id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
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
    masked_reference: str | None = Field(default=None, max_length=64)
    recorded_at: datetime

    @model_validator(mode="after")
    def _validate_event(self) -> "StatusEventDoc":
        validate_identifier(self.id, "status_event.id")
        validate_identifier(self.plan_id, "plan_id")
        validate_identifier(self.session_id, "session_id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        if self.masked_reference and _UNMASKED_AADHAAR_RE.search(self.masked_reference):
            raise ValueError("Unmasked 12-digit identifier numbers are forbidden in status_events.")
        return self
