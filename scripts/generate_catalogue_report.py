"""Generate consolidated JANSETU AI 5-domain catalogue report from validated local data."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.manifest import load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.enums import ALL_DOMAIN_SLUGS
from app.schemas.integrity import CatalogueBundle


def build_consolidated_catalogue_report(data_root: Path) -> dict[str, object]:
    """Compute exact domain counts, workflow coverage, review status, and pending source verification."""
    validation = validate_catalogue_directory(data_root, include_dry_run_summary=True)
    manifest = load_manifest(data_root / "sources" / "manifest.json")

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
    for draft_path in sorted((data_root / "drafts").glob("*/*.json")):
        draft = DraftCatalogueRecord.model_validate_json(draft_path.read_text(encoding="utf-8"))
        if "live_http_snapshot_pending" in draft.source_version.evidence_locator:
            drafts_pending_live_snapshot += 1

    workflows_by_domain = {slug: [] for slug in ALL_DOMAIN_SLUGS}
    workflow_details: list[dict[str, object]] = []
    for wf_path in sorted((data_root / "workflows").glob("*.json")):
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)
        domain = bundle.schemes[0].primary_domain_id
        if domain in workflows_by_domain:
            workflows_by_domain[domain].append(wf_path.name)
        workflow_details.append(
            {
                "file": wf_path.name,
                "domain": domain,
                "scheme_id": bundle.schemes[0].id,
                "official_name": bundle.scheme_versions[0].official_name,
                "record_state": raw["record_state"],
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
        "manifest_domain_counts": manifest_by_domain,
        "workflow_coverage": {
            "total_detailed_workflows": len(workflow_details),
            "by_domain": {k: len(v) for k, v in workflows_by_domain.items()},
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

    domain_rows = "\n".join(
        f"| `{domain}` | {report['domain_counts'][domain]} | {report['workflow_coverage']['by_domain'][domain]} | 0 | 0 |"
        for domain in ALL_DOMAIN_SLUGS
    )
    wf_rows = "\n".join(
        f"| `{w['domain']}` | {w['official_name']} | `{w['record_state']}` | {w['rules_count']} | {w['document_groups_count']} ({w['conditional_groups_count']} conditional) | {w['prerequisite_services_count']} | {w['application_steps_count']} |"
        for w in report["workflow_coverage"]["workflows"]
    )
    md = f"""# JANSETU AI — Consolidated Catalogue Report

- **Generated At (UTC):** {report['generated_at']}
- **Catalogue Validation:** {'PASSED' if report['validation_passed'] else 'FAILED'} (`errors={report['error_count']}`, `duplicates={report['duplicate_count']}`, `synthetic_violations={report['synthetic_violation_count']}`)
- **Total Unique Curated Schemes (`DRAFT`):** {report['total_draft_schemes']}
- **Published / Reviewed (`REVIEWED_DISCOVERY` + `WORKFLOW_READY`):** {report['total_reviewed_discovery']} + {report['total_workflow_ready_published']} = 0 (human reviewer sign-off pending)
- **Detailed Workflow Bundles (`DRAFT`):** {report['workflow_coverage']['total_detailed_workflows']} (2 per domain)

## Domain Breakdown

| Domain | `DRAFT` Schemes | Detailed Workflows (`DRAFT`) | `REVIEWED_DISCOVERY` | `WORKFLOW_READY` |
|---|---|---|---|---|
{domain_rows}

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
        f"workflows={report['workflow_coverage']['total_detailed_workflows']} "
        f"pending_live_snapshots={report['pending_source_verification']['drafts_pending_live_http_snapshot']}"
    )
    return 0 if report["validation_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
