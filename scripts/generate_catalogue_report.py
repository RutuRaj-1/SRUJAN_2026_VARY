"""Generate consolidated JANSETU AI 5-domain catalogue report from validated local data."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.manifest import load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.publisher import ReviewedCatalogueRecord
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.enums import ALL_DOMAIN_SLUGS
from app.schemas.integrity import CatalogueBundle


def build_consolidated_catalogue_report(
    data_root: Path,
    *,
    as_of: date | None = None,
) -> dict[str, object]:
    """Compute exact domain counts, workflow coverage, review status, and pending source verification."""
    today = as_of or datetime.now(timezone.utc).date()
    validation = validate_catalogue_directory(data_root, include_dry_run_summary=True)
    manifest = load_manifest(data_root / "sources" / "manifest.json")

    probe_by_scheme: dict[str, dict[str, object]] = {}
    probe_path = data_root / "source_verification_report.json"
    if probe_path.exists():
        raw_probe = json.loads(probe_path.read_text(encoding="utf-8"))
        for rec in raw_probe.get("records", []):
            probe_by_scheme[rec["scheme_id"]] = rec

    pending_snapshot_count = 0
    public_http_count = 0
    unreviewed_manifest_count = 0
    manifest_by_domain = {slug: 0 for slug in ALL_DOMAIN_SLUGS}

    for src in manifest.sources:
        if src.domain in manifest_by_domain:
            manifest_by_domain[src.domain] += 1
        if src.reviewer_id is None:
            unreviewed_manifest_count += 1
        if src.acquisition_method == "public_http":
            public_http_count += 1
        else:
            pending_snapshot_count += 1

    drafts_pending_live_snapshot = 0
    audit_classification: Counter[str] = Counter()
    domain_status_matrix: dict[str, dict[str, int]] = {
        slug: {
            "draft": 0,
            "reviewed_discovery": 0,
            "workflow_ready": 0,
        }
        for slug in ALL_DOMAIN_SLUGS
    }

    for draft_path in sorted((data_root / "drafts").glob("*/*.json")):
        draft = DraftCatalogueRecord.model_validate_json(draft_path.read_text(encoding="utf-8"))
        domain = draft.scheme.primary_domain_id
        if domain in domain_status_matrix:
            domain_status_matrix[domain]["draft"] += 1
        if "live_http_snapshot_pending" in draft.source_version.evidence_locator:
            drafts_pending_live_snapshot += 1

        probe = probe_by_scheme.get(draft.scheme.id)
        probe_status = probe["status"] if probe else None
        is_outdated = (
            (draft.scheme_version.application_deadline is not None and draft.scheme_version.application_deadline < today)
            or (draft.scheme_version.effective_to is not None and draft.scheme_version.effective_to < today)
            or (draft.source_version.effective_to is not None and draft.source_version.effective_to < today)
        )
        if is_outdated:
            audit_classification["outdated_draft"] += 1
        elif probe_status in ("BLOCKED_POLICY_OR_ACCESS", "INACCESSIBLE_OR_NETWORK_ERROR"):
            audit_classification["inaccessible_draft"] += 1
        elif "live_http_snapshot_pending" in draft.source_version.evidence_locator:
            audit_classification["incomplete_snapshot_pending_draft"] += 1
        else:
            audit_classification["verified_source_captured_draft"] += 1

    reviewed_by_scheme: dict[str, ReviewedCatalogueRecord] = {}
    reviewed_dir = data_root / "reviewed"
    if reviewed_dir.exists():
        for rev_path in sorted(reviewed_dir.rglob("*.json")):
            reviewed = ReviewedCatalogueRecord.model_validate_json(rev_path.read_text(encoding="utf-8"))
            reviewed_by_scheme[reviewed.scheme.id] = reviewed
            if "live_http_snapshot_pending" in reviewed.source_version.evidence_locator:
                drafts_pending_live_snapshot += 1
            domain = reviewed.scheme.primary_domain_id
            if domain in domain_status_matrix:
                if reviewed.scheme_version.coverage_status == "REVIEWED_DISCOVERY":
                    domain_status_matrix[domain]["reviewed_discovery"] += 1
                elif reviewed.scheme_version.coverage_status == "WORKFLOW_READY":
                    domain_status_matrix[domain]["workflow_ready"] += 1
            audit_classification[f"approved_{reviewed.scheme_version.coverage_status.lower()}"] += 1

    workflows_by_domain = {slug: [] for slug in ALL_DOMAIN_SLUGS}
    reviewed_workflows_by_domain = {slug: 0 for slug in ALL_DOMAIN_SLUGS}
    workflow_details: list[dict[str, object]] = []
    for wf_path in sorted((data_root / "workflows").glob("*.json")):
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)
        scheme_id = bundle.schemes[0].id
        domain = bundle.schemes[0].primary_domain_id
        reviewed_match = reviewed_by_scheme.get(scheme_id)
        effective_state = (
            reviewed_match.scheme_version.coverage_status
            if reviewed_match is not None
            else raw["record_state"]
        )
        if domain in workflows_by_domain:
            workflows_by_domain[domain].append(wf_path.name)
            if reviewed_match is not None:
                reviewed_workflows_by_domain[domain] += 1
        workflow_details.append(
            {
                "file": wf_path.name,
                "domain": domain,
                "scheme_id": scheme_id,
                "official_name": bundle.scheme_versions[0].official_name,
                "record_state": effective_state,
                "reviewer_id": reviewed_match.reviewer_id if reviewed_match else None,
                "rules_count": len(bundle.eligibility_rules),
                "fields_count": len(bundle.fields),
                "document_groups_count": len(bundle.document_groups),
                "conditional_groups_count": sum(
                    1 for g in bundle.document_groups if g.condition_expression is not None
                ),
                "prerequisite_services_count": len(bundle.prerequisite_services),
                "dependency_edges_count": len(bundle.dependency_edges),
                "application_steps_count": len(bundle.application_steps),
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "audit_reference_date": today.isoformat(),
        "validation_passed": validation.passed,
        "manifest_valid": validation.manifest_valid,
        "total_manifest_sources": len(manifest.sources),
        "total_draft_schemes": validation.draft_count,
        "total_reviewed_discovery": validation.reviewed_discovery_count,
        "total_workflow_ready_published": validation.workflow_ready_count,
        "duplicate_count": validation.duplicate_count,
        "error_count": validation.error_count,
        "synthetic_violation_count": validation.synthetic_violation_count,
        "domain_counts": validation.domain_counts,
        "domain_status_matrix": domain_status_matrix,
        "manifest_domain_counts": manifest_by_domain,
        "audit_classification": dict(sorted(audit_classification.items())),
        "workflow_coverage": {
            "total_detailed_workflows": len(workflow_details),
            "published_workflows": sum(reviewed_workflows_by_domain.values()),
            "by_domain": {k: len(v) for k, v in workflows_by_domain.items()},
            "published_by_domain": reviewed_workflows_by_domain,
            "workflows": workflow_details,
        },
        "review_status": {
            "draft_local": validation.draft_count,
            "reviewed_discovery": validation.reviewed_discovery_count,
            "workflow_ready": validation.workflow_ready_count,
            "manifest_sources_awaiting_reviewer": unreviewed_manifest_count,
            "dry_run_planned_firestore_writes": (
                validation.dry_run_import.total_planned_writes if validation.dry_run_import else 0
            ),
        },
        "pending_source_verification": {
            "public_http_manifest_entries": public_http_count,
            "manual_capture_manifest_entries": pending_snapshot_count,
            "drafts_pending_live_http_snapshot": drafts_pending_live_snapshot,
        },
    }


def write_consolidated_report(data_root: Path) -> dict[str, object]:
    report = build_consolidated_catalogue_report(data_root)
    (data_root / "catalogue_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    matrix = report["domain_status_matrix"]
    domain_rows = "\n".join(
        f"| `{domain}` | {matrix[domain]['draft']} | {report['workflow_coverage']['by_domain'][domain]} ({report['workflow_coverage']['published_by_domain'][domain]} published) | {matrix[domain]['reviewed_discovery']} | {matrix[domain]['workflow_ready']} |"
        for domain in ALL_DOMAIN_SLUGS
    )
    wf_rows = "\n".join(
        f"| `{w['domain']}` | {w['official_name']} | `{w['record_state']}` | {w['rules_count']} | {w['document_groups_count']} ({w['conditional_groups_count']} conditional) | {w['prerequisite_services_count']} | {w['application_steps_count']} |"
        for w in report["workflow_coverage"]["workflows"]
    )
    published_total = report["total_reviewed_discovery"] + report["total_workflow_ready_published"]
    audit_cls = report["audit_classification"]
    cls_lines = "\n".join(f"- `{k}`: **{v}**" for k, v in audit_cls.items())
    md = f"""# JANSETU AI — Consolidated Catalogue Report

