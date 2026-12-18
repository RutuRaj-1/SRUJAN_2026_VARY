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


def test_production_requires_explicit_https_cors_origins() -> None:
    insecure_http = Settings(
        _env_file=None,
        app_env="production",
        frontend_origins="http://localhost:5173",
    )
    with pytest.raises(ValueError, match="HTTPS"):
        insecure_http.validate_production_cors()

    wildcard = Settings(_env_file=None, app_env="production", frontend_origins="*")
    with pytest.raises(ValueError, match="HTTPS"):
        wildcard.validate_production_cors()

    prod_settings = Settings(
        _env_file=None,
        app_env="production",
        frontend_origins="https://jansetu.example.gov.in, https://www.jansetu.example.gov.in",
    )
    prod_settings.validate_production_cors()
    assert prod_settings.cors_origins == [
        "https://jansetu.example.gov.in",
        "https://www.jansetu.example.gov.in",
    ]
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


def test_production_requires_explicit_https_cors_origins() -> None:
    insecure_http = Settings(
        _env_file=None,
        app_env="production",
        frontend_origins="http://localhost:5173",
    )
    with pytest.raises(ValueError, match="HTTPS"):
        insecure_http.validate_production_cors()

    wildcard = Settings(_env_file=None, app_env="production", frontend_origins="*")
    with pytest.raises(ValueError, match="HTTPS"):
        wildcard.validate_production_cors()

    prod_settings = Settings(
        _env_file=None,
        app_env="production",
        frontend_origins="https://jansetu.example.gov.in, https://www.jansetu.example.gov.in",
    )
    prod_settings.validate_production_cors()
    assert prod_settings.cors_origins == [
        "https://jansetu.example.gov.in",
        "https://www.jansetu.example.gov.in",
    ]
