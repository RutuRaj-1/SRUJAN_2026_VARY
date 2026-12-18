"""Controlled scheme review, publishing workflow, freshness checks, and transactional import."""

from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ingestion.errors import IngestionError
from app.ingestion.manifest import SourceManifest, load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord, compute_record_hash
from app.repositories.base import DocumentRepository, QueryOptions, TransactionSession
from app.repositories.errors import RepositoryAccessError
from app.schemas.catalogue import (
    DomainDoc,
    QuestionFieldDoc,
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.documents import (
    ApplicationStepDoc,
    DependencyEdgeDoc,
    DocumentGroupDoc,
    DocumentGroupMemberDoc,
    DocumentTypeDoc,
    PrerequisiteServiceDoc,
)
from app.schemas.enums import (
    ALL_DOMAIN_SLUGS,
    CoverageStatus,
    DomainSlug,
)
from app.schemas.integrity import CatalogueBundle, CatalogueIntegrityError
from app.schemas.rules import EligibilityRuleDoc
from app.security.boundary import AccessContext, validate_identifier

PUBLISHING_ROLES = frozenset({"reviewer", "admin", "system"})

ALLOWED_COVERAGE_TRANSITIONS: dict[CoverageStatus, frozenset[CoverageStatus]] = {
    "DRAFT": frozenset({"REVIEWED_DISCOVERY", "WORKFLOW_READY", "ARCHIVED"}),
    "REVIEWED_DISCOVERY": frozenset({"WORKFLOW_READY", "STALE", "ARCHIVED"}),
    "WORKFLOW_READY": frozenset({"STALE", "ARCHIVED"}),
    "STALE": frozenset({"REVIEWED_DISCOVERY", "WORKFLOW_READY", "ARCHIVED"}),
    "ARCHIVED": frozenset(),
}

DEFAULT_DOMAIN_NAMES: dict[DomainSlug, dict[str, str]] = {
    "social_welfare": {
        "mr-IN": "सामाजिक कल्याण आणि ज्येष्ठ नागरिक",
        "hi-IN": "सामाजिक कल्याण और वरिष्ठ नागरिक",
        "en-IN": "Social Welfare and Senior Citizens",
    },
    "energy_ev": {
        "mr-IN": "ऊर्जा आणि इलेक्ट्रिक वाहने",
        "hi-IN": "ऊर्जा और इलेक्ट्रिक वाहन",
        "en-IN": "Energy and Electric Mobility",
    },
    "finance_banking": {
        "mr-IN": "वित्त आणि बँकिंग योजना",
        "hi-IN": "वित्त और बैंकिंग योजनाएं",
        "en-IN": "Finance and Banking Programmes",
    },
    "education": {
        "mr-IN": "शिक्षण आणि शिष्यवृत्ती",
        "hi-IN": "शिक्षा और छात्रवृत्ति",
        "en-IN": "Student Education and Scholarships",
    },
    "women_empowerment": {
        "mr-IN": "महिला सक्षमीकरण",
        "hi-IN": "महिला सशक्तिकरण",
        "en-IN": "Women Empowerment",
    },
}


class PublishingError(IngestionError):
    """Base error for scheme review, publishing, and import workflows."""


class PublishingTransitionError(PublishingError):
    """Raised when a scheme status transition is invalid or lacks prerequisites."""


class VersionConflictError(PublishingError):
    """Raised when importing conflicts with an immutable published version."""


class AuditEventDoc(BaseModel):
    """Atomic audit record persisted in Firestore `audit` collection during publishing."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    event_type: Literal[
        "CATALOGUE_VERSION_PUBLISHED",
        "CATALOGUE_STATUS_UPDATED",
        "CATALOGUE_FLAGGED_STALE",
    ]
    actor_role: str = Field(min_length=1, max_length=32)
    actor_id: str = Field(min_length=1, max_length=128)
    scheme_id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str = Field(min_length=1, max_length=128)
    source_version_id: str | None = Field(default=None, max_length=128)
    from_status: CoverageStatus | None = None
    to_status: CoverageStatus
    content_hash: str = Field(min_length=1, max_length=128)
    details: str = Field(min_length=1, max_length=1000)
    recorded_at: datetime


class ReviewedCatalogueRecord(BaseModel):
    """Reviewed, publishable scheme package stored under `data/reviewed/{domain}/`."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    is_synthetic: Literal[False] = False
    content_hash: str = Field(min_length=16, max_length=128)
    reviewer_id: str = Field(min_length=1, max_length=128)
    reviewed_at: datetime
    source_version: SourceVersionDoc
    extra_source_versions: list[SourceVersionDoc] = Field(default_factory=list)
    scheme: SchemeDoc
    scheme_version: SchemeVersionDoc
    localizations: list[SchemeLocalizationDoc] = Field(min_length=1)
    fields: list[QuestionFieldDoc] = Field(default_factory=list)
    eligibility_rules: list[EligibilityRuleDoc] = Field(default_factory=list)
    document_types: list[DocumentTypeDoc] = Field(default_factory=list)
    document_groups: list[DocumentGroupDoc] = Field(default_factory=list)
    document_group_members: list[DocumentGroupMemberDoc] = Field(default_factory=list)
    prerequisite_services: list[PrerequisiteServiceDoc] = Field(default_factory=list)
    dependency_edges: list[DependencyEdgeDoc] = Field(default_factory=list)
    application_steps: list[ApplicationStepDoc] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_reviewed_contract(self) -> "ReviewedCatalogueRecord":
        validate_identifier(self.reviewer_id, "reviewer_id")
        if self.source_version.approval_state != "APPROVED":
            raise ValueError("ReviewedCatalogueRecord requires an APPROVED source_version.")
        for extra_src in self.extra_source_versions:
            if extra_src.approval_state != "APPROVED":
                raise ValueError(
                    f"Extra source_version '{extra_src.id}' in ReviewedCatalogueRecord must be APPROVED."
                )
            if extra_src.is_synthetic:
                raise ValueError("Synthetic records are forbidden in ReviewedCatalogueRecord.")
        if self.source_version.is_synthetic or self.scheme.is_synthetic or self.scheme_version.is_synthetic:
            raise ValueError("Synthetic records are forbidden in ReviewedCatalogueRecord.")
        if self.scheme_version.coverage_status not in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
            raise ValueError(
                "ReviewedCatalogueRecord requires coverage_status REVIEWED_DISCOVERY or WORKFLOW_READY."
            )
        if not self.scheme_version.is_immutable:
            raise ValueError("Published scheme_version in ReviewedCatalogueRecord must be immutable.")
        if self.scheme_version.published_at is None:
            raise ValueError("Published scheme_version requires published_at timestamp.")
        if self.scheme_version.scheme_id != self.scheme.id:
            raise ValueError("scheme_version.scheme_id must match scheme.id.")
        if self.source_version.id not in self.scheme_version.source_version_ids:
            raise ValueError("scheme_version.source_version_ids must cite source_version.id.")

        if self.scheme_version.coverage_status == "WORKFLOW_READY":
            if self.scheme_version.coverage_level != "complete":
                raise ValueError("WORKFLOW_READY record requires coverage_level='complete'.")
            if not self.eligibility_rules:
                raise ValueError("WORKFLOW_READY record requires at least one eligibility_rule.")
            if (
                self.scheme_version.application_channel == "official_portal"
                and not self.application_steps
            ):
                raise ValueError(
                    "WORKFLOW_READY official_portal record requires curated application_steps."
                )

        bundle = CatalogueBundle(
            source_versions=[self.source_version, *self.extra_source_versions],
            schemes=[self.scheme],
            scheme_versions=[self.scheme_version],
            scheme_localizations=self.localizations,
            fields=self.fields,
            eligibility_rules=self.eligibility_rules,
            document_types=self.document_types,
            document_groups=self.document_groups,
            document_group_members=self.document_group_members,
            prerequisite_services=self.prerequisite_services,
            dependency_edges=self.dependency_edges,
            application_steps=self.application_steps,
        )
        bundle.validate_integrity(allow_synthetic=False)
        return self


class ReviewFlag(BaseModel):
    """Non-destructive review flag emitted when source drift, expiry, or conflict is detected."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str
    scheme_version_id: str
    source_version_id: str | None = None
    reason: Literal[
        "CHECKSUM_CHANGED",
        "SOURCE_EXPIRED",
        "OUTDATED_RULE",
        "VERSION_CONFLICT",
    ]
    details: str
    recommended_status: CoverageStatus = "STALE"


class FreshnessAuditReport(BaseModel):
    """Summary of detected anomalies requiring editorial review."""

    model_config = ConfigDict(extra="forbid")

    checked_records: int = 0
    flagged_count: int = 0
    flags: list[ReviewFlag] = Field(default_factory=list)


class ImportExecutionResult(BaseModel):
    """Result summary of a transactional Firestore catalogue import."""

    model_config = ConfigDict(extra="forbid")

    records_processed: int = 0
    published_count: int = 0
    skipped_idempotent_count: int = 0
    audit_event_ids: list[str] = Field(default_factory=list)


class CatalogueStats(BaseModel):
    """Unique scheme counts and coverage breakdown across the five domains."""

    model_config = ConfigDict(extra="forbid")

    unique_schemes_total: int = 0
    unique_schemes_by_domain: dict[str, int] = Field(default_factory=dict)
    draft_count: int = 0
    reviewed_discovery_count: int = 0
    workflow_ready_count: int = 0
    stale_count: int = 0
    archived_count: int = 0
    flagged_for_review_count: int = 0


def assert_publishing_authorized(context: AccessContext) -> None:
    """Enforce that only reviewers, admins, or system operators may publish."""
    if context.actor_role not in PUBLISHING_ROLES:
        raise RepositoryAccessError(
            f"Role '{context.actor_role}' is not authorized to review or publish schemes."
        )


def assert_valid_coverage_transition(
    current_status: CoverageStatus,
    target_status: CoverageStatus,
) -> None:
    """Enforce the allowed scheme coverage state machine transitions."""
    allowed = ALLOWED_COVERAGE_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed:
        raise PublishingTransitionError(
            f"Invalid coverage transition from '{current_status}' to '{target_status}'."
        )


def promote_draft_to_reviewed(
    draft: DraftCatalogueRecord,
    context: AccessContext,
    *,
    reviewer_id: str,
    reviewed_at: datetime,
    target_status: Literal["REVIEWED_DISCOVERY", "WORKFLOW_READY"],
    manifest: SourceManifest | None = None,
    effective_from: date | None = None,
    effective_to: date | None = None,
    extra_source_versions: list[SourceVersionDoc] | None = None,
    fields: list[QuestionFieldDoc] | None = None,
    eligibility_rules: list[EligibilityRuleDoc] | None = None,
    document_types: list[DocumentTypeDoc] | None = None,
    document_groups: list[DocumentGroupDoc] | None = None,
    document_group_members: list[DocumentGroupMemberDoc] | None = None,
    prerequisite_services: list[PrerequisiteServiceDoc] | None = None,
    dependency_edges: list[DependencyEdgeDoc] | None = None,
    application_steps: list[ApplicationStepDoc] | None = None,
) -> ReviewedCatalogueRecord:
    """Promote a DRAFT record after explicit reviewer approval and source verification."""
    assert_publishing_authorized(context)
    validate_identifier(reviewer_id, "reviewer_id")
    assert_valid_coverage_transition(draft.scheme_version.coverage_status, target_status)

    if draft.is_synthetic or draft.scheme.is_synthetic or draft.scheme_version.is_synthetic:
        raise CatalogueIntegrityError("Synthetic records cannot be promoted or published.")

    if manifest is not None:
        manifest.assert_url_allowed(draft.source_version.url)
        if draft.scheme_version.official_url:
            manifest.assert_url_allowed(draft.scheme_version.official_url)

    if not draft.source_version.evidence_locator.strip() or not draft.source_version.checksum.strip():
        raise PublishingTransitionError("Verified evidence_locator and checksum are required.")
    if not draft.field_evidence:
        raise PublishingTransitionError("Extracted field_evidence is required before publishing.")

    approved_source = draft.source_version.model_copy(
        update={
            "approval_state": "APPROVED",
            "reviewed_at": reviewed_at,
            "reviewer_id": reviewer_id,
            "effective_from": effective_from or draft.source_version.effective_from,
            "effective_to": effective_to or draft.source_version.effective_to,
        }
    )
    approved_extra_sources = [
        src.model_copy(
            update={
                "approval_state": "APPROVED",
                "reviewed_at": src.reviewed_at or reviewed_at,
                "reviewer_id": src.reviewer_id or reviewer_id,
            }
        )
        for src in (extra_source_versions or [])
        if src.id != approved_source.id
    ]

    updated_localizations = [
        loc.model_copy(update={"reviewed_at": reviewed_at}) for loc in draft.localizations
    ]

    coverage_level = (
        "complete" if target_status == "WORKFLOW_READY" else draft.scheme_version.coverage_level
    )
    published_sv = draft.scheme_version.model_copy(
        update={
            "coverage_status": target_status,
            "coverage_level": coverage_level,
            "effective_from": effective_from or draft.scheme_version.effective_from,
            "effective_to": effective_to or draft.scheme_version.effective_to,
            "published_at": reviewed_at,
            "is_immutable": True,
        }
    )
    published_scheme = draft.scheme.model_copy(
        update={"active_version_id": published_sv.id}
    )

    payload_for_hash = {
        "scheme": published_scheme.model_dump(mode="json"),
        "scheme_version": published_sv.model_dump(mode="json"),
        "source_version": approved_source.model_dump(mode="json"),
        "localizations": [loc.model_dump(mode="json") for loc in updated_localizations],
    }
    content_hash = compute_record_hash(payload_for_hash)

    return ReviewedCatalogueRecord(
        content_hash=content_hash,
        reviewer_id=reviewer_id,
        reviewed_at=reviewed_at,
        source_version=approved_source,
        extra_source_versions=approved_extra_sources,
        scheme=published_scheme,
        scheme_version=published_sv,
        localizations=updated_localizations,
        fields=fields or [],
        eligibility_rules=eligibility_rules or [],
        document_types=document_types or [],
        document_groups=document_groups or [],
        document_group_members=document_group_members or [],
        prerequisite_services=prerequisite_services or [],
        dependency_edges=dependency_edges or [],
        application_steps=application_steps or [],
    )


def write_reviewed_record(record: ReviewedCatalogueRecord, data_root: Path) -> Path:
    """Persist a reviewed record JSON file under `data/reviewed/{domain}/{scheme_id}.json`."""
    domain = record.scheme.primary_domain_id
    out_dir = data_root / "reviewed" / domain
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{record.scheme.id}.json"
    out_path.write_text(
        json.dumps(record.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out_path


def load_reviewed_records(
    data_root: Path,
    *,
    manifest: SourceManifest | None = None,
    domain_filter: DomainSlug | None = None,
) -> list[ReviewedCatalogueRecord]:
    """Load and strictly validate all reviewed JSON files ready for Firestore import."""
    reviewed_root = data_root / "reviewed"
    if not reviewed_root.exists():
        return []

    records: list[ReviewedCatalogueRecord] = []
    seen_scheme_ids: set[str] = set()
    seen_slugs: set[str] = set()
    seen_version_ids: set[str] = set()

    for json_file in sorted(reviewed_root.rglob("*.json")):
        raw = json.loads(json_file.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("is_synthetic") is True:
            raise CatalogueIntegrityError(
                f"Synthetic record forbidden in reviewed catalogue: {json_file}"
            )
        record = ReviewedCatalogueRecord.model_validate(raw)
        if domain_filter and record.scheme.primary_domain_id != domain_filter:
            continue
        if manifest is not None:
            manifest.assert_url_allowed(record.source_version.url)
            for extra_src in record.extra_source_versions:
                manifest.assert_url_allowed(extra_src.url)
            if record.scheme_version.official_url:
                manifest.assert_url_allowed(record.scheme_version.official_url)

        if record.scheme.id in seen_scheme_ids:
            raise CatalogueIntegrityError(
                f"Duplicate scheme.id '{record.scheme.id}' in reviewed directory."
            )
        if record.scheme.canonical_slug in seen_slugs:
            raise CatalogueIntegrityError(
                f"Duplicate canonical_slug '{record.scheme.canonical_slug}' in reviewed directory."
            )
        if record.scheme_version.id in seen_version_ids:
            raise CatalogueIntegrityError(
                f"Duplicate scheme_version.id '{record.scheme_version.id}' in reviewed directory."
            )
        seen_scheme_ids.add(record.scheme.id)
        seen_slugs.add(record.scheme.canonical_slug)
        seen_version_ids.add(record.scheme_version.id)
        records.append(record)

    return records


def _build_domain_doc(slug: DomainSlug, order: int) -> DomainDoc:
    names = DEFAULT_DOMAIN_NAMES[slug]
    return DomainDoc(
        id=slug,
        slug=slug,
        name={"mr-IN": names["mr-IN"], "hi-IN": names["hi-IN"], "en-IN": names["en-IN"]},
        display_order=order,
    )


def _comparable_sv_payload(data: dict[str, Any]) -> dict[str, Any]:
    parsed = SchemeVersionDoc.model_validate(data)
    return parsed.model_dump(mode="json")


def _estimate_record_write_count(record: ReviewedCatalogueRecord) -> int:
    """Estimate maximum Firestore document writes needed to publish a single reviewed record."""
    return (
        5  # domain + scheme + scheme_version + primary source + audit
        + len(record.extra_source_versions)
        + len(record.localizations)
        + len(record.fields)
        + len(record.eligibility_rules)
        + len(record.document_types)
        + len(record.document_groups)
        + len(record.document_group_members)
        + len(record.prerequisite_services)
        + len(record.dependency_edges)
        + len(record.application_steps)
    )


def import_reviewed_records_transactional(
    records: list[ReviewedCatalogueRecord],
    repository: DocumentRepository,
    context: AccessContext,
    *,
    operator_id: str | None = None,
    max_writes_per_txn: int = 350,
) -> ImportExecutionResult:
    """Import validated reviewed records into Firestore atomically in bounded transactions."""
    assert_publishing_authorized(context)
    if not records:
        return ImportExecutionResult()

    actor_id = operator_id or context.owner_id or context.actor_role
    validate_identifier(actor_id, "actor_id")
    now = datetime.now(timezone.utc)

    # Chunk records so every atomic Firestore transaction stays strictly under the 500-write ceiling.
    batches: list[list[ReviewedCatalogueRecord]] = []
    current_batch: list[ReviewedCatalogueRecord] = []
    current_writes = 0
    for record in records:
        est = _estimate_record_write_count(record)
        if current_batch and (current_writes + est) > max_writes_per_txn:
            batches.append(current_batch)
            current_batch = [record]
            current_writes = est
        else:
            current_batch.append(record)
            current_writes += est
    if current_batch:
        batches.append(current_batch)

    aggregate = ImportExecutionResult()
    for batch in batches:
        def _txn_work(txn: TransactionSession, batch_records: list[ReviewedCatalogueRecord] = batch) -> ImportExecutionResult:
            # Phase 1: Execute all Firestore transaction reads before any writes.
            existing_domains: dict[str, dict[str, Any] | None] = {}
            existing_sources: dict[str, dict[str, Any] | None] = {}
            existing_schemes: dict[str, dict[str, Any] | None] = {}
            existing_versions: dict[str, dict[str, Any] | None] = {}

            for record in batch_records:
                domain_id = record.scheme.primary_domain_id
                if domain_id not in existing_domains:
                    existing_domains[domain_id] = txn.get("domains", domain_id)
                for src_doc in (record.source_version, *record.extra_source_versions):
                    if src_doc.id not in existing_sources:
                        existing_sources[src_doc.id] = txn.get("source_versions", src_doc.id)
                if record.scheme.id not in existing_schemes:
                    existing_schemes[record.scheme.id] = txn.get("schemes", record.scheme.id)
                if record.scheme_version.id not in existing_versions:
                    existing_versions[record.scheme_version.id] = txn.get(
                        "scheme_versions", record.scheme_version.id
                    )

            for scheme_data in existing_schemes.values():
                if scheme_data and isinstance(scheme_data.get("active_version_id"), str):
                    active_vid = scheme_data["active_version_id"]
                    if active_vid not in existing_versions:
                        existing_versions[active_vid] = txn.get("scheme_versions", active_vid)

            # Phase 2: Validate conflicts and idempotency before staging writes.
            to_publish: list[ReviewedCatalogueRecord] = []
            skipped = 0

            for record in batch_records:
                for src_doc in (record.source_version, *record.extra_source_versions):
                    existing_src = existing_sources[src_doc.id]
                    if existing_src is not None:
                        existing_src_model = SourceVersionDoc.model_validate(existing_src)
                        if existing_src_model.checksum != src_doc.checksum:
                            raise VersionConflictError(
                                f"SourceVersion '{src_doc.id}' checksum conflict."
                            )

                existing_sv = existing_versions[record.scheme_version.id]
                if existing_sv is not None:
                    existing_sv_model = SchemeVersionDoc.model_validate(existing_sv)
                    if (
                        existing_sv_model.model_dump(mode="json")
                        == record.scheme_version.model_dump(mode="json")
                    ):
                        skipped += 1
                        continue
                    if existing_sv_model.is_immutable:
                        raise VersionConflictError(
                            f"Immutable SchemeVersion '{record.scheme_version.id}' already exists with different payload."
                        )
                    raise VersionConflictError(
                        f"SchemeVersion '{record.scheme_version.id}' already exists; increment revision."
                    )

                existing_scheme = existing_schemes[record.scheme.id]
                if existing_scheme is not None:
                    existing_scheme_model = SchemeDoc.model_validate(existing_scheme)
                    if existing_scheme_model.canonical_slug != record.scheme.canonical_slug:
                        raise VersionConflictError(
                            f"Scheme '{record.scheme.id}' canonical_slug conflict."
                        )
                    if existing_scheme_model.primary_domain_id != record.scheme.primary_domain_id:
                        raise VersionConflictError(
                            f"Scheme '{record.scheme.id}' primary_domain_id conflict."
                        )
                    if existing_scheme_model.active_version_id:
                        active_data = existing_versions.get(existing_scheme_model.active_version_id)
                        if active_data is not None:
                            active_sv = SchemeVersionDoc.model_validate(active_data)
                            if record.scheme_version.revision <= active_sv.revision:
                                raise VersionConflictError(
                                    f"New SchemeVersion revision ({record.scheme_version.revision}) "
                                    f"must exceed active revision ({active_sv.revision})."
                                )

                to_publish.append(record)

            # Phase 3: Stage atomic writes and audit trail.
            written_domains: set[str] = set()
            written_sources: set[str] = set()
            audit_ids: list[str] = []

            for record in to_publish:
                domain_slug = record.scheme.primary_domain_id
                if existing_domains[domain_slug] is None and domain_slug not in written_domains:
                    order = list(ALL_DOMAIN_SLUGS).index(domain_slug) + 1
                    domain_doc = _build_domain_doc(domain_slug, order)
                    txn.create("domains", domain_doc.id, domain_doc.model_dump(mode="json"))
                    written_domains.add(domain_slug)

                for src_doc in (record.source_version, *record.extra_source_versions):
                    if (
                        existing_sources[src_doc.id] is None
                        and src_doc.id not in written_sources
                    ):
                        txn.create(
                            "source_versions",
                            src_doc.id,
                            src_doc.model_dump(mode="json"),
                        )
                        written_sources.add(src_doc.id)

                existing_scheme = existing_schemes[record.scheme.id]
                scheme_payload = record.scheme.model_dump(mode="json")
                scheme_payload["active_version_id"] = record.scheme_version.id
                if existing_scheme is None:
                    txn.create("schemes", record.scheme.id, scheme_payload)
                    existing_schemes[record.scheme.id] = scheme_payload
                else:
                    txn.update(
                        "schemes",
                        record.scheme.id,
                        {"active_version_id": record.scheme_version.id},
                    )

                txn.create(
                    "scheme_versions",
                    record.scheme_version.id,
                    record.scheme_version.model_dump(mode="json"),
                )

                for loc in record.localizations:
                    txn.set("scheme_localizations", loc.id, loc.model_dump(mode="json"))
                for qf in record.fields:
                    txn.set("fields", qf.id, qf.model_dump(mode="json"))
                for rule in record.eligibility_rules:
                    txn.set("eligibility_rules", rule.id, rule.model_dump(mode="json"))
                for dt in record.document_types:
                    txn.set("document_types", dt.id, dt.model_dump(mode="json"))
                for dg in record.document_groups:
                    txn.set("document_groups", dg.id, dg.model_dump(mode="json"))
                for member in record.document_group_members:
                    txn.set("document_group_members", member.id, member.model_dump(mode="json"))
                for ps in record.prerequisite_services:
                    txn.set("prerequisite_services", ps.id, ps.model_dump(mode="json"))
                for edge in record.dependency_edges:
                    txn.set("dependency_edges", edge.id, edge.model_dump(mode="json"))
                for step in record.application_steps:
                    txn.set("application_steps", step.id, step.model_dump(mode="json"))

                audit_id = f"audit_pub_{record.scheme_version.id}_{uuid4().hex[:8]}"
                audit = AuditEventDoc(
                    id=audit_id,
                    event_type="CATALOGUE_VERSION_PUBLISHED",
                    actor_role=context.actor_role,
                    actor_id=actor_id,
                    scheme_id=record.scheme.id,
                    scheme_version_id=record.scheme_version.id,
                    source_version_id=record.source_version.id,
                    from_status="DRAFT",
                    to_status=record.scheme_version.coverage_status,
                    content_hash=record.content_hash,
                    details=f"Published {record.scheme_version.id} (rev {record.scheme_version.revision}) by {record.reviewer_id}.",
                    recorded_at=now,
                )
                txn.create("audit", audit.id, audit.model_dump(mode="json"))
                audit_ids.append(audit.id)

            return ImportExecutionResult(
                records_processed=len(batch_records),
                published_count=len(to_publish),
                skipped_idempotent_count=skipped,
                audit_event_ids=audit_ids,
            )

        batch_res = repository.run_transaction(_txn_work, context)
        aggregate.records_processed += batch_res.records_processed
        aggregate.published_count += batch_res.published_count
        aggregate.skipped_idempotent_count += batch_res.skipped_idempotent_count
        aggregate.audit_event_ids.extend(batch_res.audit_event_ids)

    return aggregate


def import_reviewed_catalogue(
    data_root: Path,
    repository: DocumentRepository,
    context: AccessContext,
    *,
    domain_filter: DomainSlug | None = None,
    operator_id: str | None = None,
) -> ImportExecutionResult:
    """Load reviewed records under `data_root/reviewed/` and import atomically."""
    assert_publishing_authorized(context)
    manifest_path = data_root / "sources" / "manifest.json"
    manifest = load_manifest(manifest_path) if manifest_path.is_file() else None
    records = load_reviewed_records(data_root, manifest=manifest, domain_filter=domain_filter)
    return import_reviewed_records_transactional(
        records,
        repository,
        context,
        operator_id=operator_id,
    )


def transition_published_status(
    scheme_version_id: str,
    target_status: Literal["STALE", "ARCHIVED", "REVIEWED_DISCOVERY", "WORKFLOW_READY"],
    repository: DocumentRepository,
    context: AccessContext,
    *,
    reason: str,
    operator_id: str | None = None,
) -> SchemeVersionDoc:
    """Transition a published SchemeVersion status atomically with an audit event."""
    assert_publishing_authorized(context)
    validate_identifier(scheme_version_id, "scheme_version_id")
    actor_id = operator_id or context.owner_id or context.actor_role
    validate_identifier(actor_id, "actor_id")
    now = datetime.now(timezone.utc)

    def _txn(txn: TransactionSession) -> SchemeVersionDoc:
        raw_sv = txn.get("scheme_versions", scheme_version_id)
        if raw_sv is None:
            raise PublishingTransitionError(
                f"SchemeVersion '{scheme_version_id}' does not exist."
            )
        sv = SchemeVersionDoc.model_validate(raw_sv)
        assert_valid_coverage_transition(sv.coverage_status, target_status)

        txn.update(
            "scheme_versions",
            scheme_version_id,
            {"coverage_status": target_status},
        )
        updated = sv.model_copy(update={"coverage_status": target_status})
        audit_id = f"audit_status_{scheme_version_id}_{uuid4().hex[:8]}"
        event_type: Literal["CATALOGUE_FLAGGED_STALE", "CATALOGUE_STATUS_UPDATED"] = (
            "CATALOGUE_FLAGGED_STALE"
            if target_status == "STALE"
            else "CATALOGUE_STATUS_UPDATED"
        )
        audit = AuditEventDoc(
            id=audit_id,
            event_type=event_type,
            actor_role=context.actor_role,
            actor_id=actor_id,
            scheme_id=sv.scheme_id,
            scheme_version_id=sv.id,
            source_version_id=sv.source_version_ids[0] if sv.source_version_ids else None,
            from_status=sv.coverage_status,
            to_status=target_status,
            content_hash=hashlib.sha256(
                f"{sv.id}:{sv.coverage_status}->{target_status}".encode("utf-8")
            ).hexdigest(),
            details=reason[:1000],
            recorded_at=now,
        )
        txn.create("audit", audit.id, audit.model_dump(mode="json"))
        return updated

    return repository.run_transaction(_txn, context)


def detect_catalogue_anomalies(
    repository: DocumentRepository,
    context: AccessContext,
    *,
    manifest: SourceManifest | None = None,
    reviewed_records: list[ReviewedCatalogueRecord] | None = None,
    as_of: date | None = None,
) -> FreshnessAuditReport:
    """Detect checksum drift, expired sources, outdated rules, and version conflicts."""
    assert_publishing_authorized(context)
    check_date = as_of or datetime.now(timezone.utc).date()

    raw_versions = repository.query("scheme_versions", context, QueryOptions())
    raw_sources = repository.query("source_versions", context, QueryOptions())
    raw_rules = repository.query("eligibility_rules", context, QueryOptions())

    source_map = {
        item["id"]: SourceVersionDoc.model_validate(item) for item in raw_sources
    }
    manifest_by_source = (
        {entry.source_id: entry for entry in manifest.sources} if manifest else {}
    )
    reviewed_by_version = (
        {rec.scheme_version.id: rec for rec in reviewed_records} if reviewed_records else {}
    )

    rules_by_version: dict[str, list[EligibilityRuleDoc]] = {}
    for raw_rule in raw_rules:
        rule = EligibilityRuleDoc.model_validate(raw_rule)
        rules_by_version.setdefault(rule.scheme_version_id, []).append(rule)

    flags: list[ReviewFlag] = []
    for raw_sv in raw_versions:
        sv = SchemeVersionDoc.model_validate(raw_sv)
        if sv.coverage_status == "ARCHIVED":
            continue

        if sv.effective_to and sv.effective_to < check_date:
            flags.append(
                ReviewFlag(
                    scheme_id=sv.scheme_id,
                    scheme_version_id=sv.id,
                    source_version_id=sv.source_version_ids[0] if sv.source_version_ids else None,
                    reason="SOURCE_EXPIRED",
                    details=f"SchemeVersion effective_to ({sv.effective_to.isoformat()}) expired before {check_date.isoformat()}.",
                )
            )

        for sid in sv.source_version_ids:
            src = source_map.get(sid)
            if src is None:
                flags.append(
                    ReviewFlag(
                        scheme_id=sv.scheme_id,
                        scheme_version_id=sv.id,
                        source_version_id=sid,
                        reason="OUTDATED_RULE",
                        details=f"Referenced SourceVersion '{sid}' missing from Firestore.",
                    )
                )
                continue
            if src.effective_to and src.effective_to < check_date:
                flags.append(
                    ReviewFlag(
                        scheme_id=sv.scheme_id,
                        scheme_version_id=sv.id,
                        source_version_id=src.id,
                        reason="SOURCE_EXPIRED",
                        details=f"SourceVersion '{src.id}' expired on {src.effective_to.isoformat()}.",
                    )
                )
            if src.approval_state == "SUPERSEDED":
                flags.append(
                    ReviewFlag(
                        scheme_id=sv.scheme_id,
                        scheme_version_id=sv.id,
                        source_version_id=src.id,
                        reason="OUTDATED_RULE",
                        details=f"SourceVersion '{src.id}' is SUPERSEDED.",
                    )
                )
            manifest_entry = manifest_by_source.get(src.source_id)
            if (
                manifest_entry is not None
                and manifest_entry.content_checksum
                and manifest_entry.content_checksum != src.checksum
            ):
                flags.append(
                    ReviewFlag(
                        scheme_id=sv.scheme_id,
                        scheme_version_id=sv.id,
                        source_version_id=src.id,
                        reason="CHECKSUM_CHANGED",
                        details=(
                            f"Manifest checksum changed for source '{src.source_id}'; "
                            "editorial review required before replacing published data."
                        ),
                    )
                )

        for rule in rules_by_version.get(sv.id, []):
            if rule.source_version_id not in sv.source_version_ids:
                flags.append(
                    ReviewFlag(
                        scheme_id=sv.scheme_id,
                        scheme_version_id=sv.id,
                        source_version_id=rule.source_version_id,
                        reason="OUTDATED_RULE",
                        details=(
                            f"EligibilityRule '{rule.id}' cites '{rule.source_version_id}' "
                            "which is not in scheme_version.source_version_ids."
                        ),
                    )
                )

        reviewed_rec = reviewed_by_version.get(sv.id)
        if reviewed_rec is not None:
            if _comparable_sv_payload(raw_sv) != reviewed_rec.scheme_version.model_dump(mode="json"):
                flags.append(
                    ReviewFlag(
                        scheme_id=sv.scheme_id,
                        scheme_version_id=sv.id,
                        source_version_id=reviewed_rec.source_version.id,
                        reason="VERSION_CONFLICT",
                        details=(
                            f"Local reviewed file for '{sv.id}' differs from immutable Firestore record."
                        ),
                    )
                )

    return FreshnessAuditReport(
        checked_records=len(raw_versions),
        flagged_count=len(flags),
        flags=flags,
    )


def flag_anomalies_as_stale(
    report: FreshnessAuditReport,
    repository: DocumentRepository,
    context: AccessContext,
    *,
    operator_id: str | None = None,
) -> list[SchemeVersionDoc]:
    """Flag affected published versions as STALE for review without replacing content."""
    assert_publishing_authorized(context)
    transitioned: list[SchemeVersionDoc] = []
    seen_versions: set[str] = set()

    for flag in report.flags:
        if flag.scheme_version_id in seen_versions:
            continue
        seen_versions.add(flag.scheme_version_id)
        raw_sv = repository.get("scheme_versions", flag.scheme_version_id, context)
        if raw_sv is None:
            continue
        sv = SchemeVersionDoc.model_validate(raw_sv)
        if sv.coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
            updated = transition_published_status(
                sv.id,
                "STALE",
                repository,
                context,
                reason=f"{flag.reason}: {flag.details}",
                operator_id=operator_id,
            )
            transitioned.append(updated)

    return transitioned


def compute_catalogue_stats(
    repository: DocumentRepository,
    context: AccessContext,
    *,
    data_root: Path | None = None,
    freshness_report: FreshnessAuditReport | None = None,
) -> CatalogueStats:
    """Compute unique scheme counts per domain and coverage/stale breakdown."""
    raw_schemes = repository.query("schemes", context, QueryOptions())
    raw_versions = repository.query("scheme_versions", context, QueryOptions())

    domain_counts: dict[str, int] = {slug: 0 for slug in ALL_DOMAIN_SLUGS}
    unique_scheme_ids: set[str] = set()
    scheme_by_id: dict[str, SchemeDoc] = {}

    for raw_s in raw_schemes:
        scheme = SchemeDoc.model_validate(raw_s)
        if scheme.is_synthetic:
            continue
        if scheme.id not in unique_scheme_ids:
            unique_scheme_ids.add(scheme.id)
            scheme_by_id[scheme.id] = scheme
            domain_counts[scheme.primary_domain_id] = (
                domain_counts.get(scheme.primary_domain_id, 0) + 1
            )

    version_map = {
        item["id"]: SchemeVersionDoc.model_validate(item) for item in raw_versions
    }

    reviewed_discovery_count = 0
    workflow_ready_count = 0
    stale_count = 0
    archived_count = 0

    # Count active published version per unique scheme, or fallback to latest revision
    versions_by_scheme: dict[str, list[SchemeVersionDoc]] = {}
    for sv in version_map.values():
        if sv.is_synthetic:
            continue
        versions_by_scheme.setdefault(sv.scheme_id, []).append(sv)

    for scheme_id, scheme in scheme_by_id.items():
        active_sv = (
            version_map.get(scheme.active_version_id) if scheme.active_version_id else None
        )
        if active_sv is None and versions_by_scheme.get(scheme_id):
            active_sv = max(versions_by_scheme[scheme_id], key=lambda v: v.revision)
        if active_sv is None:
            continue
        if active_sv.coverage_status == "REVIEWED_DISCOVERY":
            reviewed_discovery_count += 1
        elif active_sv.coverage_status == "WORKFLOW_READY":
            workflow_ready_count += 1
        elif active_sv.coverage_status == "STALE":
            stale_count += 1
        elif active_sv.coverage_status == "ARCHIVED":
            archived_count += 1

    draft_count = 0
    if data_root is not None and (data_root / "drafts").exists():
        for json_file in (data_root / "drafts").rglob("*.json"):
            try:
                draft = DraftCatalogueRecord.model_validate_json(
                    json_file.read_text(encoding="utf-8")
                )
                if not draft.is_synthetic:
                    draft_count += 1
            except Exception:
                continue

    flagged_versions = (
        {f.scheme_version_id for f in freshness_report.flags} if freshness_report else set()
    )

    return CatalogueStats(
        unique_schemes_total=len(unique_scheme_ids),
        unique_schemes_by_domain=domain_counts,
        draft_count=draft_count,
        reviewed_discovery_count=reviewed_discovery_count,
        workflow_ready_count=workflow_ready_count,
        stale_count=stale_count,
        archived_count=archived_count,
        flagged_for_review_count=len(flagged_versions),
    )
