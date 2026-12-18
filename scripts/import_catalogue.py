"""CLI tool for dry-run validation and planned Firestore import reporting."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.validator import CatalogueValidationReport, validate_catalogue_directory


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


def main(argv: list[str] | None = None) -> int:
    """Run dry-run catalogue import checks without modifying Firestore."""
    parser = argparse.ArgumentParser(
        description="Dry-run JANSETU AI catalogue import validation (no Firestore writes in Prompt 04)."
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
        default=True,
        help="Validate and compute planned Firestore writes without writing (default).",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Reserved for Prompt 05 transactional Firestore import.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit dry-run report as JSON.",
    )
    args = parser.parse_args(argv)

    if args.execute:
        print(
            "ERROR: Transactional Firestore import execution is reserved for Prompt 05. "
            "Use --dry-run to validate without database writes.",
            file=sys.stderr,
        )
        return 2

    report = validate_catalogue_directory(args.data_dir, include_dry_run_summary=True)
    if args.json:
        print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
    else:
        print(format_dry_run_text(report))

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