- **Generated At (UTC):** {report['generated_at']}
- **Audit Reference Date:** `{report['audit_reference_date']}`
- **Catalogue Validation:** {'PASSED' if report['validation_passed'] else 'FAILED'} (`errors={report['error_count']}`, `duplicates={report['duplicate_count']}`, `synthetic_violations={report['synthetic_violation_count']}`)
- **Total Unique Curated Schemes (`DRAFT`):** {report['total_draft_schemes']}
- **Published / Reviewed (`REVIEWED_DISCOVERY` + `WORKFLOW_READY`):** {report['total_reviewed_discovery']} + {report['total_workflow_ready_published']} = **{published_total}**
- **Detailed Workflow Bundles:** {report['workflow_coverage']['total_detailed_workflows']} total (`{report['workflow_coverage']['published_workflows']}` promoted/reviewed)

## Domain Breakdown

| Domain | `DRAFT` Schemes | Detailed Workflows (Published) | `REVIEWED_DISCOVERY` | `WORKFLOW_READY` |
|---|---|---|---|---|
{domain_rows}

## Audit Classification Breakdown

{cls_lines}

## Workflow Coverage

| Domain | Official Scheme Name | State | Rules | Document Groups | Prerequisite Services | Steps |
|---|---|---|---|---|---|---|
{wf_rows}

