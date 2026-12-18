"""Catalogue validation and dry-run import report generator."""

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.ingestion.errors import SourcePolicyError
from app.ingestion.manifest import SourceManifest, load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.publisher import ReviewedCatalogueRecord
from app.schemas.enums import ALL_DOMAIN_SLUGS
from app.schemas.integrity import CatalogueIntegrityError


class ValidationIssue(BaseModel):
    """Single validation error, duplicate, or warning entry."""

    model_config = ConfigDict(extra="forbid")

    file_path: str
    category: str
    message: str


class DryRunImportSummary(BaseModel):
    """Summary of Firestore writes that would execute during an import."""

    model_config = ConfigDict(extra="forbid")

    dry_run: bool = True
    eligible_reviewed_records: int = 0
    excluded_draft_records: int = 0
    planned_collections: dict[str, int] = Field(default_factory=dict)
    total_planned_writes: int = 0


class CatalogueValidationReport(BaseModel):
    """Structured report emitted by validate_catalogue and import_catalogue --dry-run."""

    model_config = ConfigDict(extra="forbid")

    data_root: str
    manifest_valid: bool = True
    manifest_sources_count: int = 0
    files_scanned: int = 0
    valid_records: int = 0
    draft_count: int = 0
    reviewed_discovery_count: int = 0
    workflow_ready_count: int = 0
    duplicate_count: int = 0
    error_count: int = 0
    synthetic_violation_count: int = 0
    domain_counts: dict[str, int] = Field(default_factory=dict)
    errors: list[ValidationIssue] = Field(default_factory=list)
    duplicates: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)
    dry_run_import: DryRunImportSummary | None = None

    @property
    def passed(self) -> bool:
        """Return True when zero errors, zero duplicates, and zero synthetic leaks exist."""
        return (
            self.manifest_valid
            and self.error_count == 0
            and self.duplicate_count == 0
            and self.synthetic_violation_count == 0
        )


def _contains_synthetic_markers(raw: dict[str, Any]) -> bool:
    if raw.get("is_synthetic") is True:
        return True
    for key in ("scheme", "scheme_version", "source_version"):
        nested = raw.get(key)
        if isinstance(nested, dict) and nested.get("is_synthetic") is True:
            return True
    raw_text = json.dumps(raw, ensure_ascii=False).lower()
    if "example.invalid" in raw_text:
        return True
    return False


