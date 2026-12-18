"""Server-side Sarvam AI speech-to-text and text-to-speech service."""

import base64
import binascii
from pathlib import Path
from typing import Any
import httpx

from app.config import Settings
from app.schemas.enums import SupportedLocale
from app.schemas.speech import (
    MAX_AUDIO_UPLOAD_BYTES,
    SynthesizeResponse,
    TranscribeResponse,
)

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"

ALLOWED_AUDIO_CONTENT_TYPES = frozenset(
    {
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/mpeg",
        "audio/mp3",
        "audio/webm",
        "audio/ogg",
        "audio/opus",
        "audio/aac",
        "audio/flac",
        "audio/mp4",
        "audio/m4a",
        "audio/x-m4a",
    }
)

ALLOWED_AUDIO_EXTENSIONS = frozenset(
    {".wav", ".mp3", ".webm", ".ogg", ".opus", ".aac", ".flac", ".m4a", ".mp4"}
)

DEFAULT_REQUEST_TIMEOUT = httpx.Timeout(25.0, connect=5.0)


class SpeechServiceError(Exception):
    """Base error for speech integration failures."""


class SpeechNotConfiguredError(SpeechServiceError):
    """Raised when SARVAM_API_KEY is missing or voice is disabled."""


class UnsupportedAudioFormatError(SpeechServiceError):
    """Raised when uploaded audio is empty or uses an unsupported MIME/extension."""


class AudioTooLargeError(SpeechServiceError):
    """Raised when uploaded audio exceeds MAX_AUDIO_UPLOAD_BYTES."""


class SpeechTimeoutError(SpeechServiceError):
    """Raised when Sarvam AI times out."""


class SpeechQuotaError(SpeechServiceError):
    """Raised on upstream 402 insufficient credits or 429 rate-limit responses."""

    def __init__(self, message: str, status_code: int = 429) -> None:
        super().__init__(message)
        self.status_code = status_code


class SpeechUpstreamError(SpeechServiceError):
    """Raised when Sarvam AI returns an unexpected status or malformed payload."""


def normalize_content_type(content_type: str | None) -> str:
    """Strip codec parameters (e.g. ';codecs=opus') and lowercase."""
    if not content_type:
        return ""
    return content_type.split(";", 1)[0].strip().lower()


def validate_audio_upload(
    audio_bytes: bytes,
    filename: str | None,
    content_type: str | None,
    max_bytes: int = MAX_AUDIO_UPLOAD_BYTES,
) -> tuple[str, str]:
    """Validate audio buffer size, filename extension, and MIME type in memory."""
    if not audio_bytes:
        raise UnsupportedAudioFormatError("Uploaded audio clip is empty.")
    if len(audio_bytes) > max_bytes:
        raise AudioTooLargeError(
            f"Audio clip exceeds the maximum allowed limit of {max_bytes // (1024 * 1024)} MiB."
        )

    base_mime = normalize_content_type(content_type)
    ext = Path(filename or "recording.webm").suffix.lower()

    if base_mime and base_mime not in ALLOWED_AUDIO_CONTENT_TYPES:
        raise UnsupportedAudioFormatError(f"Unsupported audio MIME type '{base_mime}'.")
    if ext and ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise UnsupportedAudioFormatError(f"Unsupported audio file extension '{ext}'.")
    if not base_mime and not ext:
        raise UnsupportedAudioFormatError("Missing audio format metadata.")

    resolved_mime = base_mime or "audio/webm"
    safe_name = f"clip{ext or '.webm'}"
    return safe_name, resolved_mime


def select_compatible_speaker(tts_model: str, locale: SupportedLocale) -> str:
    """Select a documented Sarvam speaker compatible with the configured Bulbul model across all 7 locales."""
    model_lower = tts_model.strip().lower()
    if model_lower.startswith("bulbul:v3"):
        return "shubh"
    if locale == "hi-IN":
        return "kavya_hi_conversational"
    if locale == "bn-IN":
        return "roopa_bn_conversational"
    return "simran_en_customer"


