"""CLI tool to validate the JANSETU AI scheme catalogue and source manifest."""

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


def format_report_text(report: CatalogueValidationReport) -> str:
    """Render a human-readable validation report."""
    lines = [
        f"Catalogue Validation Report ({report.data_root})",
        f"- Manifest valid: {report.manifest_valid} (sources: {report.manifest_sources_count})",
        f"- Files scanned: {report.files_scanned}",
        f"- Valid records: {report.valid_records} "
        f"(DRAFT={report.draft_count}, REVIEWED_DISCOVERY={report.reviewed_discovery_count}, "
        f"WORKFLOW_READY={report.workflow_ready_count})",
        f"- Duplicates: {report.duplicate_count}",
        f"- Errors: {report.error_count} (synthetic violations: {report.synthetic_violation_count})",
        f"- Status: {'PASSED' if report.passed else 'FAILED'}",
    ]
    if report.duplicates:
        lines.append("Duplicates:")
        for dup in report.duplicates:
            lines.append(f"  [DUP] {dup.file_path}: {dup.message}")
    if report.errors:
        lines.append("Errors:")
        for err in report.errors:
            lines.append(f"  [{err.category}] {err.file_path}: {err.message}")
    if report.warnings:
        lines.append("Warnings:")
        for warn in report.warnings:
            lines.append(f"  [{warn.category}] {warn.file_path}: {warn.message}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Validate source manifest and draft/reviewed domain JSON files."""
    parser = argparse.ArgumentParser(
        description="Validate JANSETU AI manifest, schemas, duplicates, and synthetic isolation."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=REPO_ROOT / "data",
        help="Path to the data directory (defaults to repo ./data).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit validation report as JSON.",
    )
    args = parser.parse_args(argv)

    report = validate_catalogue_directory(args.data_dir)
    if args.json:
        print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
    else:
        print(format_report_text(report))

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
