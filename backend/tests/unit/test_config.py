"""Unit tests for backend configuration and secret isolation."""

import pytest

from app.config import Settings


def test_default_settings_do_not_expose_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "FIREBASE_PROJECT_ID",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "FIRESTORE_EMULATOR_HOST",
        "SARVAM_API_KEY",
        "GEMINI_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = Settings(_env_file=None)
    assert settings.default_locale == "mr-IN"
    assert list(settings.supported_locales) == [
        "mr-IN",
        "hi-IN",
        "en-IN",
        "bn-IN",
        "te-IN",
        "ta-IN",
        "gu-IN",
    ]
    assert settings.firestore_configured is False
    assert settings.firestore_auth_mode == "none"
    assert settings.sarvam_configured is False
    assert settings.gemini_configured is False
    assert "http://localhost:5173" in settings.cors_origins


def test_blank_firebase_env_strings_normalize_to_none() -> None:
    settings = Settings(
        _env_file=None,
        firebase_project_id="   ",
        google_application_credentials="",
        firestore_emulator_host="",
    )
    assert settings.firebase_project_id is None
    assert settings.google_application_credentials is None
    assert settings.firestore_emulator_host is None
    assert settings.firestore_configured is False
    assert settings.firestore_auth_mode == "none"
