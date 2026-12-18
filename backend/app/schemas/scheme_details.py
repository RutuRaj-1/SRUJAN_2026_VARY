"""Strict Pydantic schemas for verified comprehensive scheme details."""

from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalogue import BenefitSummary, JurisdictionSpec
from app.schemas.eligibility import ConditionEvaluationDetail, MissingFactDetail
from app.schemas.enums import (
    ApplicationChannel,
    ApprovalState,
    BeneficiaryType,
    DomainSlug,
    RuleCoverageLevel,
    SupportedLocale,
    TriStateResult,
)


class SourceEvidenceDetail(BaseModel):
    """Detailed source provenance & freshness status for transparent verification."""

    model_config = ConfigDict(extra="forbid")

    source_version_id: str
    source_id: str
    version: int = Field(ge=1)
    url: str | None = None
    publisher: str
    document_title: str
    evidence_locator: str
    retrieved_at: datetime
    reviewed_at: datetime | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    approval_state: ApprovalState
    freshness_state: Literal["fresh", "expiring_soon", "unverified_date"]


class EligibilityCriterionSummary(BaseModel):
    """Human-readable rule criterion extracted strictly from verified rule AST."""

    model_config = ConfigDict(extra="forbid")

    rule_id: str
    field_key: str
    operator: str
    expected_summary: str
    reason_code: str
    source_version_id: str
    is_exclusion: bool = False


class DocumentAlternativeMemberDetail(BaseModel):
    """Acceptable document inside a conditional document requirement group."""

    model_config = ConfigDict(extra="forbid")

    document_type_id: str
    code: str
    label: str
    issuer: str | None = None
    validity_days: int | None = None
    is_preferred: bool = False
    note: str | None = None


class ConditionalDocumentGroupDetail(BaseModel):
    """Document group annotated deterministically against confirmed session facts."""

    model_config = ConfigDict(extra="forbid")

    group_id: str
    title: str
    min_required: int = Field(ge=1)
    is_mandatory: bool
    applicability: Literal[
        "required",
        "applicable_confirmed",
        "conditional_unconfirmed",
        "not_applicable",
    ]
    condition_description: str | None = None
    source_version_id: str
    availability_assumed: Literal[False] = False
    members: list[DocumentAlternativeMemberDetail] = Field(default_factory=list)


class PersonalizedAssessmentSnapshot(BaseModel):
    """Session-specific eligibility assessment snapshot for this scheme."""

    model_config = ConfigDict(extra="forbid")

    overall_status: TriStateResult
    evaluation_id: str | None = None
    satisfied_conditions: list[ConditionEvaluationDetail] = Field(default_factory=list)
    failed_conditions: list[ConditionEvaluationDetail] = Field(default_factory=list)
    missing_facts: list[MissingFactDetail] = Field(default_factory=list)
    contradictory_fields: list[str] = Field(default_factory=list)
    evaluated_at: datetime | None = None


class SchemeFieldAvailability(BaseModel):
    """Explicit indicators separating verified official values from unavailable fields."""

    model_config = ConfigDict(extra="forbid")

    has_amount_inr: bool
    has_application_deadline: bool
    has_processing_timeline: bool
    has_official_contact: bool
    has_document_requirements: bool
    has_important_notes: bool


class SchemeDetailsResponse(BaseModel):
    """Comprehensive, non-fabricated scheme detail view for /schemes inspection."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    scheme_id: str
    scheme_version_id: str
    revision: int = Field(ge=1)
    primary_domain_id: DomainSlug
    official_name: str
    localized_title: str
    aliases: list[str] = Field(default_factory=list)
    overview_summary: str
    eligibility_overview: str
    important_notes: list[str] = Field(default_factory=list)
    benefit_summary: BenefitSummary
    beneficiary_type: BeneficiaryType
    jurisdiction: JurisdictionSpec
    coverage_status: Literal["REVIEWED_DISCOVERY", "WORKFLOW_READY"]
    coverage_level: RuleCoverageLevel
    criteria: list[EligibilityCriterionSummary] = Field(default_factory=list)
    exclusions: list[EligibilityCriterionSummary] = Field(default_factory=list)
    personalized_assessment: PersonalizedAssessmentSnapshot | None = None
    document_groups: list[ConditionalDocumentGroupDetail] = Field(default_factory=list)
    application_channel: ApplicationChannel
    official_url: str | None = None
    portal_deep_links: list[str] = Field(default_factory=list)
    effective_from: date | None = None
    effective_to: date | None = None
    application_deadline: date | None = None
    processing_timeline: str | None = None
    official_contact_info: str | None = None
    issuing_authority: str
    published_at: datetime | None = None
    last_reviewed_at: datetime | None = None
    freshness_status: Literal["fresh", "expiring_soon", "unverified_date"]
    source_references: list[SourceEvidenceDetail] = Field(default_factory=list)
    availability: SchemeFieldAvailability
    spoken_explanation: str
    disclaimer: str
