"""Strict Pydantic schemas for categorized scheme shortlisting and scheme selection."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.catalogue import BenefitSummary, JurisdictionSpec
from app.schemas.discovery import SchemeSourceReference
from app.schemas.eligibility import ConditionEvaluationDetail, MissingFactDetail, SkippedCandidateReason
from app.schemas.enums import (
    ApplicationChannel,
    BeneficiaryType,
    DomainSlug,
    RuleCoverageLevel,
    SupportedLocale,
    TriStateResult,
)
from app.security.boundary import validate_identifier


class DocumentGroupSummaryItem(BaseModel):
    """Published document requirement group summary exposed for scheme comparison."""

    model_config = ConfigDict(extra="forbid")

    group_id: str
    title: str
    min_required: int = Field(ge=1)
    is_mandatory: bool = True
    document_labels: list[str] = Field(default_factory=list)


class ShortlistedSchemeItem(BaseModel):
    """Categorized, ranked scheme card entry grounded in valid Firestore evaluations."""

    model_config = ConfigDict(extra="forbid")

    evaluation_id: str
    scheme_id: str
    scheme_version_id: str
    revision: int = Field(ge=1)
    primary_domain_id: DomainSlug
    official_name: str
    localized_title: str
    localized_summary: str
    eligibility_overview: str
    beneficiary_type: BeneficiaryType
    jurisdiction: JurisdictionSpec
    application_channel: ApplicationChannel
    coverage_status: Literal["REVIEWED_DISCOVERY", "WORKFLOW_READY"]
    coverage_level: RuleCoverageLevel
    official_url: str | None = None
    benefit_summary: BenefitSummary
    overall_status: TriStateResult
    relevance_score: float = Field(ge=0.0)
    satisfied_conditions: list[ConditionEvaluationDetail] = Field(default_factory=list)
    failed_conditions: list[ConditionEvaluationDetail] = Field(default_factory=list)
    missing_facts: list[MissingFactDetail] = Field(default_factory=list)
    contradictory_fields: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    document_requirements: list[DocumentGroupSummaryItem] = Field(default_factory=list)
    evaluated_at: datetime


class ShortlistGroupCounts(BaseModel):
    """Category totals across valid shortlist items."""

    model_config = ConfigDict(extra="forbid")

    eligible: int = Field(default=0, ge=0)
    potentially_eligible: int = Field(default=0, ge=0)
    unmet: int = Field(default=0, ge=0)
    total: int = Field(default=0, ge=0)


class SchemeShortlistResponse(BaseModel):
    """Response from GET /api/v1/schemes/shortlist."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    eligible: list[ShortlistedSchemeItem] = Field(default_factory=list)
    potentially_eligible: list[ShortlistedSchemeItem] = Field(default_factory=list)
    unmet: list[ShortlistedSchemeItem] = Field(default_factory=list)
    skipped_candidates: list[SkippedCandidateReason] = Field(default_factory=list)
    counts: ShortlistGroupCounts
    selected_scheme_id: str | None = None
    selected_scheme_version_id: str | None = None
    invalidated_evaluation_ids: list[str] = Field(default_factory=list)
    refreshed_due_to_stale: bool = False
    voice_summary_text: str
    disclaimer: str


class SelectSchemeRequest(BaseModel):
    """Payload for POST /api/v1/schemes/select."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str | None = Field(default=None, max_length=128)

    @field_validator("scheme_id")
    @classmethod
    def _check_scheme_id(cls, value: str) -> str:
        return validate_identifier(value, "scheme_id")

    @field_validator("scheme_version_id")
    @classmethod
    def _check_version_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_identifier(value, "scheme_version_id")


class SelectSchemeResponse(BaseModel):
    """Verified selection confirmation & safe next-stage routing guidance."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    selected_scheme_id: str
    selected_scheme_version_id: str
    overall_status: TriStateResult
    can_proceed_to_apply: bool
    requires_eligibility_clarification: bool
    next_recommended_route: Literal["/apply", "/eligibility", "/schemes"]
    message: str
    disclaimer: str
