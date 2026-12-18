"""Validation tests for Prompt 06 curated social_welfare drafts and detailed workflows."""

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


def test_social_welfare_manifest_and_20_drafts_valid_and_unique() -> None:
    manifest = load_manifest(DATA_ROOT / "sources" / "manifest.json")
    social_sources = [s for s in manifest.sources if s.domain == "social_welfare"]
    assert len(social_sources) == 20
    for entry in social_sources:
        manifest.assert_url_allowed(entry.canonical_url)
        assert entry.last_retrieved_at is not None
        assert entry.content_checksum

    reviewed_files = sorted((DATA_ROOT / "reviewed" / "social_welfare").glob("*.json"))
    draft_files = sorted((DATA_ROOT / "drafts" / "social_welfare").glob("*.json"))
    domain_files = reviewed_files + draft_files
    assert len(domain_files) == 20

    ids: set[str] = set()
    slugs: set[str] = set()
    names: set[str] = set()
    for path in domain_files:
        if path.parent.parent.name == "reviewed":
            rec = ReviewedCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
            assert rec.is_synthetic is False
            assert rec.source_version.approval_state == "APPROVED"
            assert rec.scheme_version.coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY")
            assert rec.scheme.active_version_id == rec.scheme_version.id
        else:
            rec = DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
            assert rec.record_state == "DRAFT"
            assert rec.is_synthetic is False
            assert rec.source_version.approval_state == "DRAFT"
            assert rec.scheme_version.coverage_status == "DRAFT"
            assert rec.scheme.active_version_id is None
        assert len(rec.localizations) == 3
        ids.add(rec.scheme.id)
        slugs.add(rec.scheme.canonical_slug)
        names.add(rec.scheme_version.official_name.lower())

    assert len(ids) == 20
    assert len(slugs) == 20
    assert len(names) == 20

    report = validate_catalogue_directory(DATA_ROOT, include_dry_run_summary=True)
    assert report.passed is True
    assert report.domain_counts["social_welfare"] == 20
    assert report.valid_records >= 20
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert report.synthetic_violation_count == 0
    assert report.dry_run_import is not None
    assert (
        report.dry_run_import.eligible_reviewed_records
        + report.dry_run_import.excluded_draft_records
    ) >= 20


def test_detailed_social_welfare_workflows_and_dependency_graphs_valid_and_acyclic() -> None:
    doc_svc_raw = json.loads(
        (DATA_ROOT / "document_services" / "maharashtra_social_welfare_services.json").read_text(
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
        DATA_ROOT / "workflows" / "social_welfare_shravan_bal_workflow.json",
        DATA_ROOT / "workflows" / "social_welfare_sanjay_gandhi_niradhar_workflow.json",
    ]
    for wf_path in workflow_files:
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        assert raw["record_state"] == "DRAFT"
        assert raw["is_synthetic"] is False

        bundle = CatalogueBundle.model_validate(raw["bundle"])
        bundle.validate_integrity(allow_synthetic=False)

        assert len(bundle.eligibility_rules) >= 1
        assert len(bundle.document_groups) >= 2
        assert len(bundle.prerequisite_services) >= 2
        assert len(bundle.dependency_edges) >= 2
        assert len(bundle.application_steps) >= 3

        field_keys = {f.fact_key for f in bundle.fields}
        for rule in bundle.eligibility_rules:
            assert extract_rule_field_keys(rule.expression).issubset(field_keys)

        # Verify document alternative group has >1 option where expected
        members_by_group: dict[str, int] = {}
        for member in bundle.document_group_members:
            members_by_group[member.group_id] = members_by_group.get(member.group_id, 0) + 1
        assert any(count >= 2 for count in members_by_group.values())

        # Verify prerequisite dependency graph and application step graph are acyclic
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
