"""Pydantic schemas for multilingual Sarvam AI STT and TTS endpoints."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.enums import SupportedLocale

MAX_TTS_CHARS = 2500
MAX_AUDIO_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MiB (covers 10-30s push-to-talk clips)


class TranscribeResponse(BaseModel):
    """Sanitized transcription result without retaining raw recordings."""

    model_config = ConfigDict(extra="forbid")

    transcript: str
    language_code: SupportedLocale
    model: str
    provider: str = "sarvam"
    request_id: str | None = None
    persisted_recording: bool = False


class SynthesizeRequest(BaseModel):
    """Request payload for text-to-speech synthesis."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_TTS_CHARS)
    language_code: SupportedLocale | None = None
    pace: float = Field(default=1.0, ge=0.5, le=2.0)

    @field_validator("text")
    @classmethod
    def _strip_and_require_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Text for speech synthesis cannot be blank.")
        return cleaned


class SynthesizeResponse(BaseModel):
    """Synthesized speech audio payload encoded as base64 WAV."""

    model_config = ConfigDict(extra="forbid")

    audio_base64: str = Field(min_length=1)
    mime_type: str = "audio/wav"
    language_code: SupportedLocale
    model: str
    speaker: str
    provider: str = "sarvam"
    request_id: str | None = None
    persisted_audio: bool = False