def _validate_url_against_manifest(url: str | None, manifest: SourceManifest | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return f"Invalid official URL '{url}'."
    if manifest is not None:
        try:
            manifest.assert_url_allowed(url)
        except SourcePolicyError as exc:
            return str(exc)
    return None


def validate_catalogue_directory(
    data_root: Path,
    *,
    include_dry_run_summary: bool = False,
) -> CatalogueValidationReport:
    """Validate manifest and all JSON records in `drafts/` and `reviewed/` without DB writes."""
    report = CatalogueValidationReport(
        data_root=str(data_root),
        domain_counts={slug: 0 for slug in ALL_DOMAIN_SLUGS},
    )

    manifest_path = data_root / "sources" / "manifest.json"
    manifest: SourceManifest | None = None
    if not manifest_path.is_file():
        report.manifest_valid = False
        report.errors.append(
            ValidationIssue(
                file_path=str(manifest_path),
                category="manifest_missing",
                message="Source manifest file does not exist.",
            )
        )
    else:
        try:
            manifest = load_manifest(manifest_path)
            report.manifest_sources_count = len(manifest.sources)
            for entry in manifest.sources:
                manifest.assert_url_allowed(entry.canonical_url)
        except (ValidationError, SourcePolicyError, json.JSONDecodeError, ValueError) as exc:
            report.manifest_valid = False
            report.errors.append(
                ValidationIssue(
                    file_path=str(manifest_path),
                    category="manifest_invalid",
                    message=str(exc),
                )
            )

    seen_ids: dict[str, str] = {}
    seen_slugs: dict[str, str] = {}
    seen_names: dict[str, str] = {}
    seen_hashes: dict[str, str] = {}

    reviewed_counts = {
        "schemes": 0,
        "scheme_versions": 0,
        "source_versions": 0,
        "scheme_localizations": 0,
        "fields": 0,
        "eligibility_rules": 0,
        "document_types": 0,
        "document_groups": 0,
        "document_group_members": 0,
        "prerequisite_services": 0,
        "dependency_edges": 0,
        "application_steps": 0,
        "audit": 0,
    }

    for folder_name in ("drafts", "reviewed"):
        folder = data_root / folder_name
        if not folder.exists():
            continue

        for json_file in sorted(folder.rglob("*.json")):
            report.files_scanned += 1
            rel_path = str(json_file)
            try:
                raw = json.loads(json_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                report.errors.append(
                    ValidationIssue(
                        file_path=rel_path,
                        category="json_decode_error",
                        message=f"Invalid JSON: {exc}",
                    )
                )
                continue

            if not isinstance(raw, dict):
                report.errors.append(
                    ValidationIssue(
                        file_path=rel_path,
                        category="schema_error",
                        message="Catalogue record JSON root must be an object.",
                    )
                )
                continue

            if _contains_synthetic_markers(raw):
                report.synthetic_violation_count += 1
                report.errors.append(
                    ValidationIssue(
                        file_path=rel_path,
                        category="synthetic_isolation_violation",
                        message="Synthetic fixture data is forbidden in drafts/ or reviewed/.",
                    )
                )
                continue

            if folder_name == "drafts":
                try:
                    record = DraftCatalogueRecord.model_validate(raw)
                except ValidationError as exc:
                    report.errors.append(
                        ValidationIssue(
                            file_path=rel_path,
                            category="schema_validation_error",
                            message=str(exc),
                        )
                    )
                    continue

                scheme = record.scheme
                sv = record.scheme_version
                src = record.source_version
                locs = record.localizations
                content_hash = record.content_hash
                reviewed_record: ReviewedCatalogueRecord | None = None
            else:
                try:
                    reviewed_record = ReviewedCatalogueRecord.model_validate(raw)
                except (ValidationError, CatalogueIntegrityError, ValueError, TypeError) as exc:
                    report.errors.append(
                        ValidationIssue(
                            file_path=rel_path,
                            category="schema_validation_error",
                            message=str(exc),
                        )
                    )
                    continue

                scheme = reviewed_record.scheme
                sv = reviewed_record.scheme_version
                src = reviewed_record.source_version
                locs = reviewed_record.localizations
                content_hash = reviewed_record.content_hash

            url_err = _validate_url_against_manifest(sv.official_url, manifest)
            if url_err:
                report.errors.append(
                    ValidationIssue(
                        file_path=rel_path,
                        category="source_url_error",
                        message=url_err,
                    )
                )
                continue

            # Check directory matches declared primary_domain_id
            expected_parent = scheme.primary_domain_id
            if json_file.parent.name != expected_parent:
                report.warnings.append(
                    ValidationIssue(
                        file_path=rel_path,
                        category="domain_directory_mismatch",
                        message=f"File is in '{json_file.parent.name}' but primary_domain_id is '{expected_parent}'.",
                    )
                )

            # Duplicate checks across canonical ID, slug, official name + domain, and content hash
            duplicate_found = False
            for label, key, registry in (
                ("canonical scheme ID", scheme.id, seen_ids),
                ("canonical slug", scheme.canonical_slug, seen_slugs),
                (
                    "normalized official_name",
                    f"{scheme.primary_domain_id}:{sv.official_name.strip().lower()}",
                    seen_names,
                ),
            ):
                if key in registry:
                    duplicate_found = True
                    report.duplicates.append(
                        ValidationIssue(
                            file_path=rel_path,
                            category="duplicate_record",
                            message=f"Duplicate {label} '{key}' (already seen in {registry[key]}).",
                        )
                    )
                else:
                    registry[key] = rel_path

            if content_hash:
                if content_hash in seen_hashes:
                    duplicate_found = True
                    report.duplicates.append(
                        ValidationIssue(
                            file_path=rel_path,
                            category="duplicate_content",
                            message=f"Duplicate content_hash '{content_hash}' (already seen in {seen_hashes[content_hash]}).",
                        )
                    )
                else:
                    seen_hashes[content_hash] = rel_path

            if duplicate_found:
                continue

            report.valid_records += 1
            report.domain_counts[scheme.primary_domain_id] = (
                report.domain_counts.get(scheme.primary_domain_id, 0) + 1
            )
            if sv.coverage_status == "DRAFT":
                report.draft_count += 1
            elif sv.coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
                if sv.coverage_status == "REVIEWED_DISCOVERY":
                    report.reviewed_discovery_count += 1
                else:
                    report.workflow_ready_count += 1
                reviewed_counts["schemes"] += 1
                reviewed_counts["scheme_versions"] += 1
                reviewed_counts["source_versions"] += 1 + (
                    len(reviewed_record.extra_source_versions)
                    if reviewed_record is not None
                    else 0
                )
                reviewed_counts["scheme_localizations"] += len(locs)
                reviewed_counts["audit"] += 1
                if reviewed_record is not None:
                    reviewed_counts["fields"] += len(reviewed_record.fields)
                    reviewed_counts["eligibility_rules"] += len(reviewed_record.eligibility_rules)
                    reviewed_counts["document_types"] += len(reviewed_record.document_types)
                    reviewed_counts["document_groups"] += len(reviewed_record.document_groups)
                    reviewed_counts["document_group_members"] += len(
                        reviewed_record.document_group_members
                    )
                    reviewed_counts["prerequisite_services"] += len(
                        reviewed_record.prerequisite_services
                    )
                    reviewed_counts["dependency_edges"] += len(reviewed_record.dependency_edges)
                    reviewed_counts["application_steps"] += len(reviewed_record.application_steps)

    report.duplicate_count = len(report.duplicates)
    report.error_count = len(report.errors)

    if include_dry_run_summary:
        eligible = report.reviewed_discovery_count + report.workflow_ready_count
        total_writes = sum(reviewed_counts.values())
        report.dry_run_import = DryRunImportSummary(
            dry_run=True,
            eligible_reviewed_records=eligible,
            excluded_draft_records=report.draft_count,
            planned_collections=reviewed_counts,
            total_planned_writes=total_writes,
        )

    return report
