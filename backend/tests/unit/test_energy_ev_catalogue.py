"""Validation tests for Prompt 07 energy_ev drafts, provenance, and workflows."""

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


def test_energy_ev_manifest_and_20_drafts_valid_with_beneficiary_differentiation() -> None:
    manifest = load_manifest(DATA_ROOT / "sources" / "manifest.json")
    assert len(manifest.sources) >= 40
    energy_sources = [s for s in manifest.sources if s.domain == "energy_ev"]
    assert len(energy_sources) == 20

    for entry in energy_sources:
        manifest.assert_url_allowed(entry.canonical_url)
        assert entry.acquisition_method == "manual_capture"
        assert entry.last_retrieved_at is not None
        assert entry.content_checksum

    reviewed_files = sorted((DATA_ROOT / "reviewed" / "energy_ev").glob("*.json"))
    draft_files = sorted((DATA_ROOT / "drafts" / "energy_ev").glob("*.json"))
    domain_files = reviewed_files + draft_files
    assert len(domain_files) == 20

    ids: set[str] = set()
    slugs: set[str] = set()
    names: set[str] = set()
    beneficiary_types: set[str] = set()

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
        beneficiary_types.add(rec.scheme_version.beneficiary_type)

    assert len(ids) == 20
    assert len(slugs) == 20
    assert len(names) == 20
    # Must differentiate household, individual, farmer, and business eligibility
    assert {"household", "individual", "farmer", "business"}.issubset(beneficiary_types)

    # Verify PM E-DRIVE validity & EV category-specific restrictions preserved
    pm_edrive_path = next(
        p for p in domain_files if p.name.startswith("energy_ev_pm_e_drive_scheme_ev_purchase_")
    )
    pm_edrive = (
        ReviewedCatalogueRecord.model_validate_json(pm_edrive_path.read_text(encoding="utf-8"))
        if pm_edrive_path.parent.parent.name == "reviewed"
        else DraftCatalogueRecord.model_validate_json(pm_edrive_path.read_text(encoding="utf-8"))
    )
    assert pm_edrive.scheme_version.effective_to == date(2028, 3, 31)

    report = validate_catalogue_directory(DATA_ROOT, include_dry_run_summary=True)
    assert report.passed is True
    assert report.valid_records >= 40
    assert report.domain_counts["social_welfare"] == 20
    assert report.domain_counts["energy_ev"] == 20
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert report.synthetic_violation_count == 0
    assert report.dry_run_import is not None
    assert (
        report.dry_run_import.eligible_reviewed_records
        + report.dry_run_import.excluded_draft_records
    ) >= 40


def test_detailed_energy_ev_workflows_and_dependency_graphs_valid_and_acyclic() -> None:
    doc_svc_raw = json.loads(
        (DATA_ROOT / "document_services" / "energy_ev_prerequisite_services.json").read_text(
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
        DATA_ROOT / "workflows" / "energy_ev_pm_surya_ghar_workflow.json",
        DATA_ROOT / "workflows" / "energy_ev_pm_edrive_workflow.json",
    ]
    for wf_path in workflow_files:
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        assert raw["record_state"] == "DRAFT"
        assert raw["is_synthetic"] is False

        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)

        assert len(bundle.eligibility_rules) >= 1
        assert len(bundle.document_groups) >= 3
        assert len(bundle.prerequisite_services) >= 1
        assert len(bundle.dependency_edges) >= 1
        assert len(bundle.application_steps) >= 4

        field_keys = {f.fact_key for f in bundle.fields}
        for rule in bundle.eligibility_rules:
            assert extract_rule_field_keys(rule.expression).issubset(field_keys)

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
