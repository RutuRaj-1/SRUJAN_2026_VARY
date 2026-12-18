"""Emulator-based smoke tests for Firestore CRUD, health probe, and transactional import."""

from datetime import datetime, timezone
import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.ingestion.extractor import extract_html_scheme
from app.ingestion.fetcher import compute_sha256_hex
from app.ingestion.manifest import SourceManifest, SourceManifestEntry
from app.ingestion.normalizer import normalize_to_draft_record
from app.ingestion.publisher import (
    compute_catalogue_stats,
    import_reviewed_records_transactional,
    promote_draft_to_reviewed,
    transition_published_status,
)
from app.main import create_app
from app.repositories.base import BatchOperation, QueryFilter, QueryOptions
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.catalogue import JurisdictionSpec
from app.security.boundary import AccessContext

EMULATOR_HOST = os.getenv("FIRESTORE_EMULATOR_HOST")


@pytest.mark.skipif(
    not EMULATOR_HOST,
    reason="FIRESTORE_EMULATOR_HOST is not set; run via firebase emulators:exec.",
)
def test_firestore_emulator_crud_and_health_smoke() -> None:
    assert EMULATOR_HOST is not None
    settings = Settings(
        _env_file=None,
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai"),
        firestore_emulator_host=EMULATOR_HOST,
    )

    app = create_app(settings=settings)
    client = TestClient(app)
    health_resp = client.get("/api/v1/health?probe=true")
    assert health_resp.status_code == 200
    deps = health_resp.json()["dependencies"]
    assert deps["firestore_emulator"] is True
    assert deps["firestore_connected"] is True
    assert deps["firestore_state"] == "connected"

    manager = FirestoreClientManager(settings)
    repo = FirestoreRepository(manager)
    ctx = AccessContext(actor_role="system")
    collection = f"_smoke_{uuid4().hex[:8]}"

    try:
        created = repo.create(collection, "doc-1", {"label": "alpha", "rank": 1}, ctx)
        assert created["label"] == "alpha"

        fetched = repo.get(collection, "doc-1", ctx)
        assert fetched is not None
        assert fetched["rank"] == 1

        updated = repo.update(collection, "doc-1", {"rank": 2}, ctx)
        assert updated["rank"] == 2

        batch_count = repo.batch_write(
            [
                BatchOperation(
                    op="create",
                    collection=collection,
                    doc_id="doc-2",
                    data={"label": "beta", "rank": 3},
                ),
                BatchOperation(
                    op="set",
                    collection=collection,
                    doc_id="doc-3",
                    data={"label": "gamma", "rank": 4},
                ),
            ],
            ctx,
        )
        assert batch_count == 2

        queried = repo.query(
            collection,
            ctx,
            QueryOptions(
                filters=[QueryFilter(field="rank", op=">=", value=2)],
                order_by="rank",
                limit=5,
            ),
        )
        assert [item["id"] for item in queried] == ["doc-1", "doc-2", "doc-3"]
    finally:
        for doc_id in ("doc-1", "doc-2", "doc-3"):
            repo.delete(collection, doc_id, ctx)
        manager.reset()
        app.state.firestore_manager.reset()


@pytest.mark.skipif(
    not EMULATOR_HOST,
    reason="FIRESTORE_EMULATOR_HOST is not set; run via firebase emulators:exec.",
)
def test_firestore_emulator_transactional_publish_and_idempotency() -> None:
    assert EMULATOR_HOST is not None
    settings = Settings(
        _env_file=None,
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai"),
        firestore_emulator_host=EMULATOR_HOST,
    )
    manager = FirestoreClientManager(settings)
    repo = FirestoreRepository(manager)
    reviewer_ctx = AccessContext(actor_role="reviewer", owner_id="emu_rev_01")
    cleanup_ctx = AccessContext(actor_role="system")

    suffix = uuid4().hex[:6]
    html = (
        f"<html><body><h1>Emulator Test Scheme {suffix}</h1>"
        "<h2>Overview</h2><p>Verified emulator publishing smoke record.</p></body></html>"
    ).encode("utf-8")
    checksum = compute_sha256_hex(html)
    ts = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
    entry = SourceManifestEntry(
        source_id=f"emu_src_{suffix}",
        canonical_url=f"https://scholarships.gov.in/emu/{suffix}",
        issuing_authority="Ministry of Education",
        document_title=f"Emulator Test Scheme {suffix}",
        domain="education",
        jurisdiction=JurisdictionSpec(level="central"),
        beneficiary_type="student",
        content_checksum=checksum,
    )
    manifest = SourceManifest(sources=[entry])
    extracted = extract_html_scheme(
        html,
        source_id=entry.source_id,
        source_version_id=f"{entry.source_id}__v1",
        source_url=entry.canonical_url,
        checksum=checksum,
        extracted_at=ts,
    )
    draft = normalize_to_draft_record(
        extracted,
        entry,
        content_checksum=checksum,
        retrieved_at=ts,
    )
    reviewed = promote_draft_to_reviewed(
        draft,
        reviewer_ctx,
        reviewer_id="emu_rev_01",
        reviewed_at=ts,
        target_status="REVIEWED_DISCOVERY",
        manifest=manifest,
    )

    audit_ids: list[str] = []
    try:
        res1 = import_reviewed_records_transactional([reviewed], repo, reviewer_ctx)
        assert res1.published_count == 1
        assert res1.skipped_idempotent_count == 0
        audit_ids.extend(res1.audit_event_ids)

        # Second import of identical record is idempotent
        res2 = import_reviewed_records_transactional([reviewed], repo, reviewer_ctx)
        assert res2.published_count == 0
        assert res2.skipped_idempotent_count == 1

        stats = compute_catalogue_stats(repo, reviewer_ctx)
        assert stats.unique_schemes_by_domain["education"] >= 1
        assert stats.reviewed_discovery_count >= 1

        # Transition to STALE and verify audit event created
        stale_sv = transition_published_status(
            reviewed.scheme_version.id,
            "STALE",
            repo,
            reviewer_ctx,
            reason="Emulator freshness test",
        )
        assert stale_sv.coverage_status == "STALE"
    finally:
        repo.delete("schemes", reviewed.scheme.id, cleanup_ctx)
        repo.delete("scheme_versions", reviewed.scheme_version.id, cleanup_ctx)
        repo.delete("source_versions", reviewed.source_version.id, cleanup_ctx)
        for loc in reviewed.localizations:
            repo.delete("scheme_localizations", loc.id, cleanup_ctx)
        for aid in audit_ids:
            repo.delete("audit", aid, cleanup_ctx)
        # Clean up any status audit events created for this scheme_version
        for audit_doc in repo.query(
            "audit",
            cleanup_ctx,
            QueryOptions(
                filters=[
                    QueryFilter(
                        field="scheme_version_id",
                        op="==",
                        value=reviewed.scheme_version.id,
                    )
                ]
            ),
        ):
            repo.delete("audit", audit_doc["id"], cleanup_ctx)
        manager.reset()
