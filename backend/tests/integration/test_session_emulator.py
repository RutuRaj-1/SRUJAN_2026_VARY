"""Integration test for Firestore-backed guest sessions against Firestore Emulator."""

import os
from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.main import create_app


@pytest.mark.skipif(
    not os.getenv("FIRESTORE_EMULATOR_HOST"),
    reason="FIRESTORE_EMULATOR_HOST must be set for Firestore Emulator integration tests.",
)
def test_firestore_emulator_guest_session_lifecycle_and_auth_boundary() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai"),
        google_application_credentials=None,
        firestore_emulator_host=os.getenv("FIRESTORE_EMULATOR_HOST"),
    )
    app = create_app(settings)
    client = TestClient(app)

    create_resp = client.post(
        "/api/v1/sessions",
        json={
            "locale": "mr-IN",
            "voice_output_enabled": False,
            "consent_accepted": True,
            "active_stage": "need_intake",
        },
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    session_id = data["session"]["id"]
    token = data["guest_token"]

    # Unauthorized cross-session access rejected with 403
    assert (
        client.get(
            f"/api/v1/sessions/{session_id}",
            headers={"Authorization": "Bearer wrong-token-value"},
        ).status_code
        == 403
    )

    # Valid Bearer resumes session from Firestore Emulator
    get_resp = client.get(
        f"/api/v1/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["active_stage"] == "need_intake"

    # Locale switch preserves active_stage
    patch_resp = client.patch(
        f"/api/v1/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"locale": "en-IN"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["locale"] == "en-IN"
    assert patch_resp.json()["active_stage"] == "need_intake"

    # Persist privacy-filtered conversation turn in Firestore Emulator + verify idempotency & history restore
    msg_hdrs = {"Authorization": f"Bearer {token}", "X-Session-Id": session_id}
    chat_resp = client.post(
        "/api/v1/conversation/message",
        headers={**msg_hdrs, "Idempotency-Key": "emu_msg_1"},
        json={
            "message": "Senior citizen pension help; ID 1234 5678 9012",
            "stage": "need_intake",
            "locale": "en-IN",
            "input_mode": "voice",
        },
    )
    assert chat_resp.status_code == 200
    chat_dup = client.post(
        "/api/v1/conversation/message",
        headers={**msg_hdrs, "Idempotency-Key": "emu_msg_1"},
        json={
            "message": "Senior citizen pension help; ID 1234 5678 9012",
            "stage": "need_intake",
            "locale": "en-IN",
            "input_mode": "voice",
        },
    )
    assert chat_dup.status_code == 200
    assert chat_dup.json()["idempotent_replay"] is True

    hist_resp = client.get("/api/v1/conversation/history", headers=msg_hdrs)
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()
    assert hist_data["total_count"] == 2
    assert "XXXX-XXXX-9012" in hist_data["turns"][0]["text"]
    assert "1234 5678 9012" not in hist_data["turns"][0]["text"]

    # Delete session and verify 404 after deletion (including cascading conversation_turns cleanup)
    del_resp = client.delete(
        f"/api/v1/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    assert (
        client.get(
            f"/api/v1/sessions/{session_id}",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code
        == 404
    )
    assert client.get("/api/v1/conversation/history", headers=msg_hdrs).status_code == 404
