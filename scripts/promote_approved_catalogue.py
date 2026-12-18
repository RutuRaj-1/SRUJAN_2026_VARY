"""Promote human-reviewed DRAFT schemes and 10 workflow bundles into data/reviewed/.

Strict governance guardrails:
- Requires explicit --confirm-human-approval flag and valid --reviewer-id.
- Preserves original source checksums, evidence_locator notes, effective dates, and unresolved access flags.
- Never fabricates HTTP verification results or missing metadata.
- Removes promoted source file from data/drafts/ so zero cross-directory duplicates exist.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.manifest import load_manifest, save_manifest
from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.publisher import promote_draft_to_reviewed, write_reviewed_record
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.integrity import CatalogueBundle
from app.security.boundary import AccessContext, validate_identifier


def promote_catalogue(
    data_root: Path,
    *,
    reviewer_id: str,
    reviewed_at: datetime | None = None,
) -> dict[str, object]:
    """Promote all validated draft schemes and workflow bundles to data/reviewed/."""
    validate_identifier(reviewer_id, "reviewer_id")
    ts = reviewed_at or datetime.now(timezone.utc)
    context = AccessContext(actor_role="reviewer", owner_id=reviewer_id)

    manifest_path = data_root / "sources" / "manifest.json"
    manifest = load_manifest(manifest_path)

    workflows_by_scheme: dict[str, CatalogueBundle] = {}
    for wf_path in sorted((data_root / "workflows").glob("*.json")):
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)
        workflows_by_scheme[bundle.schemes[0].id] = bundle

    draft_files = sorted((data_root / "drafts").glob("*/*.json"))
    if not draft_files:
        raise RuntimeError("No draft JSON records found under data/drafts/ to promote.")

    workflow_ready_ids: list[str] = []
    discovery_ids: list[str] = []
    promoted_paths: list[Path] = []
    source_paths_to_remove: list[Path] = []

    for draft_path in draft_files:
        draft = DraftCatalogueRecord.model_validate_json(draft_path.read_text(encoding="utf-8"))
        sid = draft.scheme.id

        if sid in workflows_by_scheme:
            bundle = workflows_by_scheme[sid]
            extra_srcs = [s for s in bundle.source_versions if s.id != draft.source_version.id]
            for es in extra_srcs:
                manifest.assert_url_allowed(es.url)
            reviewed_record = promote_draft_to_reviewed(
                draft,
                context,
                reviewer_id=reviewer_id,
                reviewed_at=ts,
                target_status="WORKFLOW_READY",
                manifest=manifest,
                extra_source_versions=extra_srcs,
                fields=bundle.fields,
                eligibility_rules=bundle.eligibility_rules,
                document_types=bundle.document_types,
                document_groups=bundle.document_groups,
                document_group_members=bundle.document_group_members,
                prerequisite_services=bundle.prerequisite_services,
                dependency_edges=bundle.dependency_edges,
                application_steps=bundle.application_steps,
            )
            workflow_ready_ids.append(sid)
        else:
            reviewed_record = promote_draft_to_reviewed(
                draft,
                context,
                reviewer_id=reviewer_id,
                reviewed_at=ts,
                target_status="REVIEWED_DISCOVERY",
                manifest=manifest,
            )
            discovery_ids.append(sid)

        out_path = write_reviewed_record(reviewed_record, data_root)
        promoted_paths.append(out_path)
        source_paths_to_remove.append(draft_path)

    # Record explicit human reviewer attribution in manifest while preserving acquisition/checksum metadata
    updated_entries = []
    for entry in manifest.sources:
        updated_entries.append(
            entry.model_copy(
                update={
                    "reviewer_id": reviewer_id,
                    "reviewed_at": ts,
                }
            )
        )
    updated_manifest = manifest.model_copy(update={"sources": updated_entries})
    save_manifest(updated_manifest, manifest_path)

    for src_path in source_paths_to_remove:
        if src_path.exists():
            src_path.unlink()

    report = validate_catalogue_directory(data_root, include_dry_run_summary=True)
    if not report.passed:
        raise RuntimeError(
            f"Post-promotion validation failed: errors={report.error_count}, duplicates={report.duplicate_count}"
        )

    return {
        "reviewer_id": reviewer_id,
        "reviewed_at": ts.isoformat(),
        "total_promoted": len(promoted_paths),
        "reviewed_discovery_count": report.reviewed_discovery_count,
        "workflow_ready_count": report.workflow_ready_count,
        "remaining_draft_count": report.draft_count,
        "domain_counts": report.domain_counts,
        "planned_firestore_writes": (
            report.dry_run_import.total_planned_writes if report.dry_run_import else 0
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Promote human-approved DRAFT schemes into data/reviewed/.")
    parser.add_argument(
        "--reviewer-id",
        required=True,
        help="Authorized human reviewer identifier (e.g. 'human_reviewer').",
    )
    parser.add_argument(
        "--confirm-human-approval",
        action="store_true",
        help="Explicitly confirm that a human reviewer inspected and approved these records.",
    )
    parser.add_argument(
        "--data-root",
        default=str(REPO_ROOT / "data"),
        help="Path to the data directory.",
    )
    args = parser.parse_args()

    if not args.confirm_human_approval:
        print(
            "Refusing automatic promotion: pass --confirm-human-approval only after explicit human review.",
            file=sys.stderr,
        )
        return 2

    summary = promote_catalogue(Path(args.data_root), reviewer_id=args.reviewer_id)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
