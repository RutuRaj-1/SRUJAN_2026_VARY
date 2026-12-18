"""Unit tests for Sarvam AI STT/TTS endpoints, auth, validation, rate limits, and errors."""

import base64
from typing import Any

from fastapi.testclient import TestClient
import httpx
from pydantic import SecretStr

from app.api.v1.sessions import get_session_service
from app.api.v1.speech import get_speech_rate_limiter, get_speech_service
from app.config import Settings
from app.exceptions import DocumentNotFoundError
from app.main import create_app
from app.repositories.base import BatchOperation, DocumentRepository, QueryOptions, TransactionSession
from app.schemas.speech import MAX_AUDIO_UPLOAD_BYTES
from app.security.boundary import AccessContext, authorize_collection_access
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService
from app.services.speech import SarvamSpeechService


class _MemorySessionRepo(DocumentRepository):
    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {"sessions": {}, "facts": {}}

    def create(
        self, collection: str, doc_id: str, data: dict[str, Any], context: AccessContext
    ) -> dict[str, Any]:
        authorize_collection_access(
            context,
            collection,
            "write",
            record_session_id=doc_id if collection == "sessions" else data.get("session_id"),
        )
        self.docs.setdefault(collection, {})[doc_id] = dict(data)
        return {"id": doc_id, **self.docs[collection][doc_id]}

    def get(
        self, collection: str, doc_id: str, context: AccessContext
    ) -> dict[str, Any] | None:
        authorize_collection_access(context, collection, "read")
        raw = self.docs.get(collection, {}).get(doc_id)
        if raw is None:
            return None
        authorize_collection_access(
            context,
            collection,
            "read",
            record_session_id=doc_id if collection == "sessions" else raw.get("session_id"),
        )
        return {"id": doc_id, **raw}

    def update(
        self, collection: str, doc_id: str, updates: dict[str, Any], context: AccessContext
    ) -> dict[str, Any]:
        if doc_id not in self.docs.get(collection, {}):
            raise DocumentNotFoundError("not found")
        self.docs[collection][doc_id].update(updates)
        return {"id": doc_id, **self.docs[collection][doc_id]}

    def delete(self, collection: str, doc_id: str, context: AccessContext) -> bool:
        return self.docs.get(collection, {}).pop(doc_id, None) is not None

    def query(
        self, collection: str, context: AccessContext, options: QueryOptions | None = None
    ) -> list[dict[str, Any]]:
        authorize_collection_access(context, collection, "read")
        return []

    def batch_write(self, operations: list[BatchOperation], context: AccessContext) -> int:
        return 0

    def run_transaction(self, fn: Any) -> Any:  # type: ignore[override]
        return fn(TransactionSession())


def _build_test_client(
    handler: Any,
    *,
    api_key: str | None = "test-sarvam-key",
    rate_limit: int = 20,
) -> tuple[TestClient, str, str, str]:
    repo = _MemorySessionRepo()
    sess_svc = GuestSessionService(repo)
    transport = httpx.MockTransport(handler)
    async_client = httpx.AsyncClient(transport=transport)
    settings = Settings(
        app_env="test",
        sarvam_api_key=SecretStr(api_key) if api_key else None,
        sarvam_stt_model="saaras:v4",
        sarvam_tts_model="bulbul:v4-flash",
    )
    speech_svc = SarvamSpeechService(settings, client=async_client)
    limiter = SessionRateLimiter(max_requests=rate_limit, window_seconds=60.0)

    app = create_app(settings)
    app.dependency_overrides[get_session_service] = lambda: sess_svc
    app.dependency_overrides[get_speech_service] = lambda: speech_svc
    app.dependency_overrides[get_speech_rate_limiter] = lambda: limiter

    client = TestClient(app)
    s1 = client.post(
        "/api/v1/sessions",
        json={"locale": "mr-IN", "voice_output_enabled": True, "consent_accepted": True},
    ).json()
    s2 = client.post(
        "/api/v1/sessions",
        json={"locale": "hi-IN", "voice_output_enabled": True, "consent_accepted": True},
    ).json()
    return client, s1["session"]["id"], s1["guest_token"], s2["guest_token"]


