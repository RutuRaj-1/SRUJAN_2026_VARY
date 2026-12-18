"""Tests for validate_catalogue.py and import_catalogue.py --dry-run CLI tools."""

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys

import pytest

from app.ingestion.extractor import extract_html_scheme
from app.ingestion.fetcher import compute_sha256_hex
from app.ingestion.manifest import SourceManifest, SourceManifestEntry, save_manifest
from app.ingestion.normalizer import normalize_to_draft_record, write_draft_record
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.catalogue import JurisdictionSpec

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import import_catalogue  # noqa: E402
import validate_catalogue  # noqa: E402


def _seed_temp_data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    (data_dir / "sources").mkdir(parents=True)
    for domain in (
        "social_welfare",
        "energy_ev",
        "finance_banking",
        "education",
        "women_empowerment",
    ):
        (data_dir / "drafts" / domain).mkdir(parents=True)
        (data_dir / "reviewed" / domain).mkdir(parents=True)

    entry = SourceManifestEntry(
        source_id="edu_src_01",
        canonical_url="https://scholarships.gov.in/scheme-1",
        issuing_authority="Ministry of Education",
        document_title="National Means Support",
        domain="education",
        jurisdiction=JurisdictionSpec(level="central"),
        beneficiary_type="student",
    )
    save_manifest(SourceManifest(sources=[entry]), data_dir / "sources" / "manifest.json")

    html = b"<html><body><h1>National Means Support</h1><p>Educational support details.</p></body></html>"
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
    checksum = compute_sha256_hex(html)
    extracted = extract_html_scheme(
        html,
        source_id=entry.source_id,
        source_version_id="edu_src_01__v1",
        source_url=entry.canonical_url,
        checksum=checksum,
        extracted_at=ts,
    )
    draft = normalize_to_draft_record(extracted, entry, content_checksum=checksum, retrieved_at=ts)
    write_draft_record(draft, data_dir)
    return data_dir


def test_repo_baseline_validate_and_dry_run_pass(capsys: pytest.CaptureFixture[str]) -> None:
    rc_val = validate_catalogue.main(["--data-dir", str(REPO_ROOT / "data")])
    assert rc_val == 0
    out_val = capsys.readouterr().out
    assert "Status: PASSED" in out_val

    rc_imp = import_catalogue.main(["--data-dir", str(REPO_ROOT / "data"), "--dry-run"])
    assert rc_imp == 0
    out_imp = capsys.readouterr().out
    assert "Eligible reviewed records: 100" in out_imp
    assert "Excluded DRAFT records (never auto-published): 0" in out_imp
    assert "Planned total Firestore writes (dry-run only): 1012" in out_imp

    # Unauthorized role for --execute is rejected cleanly
    rc_unauth = import_catalogue.main(
        ["--data-dir", str(REPO_ROOT / "data"), "--execute", "--role", "editor"]
    )
    assert rc_unauth == 1


def test_validator_catches_duplicates_invalid_sources_and_synthetic_leaks(tmp_path: Path) -> None:
    data_dir = _seed_temp_data_dir(tmp_path)
    clean_report = validate_catalogue_directory(data_dir, include_dry_run_summary=True)
    assert clean_report.passed is True
    assert clean_report.draft_count == 1
    assert clean_report.dry_run_import is not None
    assert clean_report.dry_run_import.excluded_draft_records == 1
    assert clean_report.dry_run_import.total_planned_writes == 0

    # Copy draft file to create a duplicate record
    edu_files = list((data_dir / "drafts" / "education").glob("*.json"))
    assert len(edu_files) == 1
    dup_path = data_dir / "drafts" / "education" / "duplicate_copy.json"
    shutil.copyfile(edu_files[0], dup_path)

    dup_report = validate_catalogue_directory(data_dir)
    assert dup_report.passed is False
    assert dup_report.duplicate_count >= 1

    dup_path.unlink()

    # Leak synthetic fixture into drafts/ and verify validator rejects it
    syn_src = REPO_ROOT / "data" / "fixtures" / "synthetic" / "synthetic_catalogue_bundle.json"
    syn_leak = data_dir / "drafts" / "education" / "leaked_synthetic.json"
    shutil.copyfile(syn_src, syn_leak)

    syn_report = validate_catalogue_directory(data_dir)
    assert syn_report.passed is False
    assert syn_report.synthetic_violation_count == 1

    syn_leak.unlink()

    # Put an unapproved/non-gov URL into a draft record and verify failure
    draft_raw = json.loads(edu_files[0].read_text(encoding="utf-8"))
    draft_raw["scheme_version"]["official_url"] = "https://unofficial-site.com/fake"
    edu_files[0].write_text(json.dumps(draft_raw), encoding="utf-8")

    bad_url_report = validate_catalogue_directory(data_dir)
    assert bad_url_report.passed is False
    assert bad_url_report.error_count == 1
