"""Unit tests for ValidatedFirestoreStore integrity, immutability, and scoping."""

import json
from pathlib import Path

import pytest

from app.config import Settings
from app.repositories.errors import RepositoryAccessError
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.repositories.validated_store import ValidatedFirestoreStore
from app.schemas.integrity import CatalogueBundle, CatalogueIntegrityError
from app.schemas.session import PlanDoc, SessionDoc
from app.security.boundary import AccessContext
from tests.unit.test_firestore_repository import _FakeFirestoreClient

REPO_ROOT = Path(__file__).resolve().parents[3]
SYNTHETIC_DIR = REPO_ROOT / "data" / "fixtures" / "synthetic"


def _make_store() -> tuple[ValidatedFirestoreStore, FirestoreRepository]:
    settings = Settings(_env_file=None, firestore_emulator_host="127.0.0.1:8088")
    manager = FirestoreClientManager(settings)
    manager._client = _FakeFirestoreClient()  # noqa: SLF001 - unit test injection
    repo = FirestoreRepository(manager)
    return ValidatedFirestoreStore(repo), repo


def _reviewed_bundle() -> CatalogueBundle:
    raw = json.loads(
        (SYNTHETIC_DIR / "synthetic_catalogue_bundle.json").read_text(encoding="utf-8")
    )["bundle"]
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
    return CatalogueBundle.model_validate(raw)


def test_validated_store_blocks_synthetic_and_immutable_overwrites() -> None:
    store, _ = _make_store()
    reviewer = AccessContext(actor_role="reviewer")
    citizen = AccessContext(actor_role="citizen", session_id="sess-1")

    synthetic_raw = json.loads(
        (SYNTHETIC_DIR / "synthetic_catalogue_bundle.json").read_text(encoding="utf-8")
    )["bundle"]
    synthetic_bundle = CatalogueBundle.model_validate(synthetic_raw)

    with pytest.raises(CatalogueIntegrityError, match="Synthetic record"):
        store.save_catalogue_bundle(synthetic_bundle, reviewer)

    reviewed_bundle = _reviewed_bundle()
    with pytest.raises(RepositoryAccessError):
        store.save_catalogue_bundle(reviewed_bundle, citizen)

    written = store.save_catalogue_bundle(reviewed_bundle, reviewer)
    assert written > 0

    with pytest.raises(CatalogueIntegrityError, match="immutable"):
        store.save_catalogue_bundle(reviewed_bundle, reviewer)


def test_validated_store_owner_session_scoping_and_revision_concurrency() -> None:
    store, _ = _make_store()
    sess_raw = json.loads(
        (SYNTHETIC_DIR / "synthetic_session_journey.json").read_text(encoding="utf-8")
    )
    session = SessionDoc.model_validate(sess_raw["session"])
    plan = PlanDoc.model_validate(sess_raw["plan"])

    owner_ctx = AccessContext(actor_role="citizen", session_id=session.id, owner_id="syn_user_001")
    wrong_owner_ctx = AccessContext(
        actor_role="citizen", session_id=session.id, owner_id="other_user"
    )
    wrong_session_ctx = AccessContext(
        actor_role="citizen", session_id="other_sess", owner_id="syn_user_001"
    )

    store.create_scoped_record("sessions", session, owner_ctx)
    store.create_scoped_record("plans", plan, owner_ctx)

    with pytest.raises(RepositoryAccessError, match="Cross-owner"):
        store.get_scoped_record("plans", plan.id, PlanDoc, wrong_owner_ctx)

    with pytest.raises(RepositoryAccessError, match="Cross-session"):
        store.get_scoped_record("plans", plan.id, PlanDoc, wrong_session_ctx)

    updated = store.update_plan_with_revision(
        plan.id,
        expected_revision=1,
        updates={"status": "READY_FOR_REVIEW"},
        context=owner_ctx,
    )
    assert updated.revision == 2
    assert updated.status == "READY_FOR_REVIEW"

    with pytest.raises(CatalogueIntegrityError, match="revision conflict"):
        store.update_plan_with_revision(
            plan.id,
            expected_revision=1,
            updates={"status": "CLOSED"},
            context=owner_ctx,
        )