class SarvamSpeechService:
    """In-memory, ephemeral Sarvam AI STT/TTS client keeping API keys strictly server-side."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._injected_client = client

    def _require_api_key(self) -> str:
        if not self._settings.voice_enabled:
            raise SpeechNotConfiguredError("Voice features are disabled in runtime configuration.")
        if not self._settings.sarvam_configured or self._settings.sarvam_api_key is None:
            raise SpeechNotConfiguredError(
                "Sarvam speech credentials are not configured. Continue using text input."
            )
        return self._settings.sarvam_api_key.get_secret_value().strip()

    @staticmethod
    def _handle_upstream_status(response: httpx.Response, operation: str) -> None:
        if response.status_code == 200:
            return
        if response.status_code == 402:
            raise SpeechQuotaError(
                "Speech provider quota or credits are exhausted. Please continue using text.",
                status_code=402,
            )
        if response.status_code == 429:
            raise SpeechQuotaError(
                "Speech provider rate limit reached. Please retry shortly or type instead.",
                status_code=429,
            )
        if response.status_code in (401, 403):
            raise SpeechUpstreamError(
                f"Sarvam AI authentication failed during {operation}."
            )
        raise SpeechUpstreamError(
            f"Sarvam AI {operation} failed with status {response.status_code}."
        )

    async def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str | None,
        content_type: str | None,
        language_code: SupportedLocale,
    ) -> TranscribeResponse:
        """Transcribe short ephemeral audio in memory via Sarvam STT without storing audio."""
        api_key = self._require_api_key()
        safe_name, resolved_mime = validate_audio_upload(audio_bytes, filename, content_type)
        model = self._settings.sarvam_stt_model

        headers = {"api-subscription-key": api_key}
        files = {"file": (safe_name, audio_bytes, resolved_mime)}
        form_data = {
            "model": model,
            "mode": "transcribe",
            "language_code": language_code,
        }

        response = await self._post(
            SARVAM_STT_URL,
            headers=headers,
            files=files,
            data=form_data,
            operation="speech-to-text",
        )
        self._handle_upstream_status(response, "speech-to-text")

        try:
            payload: dict[str, Any] = response.json()
        except ValueError as exc:
            raise SpeechUpstreamError("Invalid JSON received from Sarvam STT.") from exc

        transcript = payload.get("transcript")
        if not isinstance(transcript, str):
            raise SpeechUpstreamError("Sarvam STT response missing 'transcript' string.")

        return TranscribeResponse(
            transcript=transcript.strip(),
            language_code=language_code,
            model=model,
            request_id=payload.get("request_id") if isinstance(payload.get("request_id"), str) else None,
            persisted_recording=False,
        )

    async def synthesize(
        self,
        *,
        text: str,
        language_code: SupportedLocale,
        pace: float = 1.0,
    ) -> SynthesizeResponse:
        """Synthesize spoken audio via Sarvam TTS in memory without retaining text/audio."""
        api_key = self._require_api_key()
        model = self._settings.sarvam_tts_model
        speaker = select_compatible_speaker(model, language_code)

        headers = {
            "api-subscription-key": api_key,
            "Content-Type": "application/json",
        }
        body = {
            "text": text,
            "target_language_code": language_code,
            "model": model,
            "speaker": speaker,
            "pace": pace,
        }

        response = await self._post(
            SARVAM_TTS_URL,
            headers=headers,
            json=body,
            operation="text-to-speech",
        )
        self._handle_upstream_status(response, "text-to-speech")

        try:
            payload: dict[str, Any] = response.json()
        except ValueError as exc:
            raise SpeechUpstreamError("Invalid JSON received from Sarvam TTS.") from exc

        audios = payload.get("audios")
        if not isinstance(audios, list) or not audios or not isinstance(audios[0], str) or not audios[0]:
            raise SpeechUpstreamError("Sarvam TTS response missing base64 audio payload.")

        audio_b64 = audios[0]
        try:
            base64.b64decode(audio_b64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise SpeechUpstreamError("Sarvam TTS returned malformed base64 audio.") from exc

        return SynthesizeResponse(
            audio_base64=audio_b64,
            mime_type="audio/wav",
            language_code=language_code,
            model=model,
            speaker=speaker,
            request_id=payload.get("request_id") if isinstance(payload.get("request_id"), str) else None,
            persisted_audio=False,
        )

    async def _post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        operation: str,
        files: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> httpx.Response:
        try:
            if self._injected_client is not None:
                return await self._injected_client.post(
                    url,
                    headers=headers,
                    files=files,
                    data=data,
                    json=json,
                    timeout=DEFAULT_REQUEST_TIMEOUT,
                )
            transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=2)
            async with httpx.AsyncClient(
                timeout=DEFAULT_REQUEST_TIMEOUT,
                transport=transport,
            ) as client:
                for attempt in range(2):
                    try:
                        return await client.post(
                            url,
                            headers=headers,
                            files=files,
                            data=data,
                            json=json,
                        )
                    except httpx.ConnectTimeout:
                        if attempt == 1:
                            raise
        except httpx.TimeoutException as exc:
            raise SpeechTimeoutError(
                f"Sarvam AI {operation} request timed out. Please try again or type instead."
            ) from exc
        except httpx.HTTPError as exc:
            raise SpeechUpstreamError(
                f"Network error contacting Sarvam AI during {operation}."
            ) from exc
