"""Validation tests for Prompt 09 education drafts, provenance, and workflows."""

from datetime import date
import json
from pathlib import Path

from app.ingestion.manifest import load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.publisher import ReviewedCatalogueRecord
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.documents import DocumentTypeDoc, PrerequisiteServiceDoc
from app.schemas.integrity import CatalogueBundle
from app.schemas.rules import extract_rule_field_keys

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = REPO_ROOT / "data"


def test_education_manifest_and_20_drafts_valid_and_unique_across_domains() -> None:
    manifest = load_manifest(DATA_ROOT / "sources" / "manifest.json")
    assert len(manifest.sources) >= 80
    edu_sources = [s for s in manifest.sources if s.domain == "education"]
    assert len(edu_sources) == 20

    for entry in edu_sources:
        manifest.assert_url_allowed(entry.canonical_url)
        assert entry.acquisition_method == "manual_capture"
        assert entry.last_retrieved_at is not None
        assert entry.content_checksum

    reviewed_files = sorted((DATA_ROOT / "reviewed" / "education").glob("*.json"))
    draft_files = sorted((DATA_ROOT / "drafts" / "education").glob("*.json"))
    domain_files = reviewed_files + draft_files
    assert len(domain_files) == 20

    ids: set[str] = set()
    slugs: set[str] = set()
    names: set[str] = set()
    channels: set[str] = set()
    jurisdictions: set[str] = set()

    for path in domain_files:
        rec = (
            ReviewedCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
            if path.parent.parent.name == "reviewed"
            else DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        )
        assert rec.is_synthetic is False
        assert "curated_payload_checksum" in rec.source_version.evidence_locator
        assert len(rec.localizations) == 3

        ids.add(rec.scheme.id)
        slugs.add(rec.scheme.canonical_slug)
        names.add(rec.scheme_version.official_name.lower())
        channels.add(rec.scheme_version.application_channel)
        jurisdictions.add(rec.scheme_version.jurisdiction.level)

    assert len(ids) == 20
    assert len(slugs) == 20
    assert len(names) == 20
    assert {"official_portal", "hybrid", "bank"}.issubset(channels)
    assert {"state", "central"}.issubset(jurisdictions)

    all_records = sorted((DATA_ROOT / "reviewed").glob("*/*.json")) + sorted((DATA_ROOT / "drafts").glob("*/*.json"))
    assert len(all_records) >= 80
    all_ids: set[str] = set()
    all_slugs: set[str] = set()
    all_names: set[str] = set()
    for path in all_records:
        rec = (
            ReviewedCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
            if path.parent.parent.name == "reviewed"
            else DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        )
        all_ids.add(rec.scheme.id)
        all_slugs.add(rec.scheme.canonical_slug)
        all_names.add(rec.scheme_version.official_name.lower())
    assert len(all_ids) == len(all_records)
    assert len(all_slugs) == len(all_records)
    assert len(all_names) == len(all_records)

    csss_path = next(
        p for p in domain_files if p.name.startswith("education_pm_usp_central_sector_scheme_")
    )
    csss = (
        ReviewedCatalogueRecord.model_validate_json(csss_path.read_text(encoding="utf-8"))
        if csss_path.parent.parent.name == "reviewed"
        else DraftCatalogueRecord.model_validate_json(csss_path.read_text(encoding="utf-8"))
    )
    assert csss.scheme_version.application_deadline == date(2026, 12, 31)

    rcsm_path = next(
        p for p in domain_files if p.name.startswith("education_rajarshi_chhatrapati_shahu_maharaj_shikshan_")
    )
    rcsm = (
        ReviewedCatalogueRecord.model_validate_json(rcsm_path.read_text(encoding="utf-8"))
        if rcsm_path.parent.parent.name == "reviewed"
        else DraftCatalogueRecord.model_validate_json(rcsm_path.read_text(encoding="utf-8"))
    )
    assert rcsm.scheme_version.application_deadline == date(2026, 9, 30)

    report = validate_catalogue_directory(DATA_ROOT, include_dry_run_summary=True)
    assert report.passed is True
    assert report.valid_records >= 80
    assert report.domain_counts["social_welfare"] == 20
    assert report.domain_counts["energy_ev"] == 20
    assert report.domain_counts["finance_banking"] == 20
    assert report.domain_counts["education"] == 20
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert report.synthetic_violation_count == 0
    assert report.dry_run_import is not None
    assert report.dry_run_import.eligible_reviewed_records == 100
    assert report.dry_run_import.excluded_draft_records == 0


def test_detailed_education_workflows_conditional_docs_and_acyclic_graphs() -> None:
    doc_svc_raw = json.loads(
        (DATA_ROOT / "document_services" / "education_prerequisite_services.json").read_text(
            encoding="utf-8"
        )
    )
    assert doc_svc_raw["record_state"] == "DRAFT"
    assert doc_svc_raw["is_synthetic"] is False
    for dt in doc_svc_raw["document_types"]:
        DocumentTypeDoc.model_validate(dt)
    for svc in doc_svc_raw["prerequisite_services"]:
        PrerequisiteServiceDoc.model_validate(svc)

    workflow_files = [
        DATA_ROOT / "workflows" / "education_mh_rcsm_shahu_fee_workflow.json",
        DATA_ROOT / "workflows" / "education_pm_usp_csss_workflow.json",
    ]
    for wf_path in workflow_files:
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        assert raw["record_state"] == "DRAFT"
        assert raw["is_synthetic"] is False

        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)

        assert len(bundle.eligibility_rules) >= 1
        assert len(bundle.document_groups) >= 4
        assert len(bundle.prerequisite_services) >= 2
        assert len(bundle.dependency_edges) >= 2
        assert len(bundle.application_steps) >= 5

        field_keys = {f.fact_key for f in bundle.fields}
        for rule in bundle.eligibility_rules:
            assert extract_rule_field_keys(rule.expression).issubset(field_keys)

        conditional_groups = [
            g for g in bundle.document_groups if g.condition_expression is not None
        ]
        assert len(conditional_groups) >= 2
        for grp in conditional_groups:
            assert grp.is_mandatory is False
            assert grp.condition_expression is not None
            assert extract_rule_field_keys(grp.condition_expression).issubset(field_keys)

        adj: dict[str, list[str]] = {}
        for edge in bundle.dependency_edges:
            src = f"{edge.from_node_type}:{edge.from_node_id}"
            dst = f"{edge.to_node_type}:{edge.to_node_id}"
            adj.setdefault(src, []).append(dst)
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