def test_mocked_transcribe_and_synthesize_honor_session_locale_and_ephemeral_flag() -> None:
    captured_requests: list[httpx.Request] = []
    sample_wav = base64.b64encode(b"RIFF\x00\x00\x00\x00WAVEfmt ").decode("ascii")

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        assert request.headers.get("api-subscription-key") == "test-sarvam-key"
        if str(request.url).endswith("/speech-to-text"):
            return httpx.Response(
                200,
                json={"request_id": "stt_req_1", "transcript": "मला पेन्शन योजना हवी आहे"},
            )
        return httpx.Response(
            200,
            json={"request_id": "tts_req_1", "audios": [sample_wav]},
        )

    client, sid, token, wrong_token = _build_test_client(handler)

    # 1. Valid STT uses session locale (mr-IN) cleanly without persisting raw audio
    stt_resp = client.post(
        "/api/v1/speech/transcribe",
        headers={"Authorization": f"Bearer {token}", "X-Session-Id": sid},
        files={"file": ("voice.webm", b"webm-audio-bytes", "audio/webm;codecs=opus")},
    )
    assert stt_resp.status_code == 200
    stt_json = stt_resp.json()
    assert stt_json["transcript"] == "मला पेन्शन योजना हवी आहे"
    assert stt_json["language_code"] == "mr-IN"
    assert stt_json["persisted_recording"] is False
    assert "api-subscription-key" not in str(stt_json)

    # 2. Valid TTS uses session locale (mr-IN) cleanly
    tts_resp = client.post(
        "/api/v1/speech/synthesize",
        headers={"Authorization": f"Bearer {token}", "X-Session-Id": sid},
        json={"text": "तुम्ही श्रवण बाळ योजनेबद्दल विचारू शकता."},
    )
    assert tts_resp.status_code == 200
    tts_json = tts_resp.json()
    assert tts_json["audio_base64"] == sample_wav
    assert tts_json["language_code"] == "mr-IN"
    assert tts_json["persisted_audio"] is False

    # 3. Cross-session unauthorized request blocked (403)
    assert (
        client.post(
            "/api/v1/speech/synthesize",
            headers={"Authorization": f"Bearer {wrong_token}", "X-Session-Id": sid},
            json={"text": "Unauthorized probe"},
        ).status_code
        == 403
    )

    # 4. Unsupported MIME/extension rejected (415) & oversized clip rejected (413)
    assert (
        client.post(
            "/api/v1/speech/transcribe",
            headers={"Authorization": f"Bearer {token}", "X-Session-Id": sid},
            files={"file": ("notes.txt", b"not audio", "text/plain")},
        ).status_code
        == 415
    )
    assert (
        client.post(
            "/api/v1/speech/transcribe",
            headers={"Authorization": f"Bearer {token}", "X-Session-Id": sid},
            files={"file": ("big.wav", b"a" * (MAX_AUDIO_UPLOAD_BYTES + 10), "audio/wav")},
        ).status_code
        == 413
    )


def test_speech_missing_credentials_timeouts_upstream_errors_and_rate_limit() -> None:
    def ok_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"transcript": "ok"})

    # Missing SARVAM_API_KEY -> 503
    client_no_key, sid_nk, tok_nk, _ = _build_test_client(ok_handler, api_key=None)
    assert (
        client_no_key.post(
            "/api/v1/speech/synthesize",
            headers={"Authorization": f"Bearer {tok_nk}", "X-Session-Id": sid_nk},
            json={"text": "Hello"},
        ).status_code
        == 503
    )

    # Upstream timeout -> 504
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    client_to, sid_to, tok_to, _ = _build_test_client(timeout_handler)
    assert (
        client_to.post(
            "/api/v1/speech/transcribe",
            headers={"Authorization": f"Bearer {tok_to}", "X-Session-Id": sid_to},
            files={"file": ("clip.wav", b"wavbytes", "audio/wav")},
        ).status_code
        == 504
    )

    # Upstream network failure -> 502
    def net_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns fail", request=request)

    client_net, sid_net, tok_net, _ = _build_test_client(net_handler)
    assert (
        client_net.post(
            "/api/v1/speech/synthesize",
            headers={"Authorization": f"Bearer {tok_net}", "X-Session-Id": sid_net},
            json={"text": "Test network failure"},
        ).status_code
        == 502
    )

    # Per-session rate limiting -> 429 on 3rd call when limit=2
    client_rl, sid_rl, tok_rl, _ = _build_test_client(ok_handler, rate_limit=2)
    for _ in range(2):
        assert (
            client_rl.post(
                "/api/v1/speech/transcribe",
                headers={"Authorization": f"Bearer {tok_rl}", "X-Session-Id": sid_rl},
                files={"file": ("clip.wav", b"wavbytes", "audio/wav")},
            ).status_code
            == 200
        )
    limited = client_rl.post(
        "/api/v1/speech/transcribe",
        headers={"Authorization": f"Bearer {tok_rl}", "X-Session-Id": sid_rl},
        files={"file": ("clip.wav", b"wavbytes", "audio/wav")},
    )
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
