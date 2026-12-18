"""Unit tests for Pydantic schemas, typed rule AST, synthetic fixtures, and integrity checks."""

import json
from pathlib import Path

from pydantic import ValidationError
import pytest

from app.schemas.catalogue import (
    DomainDoc,
    QuestionFieldDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.documents import DependencyEdgeDoc
from app.schemas.integrity import CatalogueBundle, CatalogueIntegrityError
from app.schemas.rules import ComparisonRuleNode, LogicalRuleNode
from app.schemas.session import (
    DocumentCheckDoc,
    EvaluationDoc,
    FactDoc,
    PlanDoc,
    PlanTaskDoc,
    SessionDoc,
    StatusEventDoc,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SYNTHETIC_DIR = REPO_ROOT / "data" / "fixtures" / "synthetic"


def _load_synthetic_catalogue() -> dict:
    path = SYNTHETIC_DIR / "synthetic_catalogue_bundle.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _make_non_synthetic_reviewed_bundle_dict() -> dict:
    raw = _load_synthetic_catalogue()["bundle"]
    raw["source_versions"][0]["is_synthetic"] = False
    raw["source_versions"][0]["approval_state"] = "APPROVED"
    raw["source_versions"][0]["reviewed_at"] = "2026-12-18T00:00:00Z"
    raw["source_versions"][0]["reviewer_id"] = "rev-001"
    raw["schemes"][0]["is_synthetic"] = False
    raw["scheme_versions"][0]["is_synthetic"] = False
    raw["scheme_versions"][0]["coverage_status"] = "WORKFLOW_READY"
    raw["scheme_versions"][0]["coverage_level"] = "complete"
    raw["scheme_versions"][0]["is_immutable"] = True
    for coll in (
        "scheme_localizations",
        "fields",
        "eligibility_rules",
        "document_types",
        "document_groups",
        "document_group_members",
        "prerequisite_services",
        "dependency_edges",
        "application_steps",
    ):
        for item in raw[coll]:
            item["is_synthetic"] = False
    return raw


def test_synthetic_fixtures_validate_and_are_blocked_from_published_catalogue() -> None:
    cat_raw = _load_synthetic_catalogue()
    assert cat_raw["is_synthetic"] is True
    bundle = CatalogueBundle.model_validate(cat_raw["bundle"])
    assert len(bundle.domains) == 5

    bundle.validate_integrity(allow_synthetic=True)
    with pytest.raises(CatalogueIntegrityError, match="Synthetic record"):
        bundle.validate_integrity(allow_synthetic=False)

    sess_raw = json.loads(
        (SYNTHETIC_DIR / "synthetic_session_journey.json").read_text(encoding="utf-8")
    )
    assert sess_raw["is_synthetic"] is True
    SessionDoc.model_validate(sess_raw["session"])
    for fact in sess_raw["facts"]:
        FactDoc.model_validate(fact)
    for dc in sess_raw["document_checks"]:
        DocumentCheckDoc.model_validate(dc)
    EvaluationDoc.model_validate(sess_raw["evaluation"])
    PlanDoc.model_validate(sess_raw["plan"])
    for task in sess_raw["plan_tasks"]:
        PlanTaskDoc.model_validate(task)
    for evt in sess_raw["status_events"]:
        StatusEventDoc.model_validate(evt)


def test_invalid_schemas_and_missing_fields_are_rejected() -> None:
    # Extra unknown field rejected
    with pytest.raises(ValidationError):
        DomainDoc.model_validate(
            {
                "id": "education",
                "slug": "education",
                "name": {"mr-IN": "a", "hi-IN": "b", "en-IN": "c"},
                "display_order": 1,
                "unexpected": "nope",
            }
        )

    # Missing required locale rejected
    with pytest.raises(ValidationError):
        QuestionFieldDoc.model_validate(
            {
                "id": "age",
                "fact_key": "age",
                "value_type": "integer",
                "prompts": {"en-IN": "Age?", "hi-IN": "उम्र?"},
            }
        )

    # Synthetic source cannot be APPROVED
    with pytest.raises(ValidationError):
        SourceVersionDoc.model_validate(
            {
                "id": "src__v1",
                "source_id": "src",
                "version": 1,
                "url": "https://example.gov.in/doc",
                "publisher": "Dept",
                "document_title": "Doc",
                "evidence_locator": "Sec 1",
                "checksum": "abcd1234",
                "retrieved_at": "2026-12-18T00:00:00Z",
                "reviewed_at": "2026-12-18T00:00:00Z",
                "reviewer_id": "rev-1",
                "approval_state": "APPROVED",
                "is_synthetic": True,
            }
        )

    # WORKFLOW_READY requires complete coverage and non-synthetic flag
    with pytest.raises(ValidationError):
        SchemeVersionDoc.model_validate(
            {
                "id": "s1__v1",
                "scheme_id": "s1",
                "revision": 1,
                "official_name": "Test",
                "jurisdiction": {"level": "state", "state_codes": []},
                "beneficiary_type": "student",
                "coverage_status": "WORKFLOW_READY",
                "coverage_level": "incomplete",
                "application_channel": "official_portal",
                "benefit": {"benefit_type": "grant"},
                "issuing_authority": "Dept",
                "source_version_ids": ["src__v1"],
            }
        )

    # Fact value_type mismatch rejected
    with pytest.raises(ValidationError):
        FactDoc.model_validate(
            {
                "id": "sess1__age",
                "session_id": "sess1",
                "fact_key": "age",
                "value": True,
                "value_type": "integer",
                "provenance": "user_text",
                "updated_at": "2026-12-18T00:00:00Z",
            }
        )

    # Unmasked 12-digit Aadhaar rejected in StatusEventDoc
    with pytest.raises(ValidationError):
        StatusEventDoc.model_validate(
            {
                "id": "evt1",
                "plan_id": "plan1",
                "session_id": "sess1",
                "event_type": "SUBMISSION_REPORTED",
                "status": "SUBMISSION_REPORTED",
                "provenance": "user_reported",
                "masked_reference": "1234 5678 9012",
                "recorded_at": "2026-12-18T00:00:00Z",
            }
        )

    # Session expiry <= created_at rejected
    with pytest.raises(ValidationError):
        SessionDoc.model_validate(
            {
                "id": "sess1",
                "guest_token_hash": "hash123",
                "created_at": "2026-12-18T08:00:00Z",
                "updated_at": "2026-12-18T08:00:00Z",
                "expires_at": "2026-12-18T08:00:00Z",
            }
        )


def test_invalid_rules_and_self_loop_edges_are_rejected() -> None:
    leaf = ComparisonRuleNode(
        rule_id="r1",
        field_key="age",
        op="GTE",
        value=18,
        source_version_id="src__v1",
        reason_code="AGE_18",
    )

    # NOT must have exactly 1 child
    with pytest.raises(ValidationError):
        LogicalRuleNode(op="NOT", children=[leaf, leaf])

    # BETWEEN requires max_value >= value
    with pytest.raises(ValidationError):
        ComparisonRuleNode(
            rule_id="r2",
            field_key="age",
            op="BETWEEN",
            value=60,
            source_version_id="src__v1",
            reason_code="AGE_RANGE",
        )
    with pytest.raises(ValidationError):
        ComparisonRuleNode(
            rule_id="r2",
            field_key="age",
            op="BETWEEN",
            value=60,
            max_value=50,
            source_version_id="src__v1",
            reason_code="AGE_RANGE",
        )

    # IN requires non-empty list
    with pytest.raises(ValidationError):
        ComparisonRuleNode(
            rule_id="r3",
            field_key="state",
            op="IN",
            value=[],
            source_version_id="src__v1",
            reason_code="STATE",
        )

    # DependencyEdge self-loop rejected
    with pytest.raises(ValidationError):
        DependencyEdgeDoc(
            id="edge1",
            from_node_type="prerequisite_service",
            from_node_id="svc1",
            to_node_type="prerequisite_service",
            to_node_id="svc1",
            relation="REQUIRES",
            source_version_id="src__v1",
        )


def test_integrity_rejects_duplicate_ids_broken_refs_and_version_violations() -> None:
    base = _make_non_synthetic_reviewed_bundle_dict()
    CatalogueBundle.model_validate(base).validate_integrity(allow_synthetic=False)

    # Duplicate canonical ID
    dup_id = _make_non_synthetic_reviewed_bundle_dict()
    dup_id["schemes"].append(dict(dup_id["schemes"][0]))
    with pytest.raises(CatalogueIntegrityError, match="Duplicate canonical ID"):
        CatalogueBundle.model_validate(dup_id).validate_integrity(allow_synthetic=False)

    # Duplicate scheme revision
    dup_rev = _make_non_synthetic_reviewed_bundle_dict()
    second_ver = dict(dup_rev["scheme_versions"][0])
    second_ver["id"] = "syn_edu_fee_001__v1_dup"
    dup_rev["scheme_versions"].append(second_ver)
    with pytest.raises(CatalogueIntegrityError, match="Duplicate scheme revision"):
        CatalogueBundle.model_validate(dup_rev).validate_integrity(allow_synthetic=False)

    # Broken field reference in rule AST
    bad_field = _make_non_synthetic_reviewed_bundle_dict()
    bad_field["fields"] = [f for f in bad_field["fields"] if f["id"] != "family_income_inr"]
    with pytest.raises(CatalogueIntegrityError, match="unknown field_key"):
        CatalogueBundle.model_validate(bad_field).validate_integrity(allow_synthetic=False)

    # Broken source reference / unapproved source for published scheme
    unapproved_src = _make_non_synthetic_reviewed_bundle_dict()
    unapproved_src["source_versions"][0]["approval_state"] = "DRAFT"
    with pytest.raises(CatalogueIntegrityError, match="unapproved source"):
        CatalogueBundle.model_validate(unapproved_src).validate_integrity(allow_synthetic=False)

    # Broken document_type reference in DocumentGroupMemberDoc
    bad_doc = _make_non_synthetic_reviewed_bundle_dict()
    bad_doc["document_group_members"][0]["document_type_id"] = "missing_doc"
    with pytest.raises(CatalogueIntegrityError, match="missing document_type"):
        CatalogueBundle.model_validate(bad_doc).validate_integrity(allow_synthetic=False)

    # Broken prerequisite service reference in DependencyEdgeDoc
    bad_edge = _make_non_synthetic_reviewed_bundle_dict()
    bad_edge["dependency_edges"][0]["to_node_id"] = "missing_svc"
    with pytest.raises(CatalogueIntegrityError, match="missing to_node"):
        CatalogueBundle.model_validate(bad_edge).validate_integrity(allow_synthetic=False)
