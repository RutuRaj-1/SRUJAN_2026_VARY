"""Validation tests for Prompt 10 women_empowerment drafts, workflows, and 100-scheme catalogue."""

import json
from pathlib import Path

from app.ingestion.manifest import load_manifest
from app.ingestion.publisher import ReviewedCatalogueRecord
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.documents import DocumentTypeDoc, PrerequisiteServiceDoc
from app.schemas.enums import ALL_DOMAIN_SLUGS
from app.schemas.integrity import CatalogueBundle
from app.schemas.rules import extract_rule_field_keys

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = REPO_ROOT / "data"


def test_women_empowerment_20_drafts_and_full_100_scheme_catalogue_uniqueness() -> None:
    manifest = load_manifest(DATA_ROOT / "sources" / "manifest.json")
    assert len(manifest.sources) == 100
    women_sources = [s for s in manifest.sources if s.domain == "women_empowerment"]
    assert len(women_sources) == 20

    for entry in women_sources:
        manifest.assert_url_allowed(entry.canonical_url)
        assert entry.acquisition_method == "manual_capture"
        assert entry.last_retrieved_at is not None
        assert entry.content_checksum

    reviewed_files = sorted((DATA_ROOT / "reviewed" / "women_empowerment").glob("*.json"))
    assert len(reviewed_files) == 20

    beneficiary_types: set[str] = set()
    shg_count = 0
    for path in reviewed_files:
        rec = ReviewedCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        assert rec.is_synthetic is False
        assert rec.source_version.approval_state == "APPROVED"
        assert rec.scheme_version.coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY")
        assert rec.scheme.active_version_id == rec.scheme_version.id
        assert "curated_payload_checksum" in rec.source_version.evidence_locator
        assert len(rec.localizations) == 3

        beneficiary_types.add(rec.scheme_version.beneficiary_type)
        if "shg-collective" in rec.scheme.secondary_tags:
            shg_count += 1

    # Differentiate individual women, household, and SHG/enterprise beneficiaries
    assert {"woman", "individual", "household", "business"}.issubset(beneficiary_types)
    assert shg_count >= 4

    # Validate full 100-scheme cross-domain uniqueness across all 5 domains
    all_reviewed = sorted((DATA_ROOT / "reviewed").glob("*/*.json"))
    assert len(all_reviewed) == 100

    all_ids: set[str] = set()
    all_slugs: set[str] = set()
    all_names: set[str] = set()
    for path in all_reviewed:
        rec = ReviewedCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        all_ids.add(rec.scheme.id)
        all_slugs.add(rec.scheme.canonical_slug)
        all_names.add(rec.scheme_version.official_name.lower())

    assert len(all_ids) == 100
    assert len(all_slugs) == 100
    assert len(all_names) == 100

    report = validate_catalogue_directory(DATA_ROOT, include_dry_run_summary=True)
    assert report.passed is True
    assert report.manifest_sources_count == 100
    assert report.draft_count == 0
    assert report.reviewed_discovery_count == 90
    assert report.workflow_ready_count == 10
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert report.synthetic_violation_count == 0
    for domain in ALL_DOMAIN_SLUGS:
        assert report.domain_counts[domain] == 20
    assert report.dry_run_import is not None
    assert report.dry_run_import.eligible_reviewed_records == 100
    assert report.dry_run_import.excluded_draft_records == 0
    assert report.dry_run_import.total_planned_writes == 1012


def test_women_empowerment_and_all_10_workflows_and_consolidated_report() -> None:
    doc_svc_raw = json.loads(
        (DATA_ROOT / "document_services" / "women_empowerment_prerequisite_services.json").read_text(
            encoding="utf-8"
        )
    )
    assert doc_svc_raw["record_state"] == "DRAFT"
    assert doc_svc_raw["is_synthetic"] is False
    for dt in doc_svc_raw["document_types"]:
        DocumentTypeDoc.model_validate(dt)
    for svc in doc_svc_raw["prerequisite_services"]:
        PrerequisiteServiceDoc.model_validate(svc)

    # Validate all 10 workflows across the 5 domains and verify no cycles or broken references
    all_workflow_files = sorted((DATA_ROOT / "workflows").glob("*.json"))
    assert len(all_workflow_files) == 10

    for wf_path in all_workflow_files:
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        assert raw["record_state"] == "DRAFT"
        assert raw["is_synthetic"] is False

        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)

        field_keys = {f.fact_key for f in bundle.fields}
        for rule in bundle.eligibility_rules:
            assert extract_rule_field_keys(rule.expression).issubset(field_keys)
        for grp in bundle.document_groups:
            if grp.condition_expression is not None:
                assert extract_rule_field_keys(grp.condition_expression).issubset(field_keys)

        adj: dict[str, list[str]] = {}
        for edge in bundle.dependency_edges:
            adj.setdefault(f"{edge.from_node_type}:{edge.from_node_id}", []).append(
                f"{edge.to_node_type}:{edge.to_node_id}"
            )
        for step in bundle.application_steps:
            for dep in step.depends_on_step_ids:
                adj.setdefault(f"step:{step.id}", []).append(f"step:{dep}")

        visiting: set[str] = set()
        visited: set[str] = set()

        def _has_cycle(node: str) -> bool:
            if node in visiting:
                return True
            if node in visited:
                return False
            visiting.add(node)
            for nxt in adj.get(node, []):
                if _has_cycle(nxt):
                    return True
            visiting.remove(node)
            visited.add(node)
            return False

        for start in list(adj):
            assert not _has_cycle(start)

    # Check specific requirements on Ladki Bahin & PMMVY 2.0 workflows
    lb_raw = json.loads(
        (DATA_ROOT / "workflows" / "women_empowerment_ladki_bahin_workflow.json").read_text(
            encoding="utf-8"
        )
    )
    lb_bundle = CatalogueBundle.model_validate(lb_raw["bundle"])
    assert any(g.min_required == 1 and g.condition_expression is None for g in lb_bundle.document_groups)
    assert any(g.condition_expression is not None for g in lb_bundle.document_groups)

    pmmvy_raw = json.loads(
        (DATA_ROOT / "workflows" / "women_empowerment_pmmvy_workflow.json").read_text(
            encoding="utf-8"
        )
    )
    pmmvy_bundle = CatalogueBundle.model_validate(pmmvy_raw["bundle"])
    assert any(g.condition_expression is not None for g in pmmvy_bundle.document_groups)

    # Verify consolidated catalogue report JSON & markdown match 100 promoted schemes / 10 workflows
    report_json = json.loads((DATA_ROOT / "catalogue_report.json").read_text(encoding="utf-8"))
    assert report_json["validation_passed"] is True
    assert report_json["total_draft_schemes"] == 0
    assert (
        report_json["total_reviewed_discovery"] + report_json["total_workflow_ready_published"]
    ) == 100
    assert report_json["workflow_coverage"]["total_detailed_workflows"] == 10
    assert report_json["workflow_coverage"]["published_workflows"] == 10
    assert (DATA_ROOT / "CATALOGUE_REPORT.md").is_file()
