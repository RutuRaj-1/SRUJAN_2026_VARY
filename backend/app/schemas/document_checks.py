"""Strict Pydantic schemas for document readiness checks, group satisfaction, and local OCR."""

from datetime import date, datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.enums import DocumentStatus, SupportedLocale
from app.security.boundary import validate_identifier

DocumentApplicability = Literal[
    "required",
    "applicable_confirmed",
    "conditional_unconfirmed",
    "not_applicable",
]


class DocumentMemberReadiness(BaseModel):
    """Status and confirmation details for an individual document option inside a group."""

    model_config = ConfigDict(extra="forbid")

    document_type_id: str
    code: str
    label: str
    issuer: str
    validity_days: int | None = None
    is_preferred: bool = False
    generated_during_application: bool = False
    note: str | None = None
    status: DocumentStatus = "NOT_PROVIDED"
    reported_available: bool | None = None
    expiry_date: date | None = None
    confirmed_fields: dict[str, Any] = Field(default_factory=dict)
    ocr_confidence: float | None = None
    mismatch_notes: list[str] = Field(default_factory=list)
    is_synthetic_sample: bool = False
    group_satisfied_by_this: bool = False
    updated_at: datetime | None = None


class DocumentGroupReadiness(BaseModel):
    """Group-level mandatory/conditional/alternative readiness assessment."""

    model_config = ConfigDict(extra="forbid")

    group_id: str
    title: str
    min_required: int = Field(ge=1)
    is_mandatory: bool
    applicability: DocumentApplicability
    condition_description: str | None = None
    group_status: DocumentStatus
    satisfied_count: int = Field(ge=0)
    is_group_satisfied: bool
    counts_toward_readiness: bool
    selected_alternative_id: str | None = None
    source_version_id: str
    members: list[DocumentMemberReadiness] = Field(default_factory=list)


class DocumentReadinessSummary(BaseModel):
    """Group-based readiness progress strictly counting required/applicable groups."""

    model_config = ConfigDict(extra="forbid")

    applicable_groups_total: int = Field(ge=0)
    satisfied_groups_count: int = Field(ge=0)
    missing_or_incomplete_groups: int = Field(ge=0)
    conditional_unconfirmed_groups: int = Field(ge=0)
    not_applicable_groups: int = Field(ge=0)
    readiness_percent: float = Field(ge=0.0, le=100.0)
    overall_ready: bool
    separate_from_eligibility_note: str


class DocumentRequirementsResponse(BaseModel):
    """Complete response from GET /api/v1/documents/requirements and POST /check."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    scheme_id: str
    scheme_version_id: str
    scheme_title: str
    groups: list[DocumentGroupReadiness] = Field(default_factory=list)
    summary: DocumentReadinessSummary
    ocr_enabled: bool
    image_ocr_available: bool
    max_upload_bytes: int
    voice_summary_text: str
    disclaimer: str


class DocumentCheckSubmitRequest(BaseModel):
    """Authenticated request payload for POST /api/v1/documents/check."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str | None = Field(default=None, max_length=128)
    document_type_id: str = Field(min_length=1, max_length=128)
    action: Literal[
        "confirm_available",
        "mark_missing",
        "report_incomplete",
        "confirm_ocr",
        "reset",
    ] = "confirm_available"
    reported_available: bool | None = None
    expiry_date: date | None = None
    confirmed_fields: dict[str, Any] = Field(default_factory=dict)
    ocr_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    mismatch_notes: list[str] = Field(default_factory=list, max_length=10)
    explicit_confirmation: bool = False
    is_synthetic_sample: bool = False
    locale: SupportedLocale | None = None

    @field_validator("document_type_id")
    @classmethod
    def _validate_doc_id(cls, value: str) -> str:
        return validate_identifier(value, "document_type_id")

    @field_validator("scheme_id")
    @classmethod
    def _validate_scheme_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_identifier(value, "scheme_id")

    @model_validator(mode="after")
    def _validate_action_requirements(self) -> "DocumentCheckSubmitRequest":
        if self.action == "confirm_ocr" and not self.explicit_confirmation:
            raise ValueError(
                "OCR-extracted document details require explicit_confirmation=true before saving."
            )
        return self


class OcrExtractionPreviewResponse(BaseModel):
    """Ephemeral in-memory OCR extraction preview (never auto-persisted or treated as verification)."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    document_type_id: str
    filename: str
    content_type: str
    extraction_engine: Literal["pypdf_local", "tesseract_local", "unavailable"]
    status: Literal["extracted_unconfirmed", "ocr_uncertain", "ocr_unavailable"]
    confidence: float = Field(ge=0.0, le=1.0)
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    detected_expiry_date: date | None = None
    warnings: list[str] = Field(default_factory=list)
    persisted_file: Literal[False] = False
    transmitted_to_external_ai: Literal[False] = False
    requires_explicit_confirmation: Literal[True] = True
    disclaimer: str
