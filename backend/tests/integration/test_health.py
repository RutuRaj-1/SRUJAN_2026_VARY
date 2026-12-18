"""Integration tests for the /api/v1/health endpoint and CORS."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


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
    assert body["supported_locales"] == ["mr-IN", "hi-IN", "en-IN"]
    assert body["dependencies"]["sarvam_configured"] is True
    assert body["dependencies"]["firestore_configured"] is True
    assert "super-secret-value" not in response.text
