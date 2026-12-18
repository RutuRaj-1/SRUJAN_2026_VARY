"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import SecretStr, field_validator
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
    demo_mode: bool = False

    default_locale: str = "mr-IN"
    supported_locales: tuple[str, ...] = (
        "mr-IN",
        "hi-IN",
        "en-IN",
        "bn-IN",
        "te-IN",
        "ta-IN",
        "gu-IN",
    )
    voice_enabled: bool = True
    ocr_enabled: bool = False
    max_document_upload_bytes: int = 5 * 1024 * 1024

    frontend_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Firebase / Cloud Firestore (never expose credentials to clients)
    firebase_project_id: str | None = None
    google_application_credentials: str | None = None
    firestore_emulator_host: str | None = None

    @field_validator(
        "firebase_project_id",
        "google_application_credentials",
        "firestore_emulator_host",
        mode="before",
    )
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        """Normalize empty environment strings to None."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    # AI provider config (server-only; reserved for subsequent prompts)
    llm_provider: str = "sarvam"
    sarvam_api_key: SecretStr | None = None
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_chat_model: str = "sarvam-105b"
    gemini_api_key: SecretStr | None = None
    gemini_chat_model: str = "gemini-2.5-flash"

    def validate_production_cors(self) -> None:
        """Enforce explicit HTTPS CORS origins in production without wildcard openness."""
        if self.app_env.strip().lower() == "production":
            origins = self.cors_origins
            if not origins:
                raise ValueError("FRONTEND_ORIGINS must specify explicit HTTPS origins in production.")
            for origin in origins:
                if origin == "*" or not origin.startswith("https://"):
                    raise ValueError(
                        f"Production FRONTEND_ORIGINS requires explicit HTTPS origins (invalid: '{origin}')."
                    )

    @property
    def cors_origins(self) -> list[str]:
        """Parse comma-separated allowed CORS origins."""
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    @property
    def firestore_configured(self) -> bool:
        """Return whether Firebase project, credential file, or emulator configuration is present."""
        return bool(
            self.firebase_project_id
            or self.google_application_credentials
            or self.firestore_emulator_host
        )

    @property
    def resolved_credentials_path(self) -> Path | None:
        """Resolve GOOGLE_APPLICATION_CREDENTIALS relative to CWD or repo root without exposing it."""
        if not self.google_application_credentials:
            return None
        candidate = Path(self.google_application_credentials)
        if candidate.is_file() or candidate.is_absolute():
            return candidate
        root_relative = ROOT_ENV_PATH.parent / candidate
        return root_relative if root_relative.is_file() else candidate

    @property
    def firestore_auth_mode(self) -> Literal["none", "emulator", "service_account", "adc"]:
        """Return non-secret Firestore authentication mode."""
        if self.firestore_emulator_host:
            return "emulator"
        if self.google_application_credentials:
            return "service_account"
        if self.firebase_project_id:
            return "adc"
        return "none"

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
