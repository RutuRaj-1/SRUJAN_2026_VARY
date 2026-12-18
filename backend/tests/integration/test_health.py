"""Integration tests for the /api/v1/health endpoint, CORS, and Firestore states."""

from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.main import create_app


@pytest.fixture(autouse=True)
def _isolate_firebase_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "FIREBASE_PROJECT_ID",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "FIRESTORE_EMULATOR_HOST",
    ):
        monkeypatch.delenv(var, raising=False)


def test_health_endpoint_returns_ok_and_no_secrets() -> None:
    settings = Settings(
        _env_file=None,
        sarvam_api_key="super-secret-value",
        firebase_project_id="demo-project",
    )
    app = create_app(settings=settings)
    client = TestClient(app)

    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("x-request-id")

    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "JANSETU AI"
    assert body["default_locale"] == "mr-IN"
    assert body["supported_locales"] == [
        "mr-IN",
        "hi-IN",
        "en-IN",
        "bn-IN",
        "te-IN",
        "ta-IN",
        "gu-IN",
    ]
    assert body["dependencies"]["sarvam_configured"] is True
    assert body["dependencies"]["firestore_configured"] is True
    assert body["dependencies"]["firestore_state"] == "configured"
    assert body["dependencies"]["firestore_connected"] is False
    assert body["dependencies"]["firestore_auth_mode"] == "adc"
    assert "super-secret-value" not in response.text


def test_health_distinguishes_unconfigured_and_unavailable_states() -> None:
    unconfigured_app = create_app(settings=Settings(_env_file=None))
    unconfigured_resp = TestClient(unconfigured_app).get("/api/v1/health")
    assert unconfigured_resp.status_code == 200
    deps = unconfigured_resp.json()["dependencies"]
    assert deps["firestore_configured"] is False
    assert deps["firestore_state"] == "unconfigured"
    assert deps["firestore_auth_mode"] == "none"

    secret_path = "/nonexistent/private/firebase-key.json"
    unavailable_app = create_app(
        settings=Settings(
            _env_file=None,
            firebase_project_id="demo-project",
            google_application_credentials=secret_path,
        )
    )
    unavailable_resp = TestClient(unavailable_app).get("/api/v1/health")
    assert unavailable_resp.status_code == 200
    u_deps = unavailable_resp.json()["dependencies"]
    assert u_deps["firestore_configured"] is True
    assert u_deps["firestore_connected"] is False
    assert u_deps["firestore_state"] == "unavailable"
    assert secret_path not in unavailable_resp.text


def test_health_probe_reports_connected_when_firestore_responds(
    tmp_path: Path, monkeypatch
) -> None:
    cred_file = tmp_path / "sa.json"
    cred_file.write_text('{"type": "service_account"}', encoding="utf-8")

    fake_client = MagicMock()
    fake_client.collection.return_value.limit.return_value.get.return_value = []

    monkeypatch.setattr(
        "app.repositories.firebase_client.credentials.Certificate",
        MagicMock(return_value=MagicMock()),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firebase_admin.initialize_app",
        MagicMock(return_value=MagicMock()),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firestore.client",
        MagicMock(return_value=fake_client),
    )

    app = create_app(
        settings=Settings(
            _env_file=None,
            firebase_project_id="demo-project",
            google_application_credentials=str(cred_file),
        )
    )
    response = TestClient(app).get("/api/v1/health?probe=true")
    assert response.status_code == 200
    deps = response.json()["dependencies"]
    assert deps["firestore_configured"] is True
    assert deps["firestore_connected"] is True
    assert deps["firestore_state"] == "connected"
    assert str(cred_file) not in response.text
