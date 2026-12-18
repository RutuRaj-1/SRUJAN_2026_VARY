"""Normalization of extracted source records into DRAFT Pydantic models and JSON files."""

from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ingestion.extractor import ExtractedSchemeRaw, FieldEvidence
from app.ingestion.manifest import SourceManifestEntry
from app.schemas.catalogue import (
    BenefitSummary,
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.integrity import (
    build_localization_id,
    build_scheme_version_id,
    build_source_version_id,
)

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DMY_DATE_RE = re.compile(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$")


class ExtractedSectionNotes(BaseModel):
    """Structured draft notes preserving raw extracted bullets and missingness."""

    model_config = ConfigDict(extra="forbid")

    eligibility_conditions: list[str] = Field(default_factory=list)
    required_documents: list[str] = Field(default_factory=list)
    application_steps_text: list[str] = Field(default_factory=list)
    raw_deadline_text: str | None = None
    candidate_application_links: list[str] = Field(default_factory=list)


class DraftCatalogueRecord(BaseModel):
    """Complete DRAFT record persisted in `data/drafts/{domain}/{scheme_id}.json`."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    record_state: Literal["DRAFT"] = "DRAFT"
    is_synthetic: Literal[False] = False
    content_hash: str = Field(min_length=16, max_length=128)
    source_version: SourceVersionDoc
    scheme: SchemeDoc
    scheme_version: SchemeVersionDoc
    localizations: list[SchemeLocalizationDoc] = Field(default_factory=list)
    extracted_sections: ExtractedSectionNotes
    field_evidence: dict[str, FieldEvidence] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _enforce_draft_only(self) -> "DraftCatalogueRecord":
        if self.source_version.approval_state != "DRAFT":
            raise ValueError("Ingestion normalizer can only emit DRAFT source_versions.")
        if self.scheme_version.coverage_status != "DRAFT":
            raise ValueError("Ingestion normalizer can only emit DRAFT scheme_versions.")
        if self.scheme_version.is_immutable:
            raise ValueError("DRAFT scheme_versions cannot be marked immutable.")
        if self.scheme.is_synthetic or self.scheme_version.is_synthetic or self.source_version.is_synthetic:
            raise ValueError("DraftCatalogueRecord cannot contain synthetic records.")
        return self


def make_canonical_slug(title: str, source_id: str) -> str:
    """Create a deterministic URL-safe canonical slug."""
    base = _NON_ALNUM_RE.sub("-", title.lower()).strip("-")
    if not base:
        base = _NON_ALNUM_RE.sub("-", source_id.lower()).strip("-")
    short_hash = hashlib.sha256(f"{source_id}:{title.lower()}".encode("utf-8")).hexdigest()[:6]
    return f"{base[:96]}-{short_hash}"


def make_canonical_scheme_id(domain: str, title: str, source_id: str) -> str:
    """Create a deterministic Firestore-safe canonical scheme document ID."""
    domain_prefix = _NON_ALNUM_RE.sub("_", domain.lower()).strip("_")
    name_part = _NON_ALNUM_RE.sub("_", title.lower()).strip("_")[:48]
    digest = hashlib.sha256(f"{domain}:{source_id}:{title.lower()}".encode("utf-8")).hexdigest()[:8]
    core = f"{domain_prefix}_{name_part}_{digest}" if name_part else f"{domain_prefix}_{digest}"
    return core[:120].strip("_")


def parse_optional_iso_date(raw_date: str | None) -> date | None:
    """Parse unambiguous ISO or DD/MM/YYYY dates; return None if uncertain/unparseable."""
    if not raw_date:
        return None
    cleaned = raw_date.strip()
    if _ISO_DATE_RE.fullmatch(cleaned):
        try:
            return date.fromisoformat(cleaned)
        except ValueError:
            return None
    dmy = _DMY_DATE_RE.fullmatch(cleaned)
    if dmy:
        day, month, year = int(dmy.group(1)), int(dmy.group(2)), int(dmy.group(3))
        try:
            return date(year, month, day)
        except ValueError:
            return None
    return None


def compute_record_hash(payload: dict) -> str:
    """Compute canonical SHA-256 content hash for deduplication and version tracking."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_to_draft_record(
    extracted: ExtractedSchemeRaw,
    entry: SourceManifestEntry,
    *,
    content_checksum: str,
    retrieved_at: datetime,
    scheme_revision: int = 1,
    official_url_validator=None,
) -> DraftCatalogueRecord:
    """Normalize extracted scheme fields into a strict DRAFT catalogue record."""
    title = (extracted.official_name or entry.document_title).strip()
    source_version_id = build_source_version_id(entry.source_id, entry.source_version)
    scheme_id = make_canonical_scheme_id(entry.domain, title, entry.source_id)
    canonical_slug = make_canonical_slug(title, entry.source_id)
    scheme_version_id = build_scheme_version_id(scheme_id, scheme_revision)

    # Only select an official application link that matches the allowlist if validator provided
    candidate_link: str | None = None
    for link in extracted.official_application_links:
        if official_url_validator is None:
            candidate_link = link
            break
        try:
            official_url_validator(link)
            candidate_link = link
            break
        except Exception:
            continue
    official_app_url = candidate_link or entry.canonical_url

    source_version = SourceVersionDoc(
        id=source_version_id,
        source_id=entry.source_id,
        version=entry.source_version,
        url=entry.canonical_url,
        publisher=entry.issuing_authority,
        document_title=entry.document_title,
        evidence_locator=extracted.evidence["official_name"].evidence_locator
        if "official_name" in extracted.evidence
        else "document_root",
        checksum=content_checksum,
        retrieved_at=retrieved_at,
        reviewed_at=None,
        reviewer_id=None,
        effective_from=None,
        effective_to=None,
        approval_state="DRAFT",
        supersedes_id=None,
        is_synthetic=False,
    )

    scheme = SchemeDoc(
        id=scheme_id,
        canonical_slug=canonical_slug,
        primary_domain_id=entry.domain,
        secondary_tags=[],
        beneficiary_type=entry.beneficiary_type,
        active_version_id=None,  # Never set active_version_id until reviewer approves.
        is_synthetic=False,
    )

    benefit_desc = (
        {entry.language: extracted.benefits_text[:1000]}
        if extracted.benefits_text
        else {}
    )
    benefit = BenefitSummary(
        benefit_type="unspecified" if not extracted.benefits_text else "financial_or_service",
        amount_inr=extracted.benefit_amount_inr,
        amount_description=benefit_desc,
        recurring=False,
    )

    parsed_deadline = parse_optional_iso_date(extracted.deadline_text)

    scheme_version = SchemeVersionDoc(
        id=scheme_version_id,
        scheme_id=scheme_id,
        revision=scheme_revision,
        official_name=title,
        aliases={entry.language: [title]},
        jurisdiction=entry.jurisdiction,
        beneficiary_type=entry.beneficiary_type,
        coverage_status="DRAFT",
        coverage_level="incomplete",
        application_channel=entry.application_channel,
        official_url=official_app_url,
        benefit=benefit,
        effective_from=None,
        effective_to=None,
        application_deadline=parsed_deadline,
        processing_time_text={},
        issuing_authority=entry.issuing_authority,
        source_version_ids=[source_version_id],
        published_at=None,
        is_immutable=False,
        is_synthetic=False,
    )

    summary_text = extracted.description or "Pending editorial extraction review."
    eligibility_overview = (
        "; ".join(extracted.eligibility_conditions[:5])
        if extracted.eligibility_conditions
        else "Eligibility conditions pending editorial extraction review."
    )
    localization = SchemeLocalizationDoc(
        id=build_localization_id(scheme_version_id, entry.language),
        scheme_version_id=scheme_version_id,
        locale=entry.language,
        title=title,
        summary=summary_text[:4000],
        eligibility_overview=eligibility_overview[:4000],
        important_notes=[],
        source_version_ids=[source_version_id],
        reviewed_at=None,
        is_synthetic=False,
    )

    sections = ExtractedSectionNotes(
        eligibility_conditions=extracted.eligibility_conditions,
        required_documents=extracted.required_documents,
        application_steps_text=extracted.application_steps_text,
        raw_deadline_text=extracted.deadline_text,
        candidate_application_links=extracted.official_application_links,
    )

    content_hash = compute_record_hash(
        {
            "scheme": scheme.model_dump(mode="json"),
            "scheme_version": scheme_version.model_dump(mode="json"),
            "extracted_sections": sections.model_dump(mode="json"),
            "source_checksum": content_checksum,
        }
    )

    return DraftCatalogueRecord(
        content_hash=content_hash,
        source_version=source_version,
        scheme=scheme,
        scheme_version=scheme_version,
        localizations=[localization],
        extracted_sections=sections,
        field_evidence=extracted.evidence,
    )


def write_draft_record(record: DraftCatalogueRecord, data_root: Path) -> Path:
    """Persist a DRAFT record under `data/drafts/{domain}/{scheme_id}.json`."""
    domain = record.scheme.primary_domain_id
    out_dir = data_root / "drafts" / domain
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{record.scheme.id}.json"
    out_path.write_text(
        json.dumps(record.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out_path
