"""Live Firebase Cloud Firestore connectivity, CRUD, transaction, and session smoke test.

Run explicitly via:
    $env:RUN_LIVE_FIRESTORE_TESTS='1'; backend\\.venv\\Scripts\\python.exe -m pytest -c backend\\pyproject.toml backend\\tests\\integration\\test_live_firestore_smoke.py -s -v
"""

import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.config import get_settings
from app.main import create_app
from app.repositories.base import BatchOperation, QueryFilter, QueryOptions
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.security.boundary import AccessContext


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_FIRESTORE_TESTS") != "1",
    reason="Set RUN_LIVE_FIRESTORE_TESTS=1 to run live Firebase Cloud Firestore smoke tests.",
)
def test_live_firestore_connection_crud_transaction_and_session_smoke() -> None:
    assert not os.getenv("FIRESTORE_EMULATOR_HOST"), (
        "Live Firestore test requires FIRESTORE_EMULATOR_HOST to be unset."
    )
    get_settings.cache_clear()
    settings = get_settings()

    assert settings.demo_mode is False
    assert settings.firestore_emulator_host is None
    assert settings.firestore_auth_mode == "service_account"
    assert settings.firebase_project_id == "jansetu-ai-6bbcb"

    app = create_app(settings=settings)
    client = TestClient(app)

    # 1. Live non-writing health probe + CORS verification for frontend origin
    health_resp = client.get(
        "/api/v1/health?probe=true",
        headers={"Origin": "http://localhost:5173"},
    )
    assert health_resp.status_code == 200
    assert health_resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    health_body = health_resp.json()
    deps = health_body["dependencies"]
    assert health_body["demo_mode"] is False
    assert deps["firestore_configured"] is True
    assert deps["firestore_emulator"] is False
    assert deps["firestore_connected"] is True
    assert deps["firestore_state"] == "connected"
    assert deps["firestore_auth_mode"] == "service_account"
    assert "private_key" not in health_resp.text

    manager: FirestoreClientManager = app.state.firestore_manager
    repo = FirestoreRepository(manager)
    sys_ctx = AccessContext(actor_role="system")
    smoke_col = f"_smoke_live_{uuid4().hex[:8]}"
    created_smoke_ids: list[str] = []
    session_ids_to_clean: list[str] = []

    try:
        # 2. Isolated live CRUD + Batch + Transaction test
        c1 = repo.create(smoke_col, "live-1", {"label": "alpha", "seq": 1}, sys_ctx)
        created_smoke_ids.append("live-1")
        assert c1["label"] == "alpha"

        g1 = repo.get(smoke_col, "live-1", sys_ctx)
        assert g1 is not None and g1["seq"] == 1

        u1 = repo.update(smoke_col, "live-1", {"seq": 2}, sys_ctx)
        assert u1["seq"] == 2

        repo.batch_write(
            [
                BatchOperation(
                    op="create",
                    collection=smoke_col,
                    doc_id="live-2",
                    data={"label": "beta", "seq": 3},
                ),
            ],
            sys_ctx,
        )
        created_smoke_ids.append("live-2")

        queried = repo.query(
            smoke_col,
            sys_ctx,
            QueryOptions(filters=[QueryFilter(field="seq", op=">=", value=2)]),
        )
        assert {item["id"] for item in queried} == {"live-1", "live-2"}

        # Transactional write & readback
        def _txn_fn(txn):
            existing = txn.get(smoke_col, "live-1")
            assert existing is not None and existing["seq"] == 2
            txn.update(smoke_col, "live-1", {"seq": 99})
            return True

        assert repo.run_transaction(_txn_fn, sys_ctx) is True
        after_txn = repo.get(smoke_col, "live-1", sys_ctx)
        assert after_txn is not None and after_txn["seq"] == 99

        # 3. Live FastAPI Session + Privacy-Filtered Conversation Persistence + Cross-Session 403 + Cascading Delete
        s1 = client.post(
            "/api/v1/sessions",
            json={
                "locale": "mr-IN",
                "voice_output_enabled": False,
                "consent_accepted": True,
                "active_stage": "need_intake",
            },
        )
        assert s1.status_code == 201
        s1_data = s1.json()
        s1_id = s1_data["session"]["id"]
        s1_tok = s1_data["guest_token"]
        session_ids_to_clean.append(s1_id)

        s2 = client.post(
            "/api/v1/sessions",
            json={"locale": "en-IN", "consent_accepted": True, "active_stage": "need_intake"},
        ).json()
        s2_id = s2["session"]["id"]
        s2_tok = s2["guest_token"]
        session_ids_to_clean.append(s2_id)

        hdr1 = {"Authorization": f"Bearer {s1_tok}", "X-Session-Id": s1_id}
        hdr2_cross = {"Authorization": f"Bearer {s2_tok}", "X-Session-Id": s1_id}

        # Cross-session read rejected (403)
        assert client.get(f"/api/v1/sessions/{s1_id}", headers=hdr2_cross).status_code == 403

        # Live conversation turn persistence + Aadhaar masking + idempotency
        conv = client.post(
            "/api/v1/conversation/message",
            headers={**hdr1, "Idempotency-Key": "live_smoke_msg_1"},
            json={
                "message": "मला पेन्शन योजना हवी आहे ID 1234 5678 9012",
                "stage": "need_intake",
                "locale": "mr-IN",
                "include_discovery": True,
            },
        )
        assert conv.status_code == 200
        assert conv.json()["idempotent_replay"] is False

        conv_dup = client.post(
            "/api/v1/conversation/message",
            headers={**hdr1, "Idempotency-Key": "live_smoke_msg_1"},
            json={
                "message": "मला पेन्शन योजना हवी आहे ID 1234 5678 9012",
                "stage": "need_intake",
                "locale": "mr-IN",
                "include_discovery": True,
            },
        )
        assert conv_dup.status_code == 200
        assert conv_dup.json()["idempotent_replay"] is True

        hist = client.get("/api/v1/conversation/history", headers=hdr1)
        assert hist.status_code == 200
        assert hist.json()["total_count"] == 2
        assert "XXXX-XXXX-9012" in hist.json()["turns"][0]["text"]
        assert "1234 5678 9012" not in hist.json()["turns"][0]["text"]

        # Read-only check of live published schemes collection
        live_schemes = repo.query("schemes", sys_ctx)
        print(f"\n[LIVE FIRESTORE] Connected to jansetu-ai-6bbcb; published schemes count = {len(live_schemes)}")

        # Application progress & preference persistence across reloads
        patch_resp = client.patch(
            f"/api/v1/sessions/{s1_id}",
            headers=hdr1,
            json={"active_stage": "application_guide", "voice_output_enabled": True},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["active_stage"] == "application_guide"
        assert patch_resp.json()["voice_output_enabled"] is True

        # Cascading session deletion cleans live session + conversation_turns
        assert client.delete(f"/api/v1/sessions/{s1_id}", headers=hdr1).status_code == 200
        session_ids_to_clean.remove(s1_id)
        assert client.delete(
            f"/api/v1/sessions/{s2_id}",
            headers={"Authorization": f"Bearer {s2_tok}", "X-Session-Id": s2_id},
        ).status_code == 200
        session_ids_to_clean.remove(s2_id)
        assert client.get(f"/api/v1/sessions/{s1_id}", headers=hdr1).status_code == 404
    finally:
        for did in created_smoke_ids:
            try:
                repo.delete(smoke_col, did, sys_ctx)
            except Exception:
                pass
        for sid in session_ids_to_clean:
            try:
                repo.delete("sessions", sid, sys_ctx)
            except Exception:
                pass
        manager.reset()
