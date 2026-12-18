"""Unit tests for backend configuration and secret isolation."""

from app.config import Settings


def test_default_settings_do_not_expose_secrets() -> None:
    settings = Settings(_env_file=None)
    assert settings.default_locale == "mr-IN"
    assert list(settings.supported_locales) == ["mr-IN", "hi-IN", "en-IN"]
    assert settings.firestore_configured is False
    assert settings.sarvam_configured is False
    assert settings.gemini_configured is False
    assert "http://localhost:5173" in settings.cors_origins
