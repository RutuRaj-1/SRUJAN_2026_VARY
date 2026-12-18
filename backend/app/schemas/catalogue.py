"""Firestore catalogue, source, scheme, localization, and question schemas."""

from datetime import date, datetime
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.enums import (
    ApplicationChannel,
    ApprovalState,
    BeneficiaryType,
    CoverageStatus,
    DomainSlug,
    FactValueType,
    JurisdictionLevel,
    RuleCoverageLevel,
    SensitivityLevel,
    SupportedLocale,
)
from app.security.boundary import validate_identifier

_STATE_CODE_RE = re.compile(r"^[A-Z]{2}$")
_HTTP_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)


def _validate_http_url(value: str | None, field_name: str) -> str | None:
    if value is None:
        return None
    if not _HTTP_URL_RE.fullmatch(value.strip()):
        raise ValueError(f"{field_name} must be a valid http(s) URL.")
    return value.strip()


class JurisdictionSpec(BaseModel):
    """Explicit jurisdiction scope separating central, state, and district applicability."""

    model_config = ConfigDict(extra="forbid")

    level: JurisdictionLevel
    state_codes: list[str] = Field(default_factory=list)
    district_codes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_jurisdiction(self) -> "JurisdictionSpec":
        for code in self.state_codes:
            if not _STATE_CODE_RE.fullmatch(code):
                raise ValueError(f"Invalid two-letter state code: {code}")
        for dcode in self.district_codes:
            validate_identifier(dcode, "district_code")

        if self.level == "state" and not self.state_codes:
            raise ValueError("State-level jurisdiction requires at least one state_code.")
        if self.level == "district" and (not self.state_codes or not self.district_codes):
            raise ValueError("District-level jurisdiction requires state_codes and district_codes.")
        return self


class BenefitSummary(BaseModel):
    """Structured benefit summary grounded in verified scheme sources."""

    model_config = ConfigDict(extra="forbid")

    benefit_type: str = Field(min_length=1, max_length=64)
    amount_inr: float | None = Field(default=None, ge=0)
    amount_description: dict[SupportedLocale, str] = Field(default_factory=dict)
    recurring: bool = False


class DomainDoc(BaseModel):
    """Firestore `domains` collection document (one of the five core sectors)."""

    model_config = ConfigDict(extra="forbid")

    id: DomainSlug
    slug: DomainSlug
    name: dict[SupportedLocale, str]
    display_order: int = Field(ge=1, le=10)

    @model_validator(mode="after")
    def _validate_domain(self) -> "DomainDoc":
        if self.id != self.slug:
            raise ValueError("Domain id must equal slug.")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.name.get(locale, "").strip():
                raise ValueError(f"Domain name missing for locale {locale}.")
        return self


class SourceVersionDoc(BaseModel):
    """Firestore `source_versions` collection document tracking reviewed evidence."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    source_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    url: str = Field(min_length=8, max_length=2048)
    publisher: str = Field(min_length=1, max_length=256)
    document_title: str = Field(min_length=1, max_length=512)
    evidence_locator: str = Field(min_length=1, max_length=512)
    checksum: str = Field(min_length=8, max_length=128)
    retrieved_at: datetime
    reviewed_at: datetime | None = None
    reviewer_id: str | None = Field(default=None, max_length=128)
    effective_from: date | None = None
    effective_to: date | None = None
    approval_state: ApprovalState = "DRAFT"
    supersedes_id: str | None = Field(default=None, max_length=128)
    is_synthetic: bool = False

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        checked = _validate_http_url(value, "url")
        assert checked is not None
        return checked

    @model_validator(mode="after")
    def _validate_source_version(self) -> "SourceVersionDoc":
        validate_identifier(self.id, "source_version.id")
        validate_identifier(self.source_id, "source_id")
        if self.supersedes_id:
            validate_identifier(self.supersedes_id, "supersedes_id")
            if self.supersedes_id == self.id:
                raise ValueError("supersedes_id cannot reference itself.")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to cannot precede effective_from.")
        if self.approval_state == "APPROVED":
            if self.is_synthetic:
                raise ValueError("Synthetic source records cannot be APPROVED.")
            if self.reviewed_at is None or not (self.reviewer_id and self.reviewer_id.strip()):
                raise ValueError("APPROVED source_version requires reviewed_at and reviewer_id.")
        return self


class SchemeDoc(BaseModel):
    """Firestore `schemes` collection document representing canonical scheme identity."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    canonical_slug: str = Field(min_length=1, max_length=128)
    primary_domain_id: DomainSlug
    secondary_tags: list[str] = Field(default_factory=list)
    beneficiary_type: BeneficiaryType
    active_version_id: str | None = Field(default=None, max_length=128)
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_scheme(self) -> "SchemeDoc":
        validate_identifier(self.id, "scheme.id")
        validate_identifier(self.canonical_slug, "canonical_slug")
        if self.active_version_id is not None:
            validate_identifier(self.active_version_id, "active_version_id")
        return self


