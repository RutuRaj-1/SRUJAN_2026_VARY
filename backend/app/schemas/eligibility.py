"""Strict Pydantic schemas for deterministic tri-state eligibility assessment."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.discovery import SchemeSourceReference
from app.schemas.enums import RuleCoverageLevel, TriStateResult
from app.schemas.session import RuleEvaluationDetail
from app.security.boundary import validate_identifier


class ConditionEvaluationDetail(BaseModel):
    """Granular satisfied or failed leaf condition with source evidence attribution."""

    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(min_length=1, max_length=128)
    field_key: str = Field(min_length=1, max_length=128)
    result: TriStateResult
    reason_code: str = Field(min_length=1, max_length=128)
    source_version_id: str = Field(min_length=1, max_length=128)
    source_url: str | None = None
    publisher: str | None = None


class MissingFactDetail(BaseModel):
    """Canonical field needed to resolve an UNKNOWN eligibility criterion."""

    model_config = ConfigDict(extra="forbid")

    field_key: str = Field(min_length=1, max_length=128)
    reason_code: str = Field(min_length=1, max_length=128)
    source_version_id: str = Field(min_length=1, max_length=128)
    contradictory: bool = False


class SchemeEligibilityAssessment(BaseModel):
    """Deterministic tri-state eligibility outcome for a single WORKFLOW_READY scheme version."""

    model_config = ConfigDict(extra="forbid")

    evaluation_id: str
    scheme_id: str
    scheme_version_id: str
    revision: int = Field(ge=1)
    official_name: str
    overall_status: TriStateResult
    coverage_level: RuleCoverageLevel
    satisfied_conditions: list[ConditionEvaluationDetail] = Field(default_factory=list)
    failed_conditions: list[ConditionEvaluationDetail] = Field(default_factory=list)
    missing_facts: list[MissingFactDetail] = Field(default_factory=list)
    contradictory_fields: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    rule_details: list[RuleEvaluationDetail] = Field(default_factory=list)
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    fact_ids_used: list[str] = Field(default_factory=list)
    unconfirmed_facts_ignored_count: int = Field(default=0, ge=0)
    evaluated_at: datetime
    document_readiness_separate_note: str


class SkippedCandidateReason(BaseModel):
    """Explicit explanation when a candidate fails publication or freshness gates."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str
    scheme_version_id: str | None = None
    reason: Literal[
        "not_found",
        "not_workflow_ready",
        "stale_or_unpublished",
        "expired",
        "unapproved_source",
        "synthetic_blocked",
        "no_complete_rules",
    ]
    detail: str


class EligibilityEvaluateRequest(BaseModel):
    """Authenticated request payload for POST /api/v1/eligibility/evaluate."""

    model_config = ConfigDict(extra="forbid")

    scheme_ids: list[str] | None = Field(default=None, max_length=10)
    force_refresh: bool = False

    @field_validator("scheme_ids")
    @classmethod
    def _validate_scheme_ids(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for sid in value:
            cleaned.append(validate_identifier(sid, "scheme_id"))
        return list(dict.fromkeys(cleaned))


class EligibilityEvaluateResponse(BaseModel):
    """Deterministic eligibility screening response persisted to Firestore evaluations."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    evaluated_at: datetime
    assessments: list[SchemeEligibilityAssessment] = Field(default_factory=list)
    skipped_candidates: list[SkippedCandidateReason] = Field(default_factory=list)
    invalidated_evaluation_ids: list[str] = Field(default_factory=list)
    facts_fingerprint: str
    unconfirmed_facts_ignored: list[str] = Field(default_factory=list)
    contradictory_fact_keys: list[str] = Field(default_factory=list)
    disclaimer: str
