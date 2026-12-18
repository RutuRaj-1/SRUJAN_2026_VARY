"""Authenticated multilingual STT & TTS endpoints backed by Sarvam AI."""

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
    status,
)

from app.api.v1.sessions import _extract_guest_token, _raise_http_for_error, get_session_service
from app.config import Settings, get_settings
from app.schemas.enums import SupportedLocale
from app.schemas.speech import (
    MAX_AUDIO_UPLOAD_BYTES,
    SynthesizeRequest,
    SynthesizeResponse,
    TranscribeResponse,
)
from app.services.rate_limit import RateLimitExceededError, SessionRateLimiter
from app.services.session_service import GuestSessionService
from app.services.speech import (
    AudioTooLargeError,
    SarvamSpeechService,
    SpeechNotConfiguredError,
    SpeechQuotaError,
    SpeechTimeoutError,
    SpeechUpstreamError,
    UnsupportedAudioFormatError,
)

router = APIRouter()


def get_speech_service(settings: Settings = Depends(get_settings)) -> SarvamSpeechService:
    """Resolve server-side SarvamSpeechService using env-configured credentials."""
    return SarvamSpeechService(settings)


def get_speech_rate_limiter(request: Request) -> SessionRateLimiter:
    """Resolve app-scoped per-session speech rate limiter."""
    limiter = getattr(request.app.state, "speech_rate_limiter", None)
    if limiter is None:
        limiter = SessionRateLimiter()
        request.app.state.speech_rate_limiter = limiter
    return limiter


def _raise_for_speech_error(exc: Exception) -> None:
    if isinstance(exc, RateLimitExceededError):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    if isinstance(exc, UnsupportedAudioFormatError):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        ) from exc
    if isinstance(exc, AudioTooLargeError):
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    if isinstance(exc, SpeechNotConfiguredError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    if isinstance(exc, SpeechQuotaError):
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if isinstance(exc, SpeechTimeoutError):
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    if isinstance(exc, SpeechUpstreamError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    raise exc


@router.post(
    "/speech/transcribe",
    response_model=TranscribeResponse,
    summary="Transcribe ephemeral citizen audio in session locale",
)
async def transcribe_speech(
    file: UploadFile = File(...),
    session_id_form: str | None = Form(default=None, alias="session_id"),
    language_code: SupportedLocale | None = Form(default=None),
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    speech_service: SarvamSpeechService = Depends(get_speech_service),
    rate_limiter: SessionRateLimiter = Depends(get_speech_rate_limiter),
) -> TranscribeResponse:
    """Verify session ownership, enforce rate limit, and transcribe ephemeral audio via Sarvam STT."""
    resolved_session_id = (x_session_id or session_id_form or "").strip()
    if not resolved_session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session identifier header or form field is required.",
        )

    try:
        verified_session = session_service.get_verified_session(resolved_session_id, guest_token)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise

    target_locale: SupportedLocale = language_code or verified_session.locale

    try:
        rate_limiter.check_and_record(verified_session.id)
        audio_bytes = await file.read(MAX_AUDIO_UPLOAD_BYTES + 1)
        return await speech_service.transcribe(
            audio_bytes=audio_bytes,
            filename=file.filename,
            content_type=file.content_type,
            language_code=target_locale,
        )
    except Exception as exc:  # noqa: BLE001
        _raise_for_speech_error(exc)
        raise
    finally:
        await file.close()


@router.post(
    "/speech/synthesize",
    response_model=SynthesizeResponse,
    summary="Synthesize localized spoken response via Sarvam TTS",
)
async def synthesize_speech(
    payload: SynthesizeRequest,
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    guest_token: str = Depends(_extract_guest_token),
    session_service: GuestSessionService = Depends(get_session_service),
    speech_service: SarvamSpeechService = Depends(get_speech_service),
    rate_limiter: SessionRateLimiter = Depends(get_speech_rate_limiter),
) -> SynthesizeResponse:
    """Verify session ownership, enforce rate limit, and generate speech via Sarvam TTS."""
    resolved_session_id = (x_session_id or "").strip()
    if not resolved_session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Session-Id header is required.",
        )

    try:
        verified_session = session_service.get_verified_session(resolved_session_id, guest_token)
    except Exception as exc:  # noqa: BLE001
        _raise_http_for_error(exc)
        raise

    target_locale: SupportedLocale = payload.language_code or verified_session.locale

    try:
        rate_limiter.check_and_record(verified_session.id)
        return await speech_service.synthesize(
            text=payload.text,
            language_code=target_locale,
            pace=payload.pace,
        )
    except Exception as exc:  # noqa: BLE001
        _raise_for_speech_error(exc)
        raise