class SchemeVersionDoc(BaseModel):
    """Firestore `scheme_versions` collection document (immutable once published)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    scheme_id: str = Field(min_length=1, max_length=128)
    revision: int = Field(ge=1)
    official_name: str = Field(min_length=1, max_length=512)
    aliases: dict[SupportedLocale, list[str]] = Field(default_factory=dict)
    jurisdiction: JurisdictionSpec
    beneficiary_type: BeneficiaryType
    coverage_status: CoverageStatus = "DRAFT"
    coverage_level: RuleCoverageLevel = "incomplete"
    application_channel: ApplicationChannel
    official_url: str | None = Field(default=None, max_length=2048)
    benefit: BenefitSummary
    effective_from: date | None = None
    effective_to: date | None = None
    application_deadline: date | None = None
    processing_time_text: dict[SupportedLocale, str] = Field(default_factory=dict)
    issuing_authority: str = Field(min_length=1, max_length=256)
    source_version_ids: list[str] = Field(default_factory=list)
    published_at: datetime | None = None
    is_immutable: bool = False
    is_synthetic: bool = False

    @field_validator("official_url")
    @classmethod
    def _check_official_url(cls, value: str | None) -> str | None:
        return _validate_http_url(value, "official_url")

    @model_validator(mode="after")
    def _validate_version(self) -> "SchemeVersionDoc":
        validate_identifier(self.id, "scheme_version.id")
        validate_identifier(self.scheme_id, "scheme_id")
        for sid in self.source_version_ids:
            validate_identifier(sid, "source_version_id")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to cannot precede effective_from.")

        if self.coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
            if self.is_synthetic:
                raise ValueError(
                    "Synthetic records cannot have REVIEWED_DISCOVERY or WORKFLOW_READY status."
                )
            if not self.source_version_ids:
                raise ValueError(
                    "Published scheme versions require at least one source_version_id."
                )

        if self.coverage_status == "WORKFLOW_READY":
            if self.coverage_level != "complete":
                raise ValueError("WORKFLOW_READY scheme versions require coverage_level='complete'.")
            if self.application_channel == "official_portal" and not self.official_url:
                raise ValueError("WORKFLOW_READY portal schemes require an official_url.")

        return self


class SchemeLocalizationDoc(BaseModel):
    """Firestore `scheme_localizations` document storing locale-specific reviewed copy."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str = Field(min_length=1, max_length=128)
    locale: SupportedLocale
    title: str = Field(min_length=1, max_length=512)
    summary: str = Field(min_length=1, max_length=4000)
    eligibility_overview: str = Field(min_length=1, max_length=4000)
    important_notes: list[str] = Field(default_factory=list)
    source_version_ids: list[str] = Field(default_factory=list)
    reviewed_at: datetime | None = None
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_localization(self) -> "SchemeLocalizationDoc":
        validate_identifier(self.id, "scheme_localization.id")
        validate_identifier(self.scheme_version_id, "scheme_version_id")
        for sid in self.source_version_ids:
            validate_identifier(sid, "source_version_id")
        return self


class QuestionOption(BaseModel):
    """Selectable MCQ option with canonical value and localized labels."""

    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=128)
    labels: dict[SupportedLocale, str]

    @model_validator(mode="after")
    def _validate_labels(self) -> "QuestionOption":
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.labels.get(locale, "").strip():
                raise ValueError(f"Question option label missing for locale {locale}.")
        return self


class QuestionFieldDoc(BaseModel):
    """Firestore `fields` collection document defining a canonical question/fact schema."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    fact_key: str = Field(min_length=1, max_length=128)
    value_type: FactValueType
    units: str | None = Field(default=None, max_length=32)
    sensitivity: SensitivityLevel = "low"
    prompts: dict[SupportedLocale, str]
    help_text: dict[SupportedLocale, str] = Field(default_factory=dict)
    options: list[QuestionOption] = Field(default_factory=list)
    min_value: float | None = None
    max_value: float | None = None
    source_version_ids: list[str] = Field(default_factory=list)
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_field(self) -> "QuestionFieldDoc":
        validate_identifier(self.id, "field.id")
        validate_identifier(self.fact_key, "fact_key")
        if self.id != self.fact_key:
            raise ValueError("QuestionFieldDoc id must equal fact_key.")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.prompts.get(locale, "").strip():
                raise ValueError(f"Question prompt missing for locale {locale}.")
        if self.value_type == "enum" and not self.options:
            raise ValueError("Enum question fields require at least one option.")
        if self.min_value is not None and self.max_value is not None:
            if self.min_value > self.max_value:
                raise ValueError("Field min_value cannot exceed max_value.")
        for sid in self.source_version_ids:
            validate_identifier(sid, "source_version_id")
        return self


CatalogueStatusFilter = Literal["DRAFT", "REVIEWED_DISCOVERY", "WORKFLOW_READY"]
