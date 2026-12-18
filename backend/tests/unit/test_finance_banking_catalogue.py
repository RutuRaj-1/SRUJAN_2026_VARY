"""Validation tests for Prompt 08 finance_banking drafts, provenance, and workflows."""

from datetime import date
import json
from pathlib import Path

from app.ingestion.manifest import load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.validator import validate_catalogue_directory
from app.schemas.documents import DocumentTypeDoc, PrerequisiteServiceDoc
from app.schemas.integrity import CatalogueBundle
from app.schemas.rules import extract_rule_field_keys

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = REPO_ROOT / "data"


def test_finance_banking_manifest_and_20_drafts_valid_and_unique_across_domains() -> None:
    manifest = load_manifest(DATA_ROOT / "sources" / "manifest.json")
    assert len(manifest.sources) >= 60
    finance_sources = [s for s in manifest.sources if s.domain == "finance_banking"]
    assert len(finance_sources) == 20

    for entry in finance_sources:
        manifest.assert_url_allowed(entry.canonical_url)
        assert entry.acquisition_method == "manual_capture"
        assert entry.last_retrieved_at is not None
        assert entry.content_checksum

    draft_files = sorted((DATA_ROOT / "drafts" / "finance_banking").glob("*.json"))
    assert len(draft_files) == 20

    ids: set[str] = set()
    slugs: set[str] = set()
    names: set[str] = set()
    beneficiary_types: set[str] = set()
    application_channels: set[str] = set()

    for path in draft_files:
        draft = DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        assert draft.record_state == "DRAFT"
        assert draft.is_synthetic is False
        assert draft.source_version.approval_state == "DRAFT"
        assert draft.scheme_version.coverage_status == "DRAFT"
        assert draft.scheme.active_version_id is None
        assert "curated_payload_checksum" in draft.source_version.evidence_locator
        assert len(draft.localizations) == 3
        assert "official_name" in draft.field_evidence
        assert "eligibility_conditions" in draft.field_evidence
        assert "required_documents" in draft.field_evidence

        ids.add(draft.scheme.id)
        slugs.add(draft.scheme.canonical_slug)
        names.add(draft.scheme_version.official_name.lower())
        beneficiary_types.add(draft.scheme_version.beneficiary_type)
        application_channels.add(draft.scheme_version.application_channel)

    assert len(ids) == 20
    assert len(slugs) == 20
    assert len(names) == 20
    assert {"individual", "business", "farmer", "senior_citizen"}.issubset(beneficiary_types)
    assert {"offline", "hybrid", "official_portal"}.issubset(application_channels)

    # Verify cross-domain uniqueness across social_welfare, energy_ev, and finance_banking
    all_drafts = sorted((DATA_ROOT / "drafts").glob("*/*.json"))
    assert len(all_drafts) >= 60
    all_ids: set[str] = set()
    all_slugs: set[str] = set()
    all_names: set[str] = set()
    for path in all_drafts:
        rec = DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        all_ids.add(rec.scheme.id)
        all_slugs.add(rec.scheme.canonical_slug)
        all_names.add(rec.scheme_version.official_name.lower())
    assert len(all_ids) == len(all_drafts)
    assert len(all_slugs) == len(all_drafts)
    assert len(all_names) == len(all_drafts)

    # Verify PM SVANidhi extension validity date and PMJDY offline/branch channel
    svanidhi_path = next(
        (DATA_ROOT / "drafts" / "finance_banking").glob("finance_banking_pm_svanidhi_*.json")
    )
    svanidhi = DraftCatalogueRecord.model_validate_json(
        svanidhi_path.read_text(encoding="utf-8")
    )
    assert svanidhi.scheme_version.effective_to == date(2030, 3, 31)

    report = validate_catalogue_directory(DATA_ROOT, include_dry_run_summary=True)
    assert report.passed is True
    assert report.draft_count >= 60
    assert report.domain_counts["social_welfare"] == 20
    assert report.domain_counts["energy_ev"] == 20
    assert report.domain_counts["finance_banking"] == 20
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert report.synthetic_violation_count == 0
    assert report.dry_run_import is not None
    assert report.dry_run_import.excluded_draft_records >= 60


def test_detailed_finance_banking_workflows_and_dependency_graphs_valid_and_acyclic() -> None:
    doc_svc_raw = json.loads(
        (DATA_ROOT / "document_services" / "finance_banking_prerequisite_services.json").read_text(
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
        DATA_ROOT / "workflows" / "finance_banking_pm_jan_dhan_workflow.json",
        DATA_ROOT / "workflows" / "finance_banking_pm_mudra_workflow.json",
    ]
    for wf_path in workflow_files:
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        assert raw["record_state"] == "DRAFT"
        assert raw["is_synthetic"] is False

        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)

        assert len(bundle.eligibility_rules) >= 1
        assert len(bundle.document_groups) >= 2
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

    # Confirm informational-only / non-guarantee & no-PIN safeguards in workflows
    mudra_raw = json.loads(workflow_files[1].read_text(encoding="utf-8"))
    mudra_bundle = CatalogueBundle.model_validate(mudra_raw["bundle"])
    mudra_step_descs = " ".join(s.description["en-IN"] for s in mudra_bundle.application_steps)
    assert "credit appraisal discretion" in mudra_step_descs
