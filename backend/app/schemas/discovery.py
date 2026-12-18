"""Strict Pydantic schemas for multilingual intent extraction and review-gated discovery."""

from datetime import datetime
from typing import Literal, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.catalogue import BenefitSummary, JurisdictionSpec
from app.schemas.enums import (
    ApplicationChannel,
    BeneficiaryType,
    DomainSlug,
    FactValueType,
    RuleCoverageLevel,
    SupportedLocale,
)
from app.security.boundary import validate_identifier


class InferredFactItem(BaseModel):
    """Attribute tentatively inferred from text; ALWAYS unconfirmed until citizen verification."""

    model_config = ConfigDict(extra="forbid")

    fact_key: str = Field(min_length=1, max_length=128)
    value: Union[str, int, float, bool]
    value_type: FactValueType
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    confirmed: Literal[False] = False
    needs_explicit_confirmation: bool = True
    source_phrase: str | None = Field(default=None, max_length=256)

    @field_validator("fact_key")
    @classmethod
    def _check_fact_key(cls, value: str) -> str:
        return validate_identifier(value, "inferred_fact.fact_key")


class ExtractedIntent(BaseModel):
    """Structured intent extracted from citizen text across mr-IN, hi-IN, and en-IN."""

    model_config = ConfigDict(extra="forbid")

    normalized_query: str = Field(min_length=1, max_length=1000)
    detected_language: SupportedLocale
    primary_domain: DomainSlug | None = None
    candidate_domains: list[DomainSlug] = Field(default_factory=list, max_length=5)
    assistance_required: str | None = Field(default=None, max_length=160)
    beneficiary_type: BeneficiaryType | None = None
    state_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    keywords: list[str] = Field(default_factory=list, max_length=16)
    inferred_facts: list[InferredFactItem] = Field(default_factory=list, max_length=10)
    missing_context: list[str] = Field(default_factory=list, max_length=10)
    ambiguous: bool = False
    clarifying_prompt: str | None = Field(default=None, max_length=400)
    provider_used: Literal["sarvam", "gemini", "rule_fallback"] = "rule_fallback"
    model_used: str | None = None


class DiscoverySearchRequest(BaseModel):
    """Citizen search request for POST /api/v1/discovery/search."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=1000)
    language_code: SupportedLocale | None = None
    state_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    domain_hint: DomainSlug | None = None
    limit: int = Field(default=10, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def _strip_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Discovery search query cannot be empty.")
        return cleaned


class SchemeSourceReference(BaseModel):
    """Verified source provenance attached to each returned discovery candidate."""

    model_config = ConfigDict(extra="forbid")

    source_version_id: str = Field(min_length=1, max_length=128)
    source_url: str | None = None
    publisher: str
    retrieved_at: datetime | None = None


class DiscoveryCandidateItem(BaseModel):
    """Review-gated scheme candidate returned from discovery retrieval."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str
    canonical_slug: str
    scheme_version_id: str
    revision: int = Field(ge=1)
    primary_domain_id: DomainSlug
    official_name: str
    localized_title: str
    localized_summary: str
    beneficiary_type: BeneficiaryType
    jurisdiction: JurisdictionSpec
    application_channel: ApplicationChannel
    coverage_status: Literal["REVIEWED_DISCOVERY", "WORKFLOW_READY"]
    coverage_level: RuleCoverageLevel
    official_url: str | None = None
    benefit_summary: BenefitSummary
    source_references: list[SchemeSourceReference] = Field(min_length=1)
    match_score: float = Field(ge=0.0)
    match_reasons: list[str] = Field(min_length=1)


class DiscoverySearchResponse(BaseModel):
    """Complete response from POST /api/v1/discovery/search."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    intent: ExtractedIntent
    candidates: list[DiscoveryCandidateItem] = Field(default_factory=list, max_length=10)
    total_matched: int = Field(ge=0)
    catalogue_empty: bool = False
    no_match: bool = False
    fallback_used: bool = False
    notice: str | None = None
    disclaimer: str
