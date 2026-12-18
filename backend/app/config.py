"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Runtime settings for JANSETU AI backend."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "JANSETU AI"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: str = "INFO"
    demo_mode: bool = True

    default_locale: str = "mr-IN"
    supported_locales: tuple[str, ...] = ("mr-IN", "hi-IN", "en-IN")
    voice_enabled: bool = True
    ocr_enabled: bool = False

    frontend_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Firebase / Cloud Firestore (never expose credentials to clients)
    firebase_project_id: str | None = None
    google_application_credentials: str | None = None
    firestore_emulator_host: str | None = None

    # AI provider config (server-only; reserved for subsequent prompts)
    llm_provider: str = "sarvam"
    sarvam_api_key: SecretStr | None = None
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_chat_model: str = "sarvam-105b"
    gemini_api_key: SecretStr | None = None

    @property
    def cors_origins(self) -> list[str]:
        """Parse comma-separated allowed CORS origins."""
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    @property
    def firestore_configured(self) -> bool:
        """Return whether Firebase project or emulator configuration is present."""
        return bool(self.firebase_project_id or self.firestore_emulator_host)

    @property
    def sarvam_configured(self) -> bool:
        """Return whether a Sarvam API key is configured without exposing it."""
        return bool(self.sarvam_api_key and self.sarvam_api_key.get_secret_value().strip())

    @property
    def gemini_configured(self) -> bool:
        """Return whether a Gemini API key is configured without exposing it."""
        return bool(self.gemini_api_key and self.gemini_api_key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
