"""CLI tool for dry-run validation and transactional Firestore catalogue import."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.ingestion.manifest import load_manifest
from app.ingestion.publisher import (
    CatalogueStats,
    ImportExecutionResult,
    compute_catalogue_stats,
    detect_catalogue_anomalies,
    import_reviewed_catalogue,
    load_reviewed_records,
)
from app.ingestion.validator import CatalogueValidationReport, validate_catalogue_directory
from app.repositories.errors import FirestoreError, RepositoryAccessError
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.enums import ALL_DOMAIN_SLUGS, DomainSlug
from app.security.boundary import AccessContext, ActorRole


def format_dry_run_text(report: CatalogueValidationReport) -> str:
    """Render a human-readable dry-run import summary."""
    summary = report.dry_run_import
    lines = [
        f"Catalogue Import Dry-Run ({report.data_root})",
        f"- Validation passed: {report.passed}",
        f"- Files scanned: {report.files_scanned}",
        f"- Duplicate count: {report.duplicate_count}",
        f"- Error count: {report.error_count}",
    ]
    if summary is not None:
        lines.extend(
            [
                f"- Eligible reviewed records: {summary.eligible_reviewed_records}",
                f"- Excluded DRAFT records (never auto-published): {summary.excluded_draft_records}",
                f"- Planned total Firestore writes (dry-run only): {summary.total_planned_writes}",
                f"- Planned collection writes: {json.dumps(summary.planned_collections)}",
            ]
        )
    if report.errors:
        lines.append("Errors:")
        for err in report.errors:
            lines.append(f"  [{err.category}] {err.file_path}: {err.message}")
    if report.duplicates:
        lines.append("Duplicates:")
        for dup in report.duplicates:
            lines.append(f"  [DUP] {dup.file_path}: {dup.message}")
    return "\n".join(lines)


def format_stats_text(stats: CatalogueStats) -> str:
    """Render human-readable catalogue coverage statistics."""
    return "\n".join(
        [
            "Catalogue Statistics (Firestore)",
            f"- Unique schemes total: {stats.unique_schemes_total}",
            f"- Unique schemes by domain: {json.dumps(stats.unique_schemes_by_domain)}",
            f"- DRAFT (local): {stats.draft_count}",
            f"- REVIEWED_DISCOVERY: {stats.reviewed_discovery_count}",
            f"- WORKFLOW_READY: {stats.workflow_ready_count}",
            f"- STALE: {stats.stale_count}",
            f"- ARCHIVED: {stats.archived_count}",
            f"- Flagged for review: {stats.flagged_for_review_count}",
        ]
    )


def execute_import_workflow(
    *,
    data_dir: Path,
    role: ActorRole,
    operator_id: str,
    domain: DomainSlug | None = None,
    repository: FirestoreRepository | None = None,
) -> tuple[ImportExecutionResult, CatalogueStats]:
    """Run validated transactional import and return result plus updated stats."""
    context = AccessContext(actor_role=role, owner_id=operator_id)
    owns_manager = repository is None
    manager: FirestoreClientManager | None = None

    if repository is None:
        settings = get_settings()
        manager = FirestoreClientManager(settings)
        repository = FirestoreRepository(manager)

    try:
        result = import_reviewed_catalogue(
            data_dir,
            repository,
            context,
            domain_filter=domain,
            operator_id=operator_id,
        )
        stats = compute_catalogue_stats(repository, context, data_root=data_dir)
        return result, stats
    finally:
        if owns_manager and manager is not None:
            manager.reset()


def main(argv: list[str] | None = None) -> int:
    """Run dry-run validation or transactional Firestore import for reviewed schemes."""
    parser = argparse.ArgumentParser(
        description="Validate or transactionally import reviewed JANSETU AI schemes into Firestore."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=REPO_ROOT / "data",
        help="Path to the data directory (defaults to repo ./data).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and compute planned Firestore writes without writing (default if --execute omitted).",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Import validated data/reviewed/ records transactionally into Firestore.",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print Firestore catalogue coverage statistics.",
    )
    parser.add_argument(
        "--check-freshness",
        action="store_true",
        help="Inspect published Firestore records for checksum drift, expiry, or conflicts.",
    )
    parser.add_argument(
        "--role",
        default="reviewer",
        choices=["citizen", "editor", "reviewer", "admin", "system"],
        help="Operator role for server-side authorization boundary (default: reviewer).",
    )
    parser.add_argument(
        "--operator-id",
        default="cli_reviewer",
        help="Operator identifier recorded on audit trail.",
    )
    parser.add_argument(
        "--domain",
        default=None,
        choices=list(ALL_DOMAIN_SLUGS),
        help="Optional domain filter for --execute.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit output as JSON.",
    )
    args = parser.parse_args(argv)

    if not args.execute and not args.stats and not args.check_freshness:
        report = validate_catalogue_directory(args.data_dir, include_dry_run_summary=True)
        if args.json:
            print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
        else:
            print(format_dry_run_text(report))
        return 0 if report.passed else 1

    report = validate_catalogue_directory(args.data_dir, include_dry_run_summary=True)
    if args.execute and not report.passed:
        if args.json:
            print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
        else:
            print(format_dry_run_text(report))
        return 1

    settings = get_settings()
    manager = FirestoreClientManager(settings)
    repo = FirestoreRepository(manager)
    context = AccessContext(actor_role=args.role, owner_id=args.operator_id)

    try:
        output_payload: dict[str, object] = {}
        if args.execute:
            exec_res, stats = execute_import_workflow(
                data_dir=args.data_dir,
                role=args.role,
                operator_id=args.operator_id,
                domain=args.domain,
                repository=repo,
            )
            output_payload["import"] = exec_res.model_dump(mode="json")
            output_payload["stats"] = stats.model_dump(mode="json")
            if not args.json:
                print(
                    f"Import Complete: processed={exec_res.records_processed}, "
                    f"published={exec_res.published_count}, "
                    f"skipped_idempotent={exec_res.skipped_idempotent_count}, "
                    f"audit_events={len(exec_res.audit_event_ids)}"
                )
                print(format_stats_text(stats))

        if args.check_freshness:
            manifest_path = args.data_dir / "sources" / "manifest.json"
            manifest = load_manifest(manifest_path) if manifest_path.is_file() else None
            reviewed = load_reviewed_records(args.data_dir, manifest=manifest)
            freshness = detect_catalogue_anomalies(
                repo, context, manifest=manifest, reviewed_records=reviewed
            )
            output_payload["freshness"] = freshness.model_dump(mode="json")
            if not args.json:
                print(
                    f"Freshness Audit: checked={freshness.checked_records}, "
                    f"flagged={freshness.flagged_count}"
                )

        if args.stats and not args.execute:
            stats = compute_catalogue_stats(repo, context, data_root=args.data_dir)
            output_payload["stats"] = stats.model_dump(mode="json")
            if not args.json:
                print(format_stats_text(stats))

        if args.json:
            print(json.dumps(output_payload, indent=2, ensure_ascii=False))
        return 0
    except (RepositoryAccessError, FirestoreError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        manager.reset()


if __name__ == "__main__":
    sys.exit(main())