## Pending Source & Reviewer Verification

- **Manifest sources awaiting human reviewer (`reviewer_id == null`):** {report['review_status']['manifest_sources_awaiting_reviewer']} / {report['total_manifest_sources']}
- **Acquisition methods:** `{report['pending_source_verification']['public_http_manifest_entries']}` `public_http` + `{report['pending_source_verification']['manual_capture_manifest_entries']}` `manual_capture`
- **Drafts marked `live_http_snapshot_pending`:** {report['pending_source_verification']['drafts_pending_live_http_snapshot']} / {report['total_draft_schemes']}
- **Dry-run planned Firestore writes:** {report['review_status']['dry_run_planned_firestore_writes']}
"""
    (data_root / "CATALOGUE_REPORT.md").write_text(md, encoding="utf-8")
    return report


def main() -> int:
    data_root = REPO_ROOT / "data"
    report = write_consolidated_report(data_root)
    print(
        f"Consolidated Catalogue Report: passed={report['validation_passed']} "
        f"drafts={report['total_draft_schemes']} "
        f"reviewed={report['total_reviewed_discovery'] + report['total_workflow_ready_published']} "
        f"workflows={report['workflow_coverage']['total_detailed_workflows']} "
        f"pending_live_snapshots={report['pending_source_verification']['drafts_pending_live_http_snapshot']}"
    )
    return 0 if report["validation_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
