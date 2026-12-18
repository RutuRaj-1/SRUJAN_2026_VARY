"""Emulator-based smoke test for Firestore CRUD, queries, batches, and health probe."""

import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.main import create_app
from app.repositories.base import BatchOperation, QueryFilter, QueryOptions
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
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
