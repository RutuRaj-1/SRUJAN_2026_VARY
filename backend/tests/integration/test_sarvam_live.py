"""Live Sarvam AI STT/TTS round-trip integration test across all 7 supported locales."""

import base64
import os
from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.api.v1.sessions import get_session_service
from app.config import Settings, get_settings
from app.main import create_app
from app.repositories.base import BatchOperation, DocumentRepository, QueryOptions, TransactionSession
from app.security.boundary import AccessContext, authorize_collection_access
from app.services.session_service import GuestSessionService

get_settings.cache_clear()
_LIVE_SETTINGS = get_settings()


class _EphemeralSessionRepo(DocumentRepository):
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
        return {"id": doc_id, **raw} if raw is not None else None

    def update(
        self, collection: str, doc_id: str, updates: dict[str, Any], context: AccessContext
    ) -> dict[str, Any]:
        self.docs[collection][doc_id].update(updates)
        return {"id": doc_id, **self.docs[collection][doc_id]}

    def delete(self, collection: str, doc_id: str, context: AccessContext) -> bool:
        return self.docs.get(collection, {}).pop(doc_id, None) is not None

    def query(
        self, collection: str, context: AccessContext, options: QueryOptions | None = None
    ) -> list[dict[str, Any]]:
        return []

    def batch_write(self, operations: list[BatchOperation], context: AccessContext) -> int:
        return 0

    def run_transaction(self, fn: Any) -> Any:  # type: ignore[override]
        return fn(TransactionSession())


@pytest.mark.skipif(
    not _LIVE_SETTINGS.sarvam_configured or os.getenv("RUN_LIVE_SARVAM_TESTS") != "1",
    reason="Set SARVAM_API_KEY and RUN_LIVE_SARVAM_TESTS=1 to run live Sarvam API tests.",
)
def test_live_sarvam_tts_and_stt_across_all_seven_locales() -> None:
    app = create_app(_LIVE_SETTINGS)
    sess_svc = GuestSessionService(_EphemeralSessionRepo())
    app.dependency_overrides[get_session_service] = lambda: sess_svc
    client = TestClient(app)

    prompts = {
        "mr-IN": "नमस्कार, जनसेतू एआय मध्ये आपले स्वागत आहे.",
        "hi-IN": "नमस्ते, जनसेतु एआई में आपका स्वागत है।",
        "en-IN": "Welcome to JANSETU AI.",
        "bn-IN": "নমস্কার, জনসেতু এআই-তে আপনাকে স্বাগতম।",
        "te-IN": "నమస్కారం, జనసేతు ఏఐకి స్వాగతం.",
        "ta-IN": "வணக்கம், ஜனசேது ஏஐக்கு வரவேற்கிறோம்.",
        "gu-IN": "નમસ્તે, જનસેતુ એઆઈમાં આપનું સ્વાગત છે.",
    }

    for locale, sample_text in prompts.items():
        sess = client.post(
            "/api/v1/sessions",
            json={"locale": locale, "voice_output_enabled": True, "consent_accepted": True},
        ).json()
        sid = sess["session"]["id"]
        token = sess["guest_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Session-Id": sid}

        tts_resp = client.post(
            "/api/v1/speech/synthesize",
            headers=headers,
            json={"text": sample_text},
        )
        assert tts_resp.status_code == 200, f"TTS failed for {locale}: {tts_resp.text}"
        tts_data = tts_resp.json()
        assert tts_data["language_code"] == locale
        assert tts_data["persisted_audio"] is False

        wav_bytes = base64.b64decode(tts_data["audio_base64"])
        assert len(wav_bytes) > 1000

        stt_resp = client.post(
            "/api/v1/speech/transcribe",
            headers=headers,
            files={"file": ("roundtrip.wav", wav_bytes, "audio/wav")},
        )
        assert stt_resp.status_code == 200, f"STT failed for {locale}: {stt_resp.text}"
        stt_data = stt_resp.json()
        assert stt_data["language_code"] == locale
        assert len(stt_data["transcript"]) > 0
        assert stt_data["persisted_recording"] is False
