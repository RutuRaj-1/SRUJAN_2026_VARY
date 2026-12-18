"""Live Sarvam AI, Gemini AI, and Firestore Emulator integration tests for Prompt 13."""

from datetime import datetime, timezone
import os

from fastapi.testclient import TestClient
import pytest

from app.config import Settings, get_settings
from app.main import create_app
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.security.boundary import AccessContext
from app.services.llm import LLMReasoningService

get_settings.cache_clear()
_LIVE_SETTINGS = get_settings()


@pytest.mark.anyio
@pytest.mark.skipif(
    not (_LIVE_SETTINGS.sarvam_configured and _LIVE_SETTINGS.gemini_configured)
    or os.getenv("RUN_LIVE_AI_TESTS") != "1",
    reason="Set SARVAM_API_KEY, GEMINI_API_KEY, and RUN_LIVE_AI_TESTS=1 for live LLM tests.",
)
async def test_live_sarvam_and_gemini_multilingual_intent_extraction() -> None:
    sarvam_svc = LLMReasoningService(_LIVE_SETTINGS.model_copy(update={"llm_provider": "sarvam"}))
    mr_intent, mr_fallback = await sarvam_svc.extract_intent(
        query="मला महाराष्ट्रातील ज्येष्ठ नागरिक पेन्शन योजना हवी आहे",
        locale="mr-IN",
    )
    assert mr_fallback is False
    assert mr_intent.provider_used == "sarvam"
    assert mr_intent.primary_domain == "social_welfare"
    assert all(f.confirmed is False for f in mr_intent.inferred_facts)

    gemini_svc = LLMReasoningService(_LIVE_SETTINGS.model_copy(update={"llm_provider": "gemini"}))
    hi_intent, hi_fallback = await gemini_svc.extract_intent(
        query="मुझे महाराष्ट्र में छत पर सोलर सब्सिडी योजना की जानकारी चाहिए",
        locale="hi-IN",
    )
    assert hi_fallback is False
    assert hi_intent.provider_used == "gemini"
    assert hi_intent.primary_domain == "energy_ev"
    assert all(f.confirmed is False for f in hi_intent.inferred_facts)


@pytest.mark.anyio
@pytest.mark.skipif(
    not _LIVE_SETTINGS.sarvam_configured or os.getenv("RUN_LIVE_AI_TESTS") != "1",
    reason="Set SARVAM_API_KEY and RUN_LIVE_AI_TESTS=1 for live 7-language LLM tests.",
)
async def test_live_multilingual_intent_extraction_all_seven_locales() -> None:
    sarvam_svc = LLMReasoningService(_LIVE_SETTINGS.model_copy(update={"llm_provider": "sarvam"}))
    live_queries = {
        "en-IN": ("I am a senior citizen in Maharashtra seeking pension", "social_welfare"),
        "hi-IN": ("मुझे महाराष्ट्र में छात्रवृत्ति योजना चाहिए", "education"),
        "mr-IN": ("मला छतावरील सौर ऊर्जा अनुदान योजना हवी आहे", "energy_ev"),
        "bn-IN": ("আমি মহারাষ্ট্রের প্রবীণ নাগরিক পেনশন প্রকল্প চাই", "social_welfare"),
        "te-IN": ("నాకు మహారాష్ట్ర విద్యార్థి స్కాలర్‌షిప్ కావాలి", "education"),
        "ta-IN": ("எனக்கு மகாராஷ்டிரா முதியோர் ஓய்வூதியத் திட்டம் வேண்டும்", "social_welfare"),
        "gu-IN": ("મને મહારાષ્ટ્રમાં વિદ્યાર્થી શિષ્યવૃત્તિ યોજના જોઈએ છે", "education"),
    }
    for loc, (q, expected_domain) in live_queries.items():
        intent, fallback_used = await sarvam_svc.extract_intent(query=q, locale=loc)  # type: ignore[arg-type]
        assert intent.primary_domain == expected_domain or expected_domain in intent.candidate_domains
        assert intent.provider_used in ("sarvam", "gemini")
        assert fallback_used is False
        assert all(f.confirmed is False for f in intent.inferred_facts)


@pytest.mark.skipif(
    not os.getenv("FIRESTORE_EMULATOR_HOST") or os.getenv("RUN_LIVE_AI_TESTS") != "1",
    reason="Requires FIRESTORE_EMULATOR_HOST and RUN_LIVE_AI_TESTS=1.",
)
def test_discovery_endpoint_against_firestore_emulator_respects_review_gate() -> None:
    settings = _LIVE_SETTINGS.model_copy(
        update={
            "app_env": "test",
            "firebase_project_id": os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai"),
            "firestore_emulator_host": os.getenv("FIRESTORE_EMULATOR_HOST"),
        }
    )
    app = create_app(settings)
    client = TestClient(app)

    sess = client.post(
        "/api/v1/sessions",
        json={"locale": "en-IN", "consent_accepted": True},
    ).json()
    sid = sess["session"]["id"]
    tok = sess["guest_token"]
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # On unseeded emulator (0 reviewed schemes), endpoint returns empty_catalogue safely
    empty_res = client.post(
        "/api/v1/discovery/search",
        headers=headers,
        json={"query": "Maharashtra rooftop solar subsidy"},
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["catalogue_empty"] is True
    assert empty_res.json()["candidates"] == []

    # Seed one temporary reviewed scheme directly via privileged repository context, verify retrieval, then clean up
    mgr = FirestoreClientManager(settings)
    repo = FirestoreRepository(mgr)
    sys_ctx = AccessContext(actor_role="system", owner_id="test_runner")
    now_iso = datetime.now(timezone.utc).isoformat()
    created_docs = [
        ("source_versions", "src_emu_live__v1", {
            "source_id": "src_emu_live",
            "version": 1,
            "url": "https://pmsuryaghar.gov.in/",
            "publisher": "MNRE",
            "document_title": "PM Surya Ghar",
            "evidence_locator": "official",
            "checksum": "1234567890abcdef1234567890abcdef",
            "retrieved_at": now_iso,
            "reviewed_at": now_iso,
            "reviewer_id": "rev_test",
            "approval_state": "APPROVED",
            "is_synthetic": False,
        }),
        ("schemes", "emu_solar_test", {
            "canonical_slug": "emu-solar-test",
            "primary_domain_id": "energy_ev",
            "secondary_tags": ["solar", "rooftop"],
            "beneficiary_type": "household",
            "active_version_id": "emu_solar_test__v1",
            "is_synthetic": False,
        }),
        ("scheme_versions", "emu_solar_test__v1", {
            "scheme_id": "emu_solar_test",
            "revision": 1,
            "official_name": "PM Surya Ghar Muft Bijli Yojana",
            "aliases": {"en-IN": ["PM Surya Ghar"], "hi-IN": ["पीएम सूर्य घर"], "mr-IN": ["पीएम सूर्य घर"]},
            "jurisdiction": {"level": "central", "state_codes": [], "district_codes": []},
            "beneficiary_type": "household",
            "coverage_status": "WORKFLOW_READY",
            "coverage_level": "complete",
            "application_channel": "official_portal",
            "official_url": "https://pmsuryaghar.gov.in/",
            "benefit": {"benefit_type": "capital_subsidy", "amount_inr": 78000.0, "amount_description": {"en-IN": "Up to 78000"}, "recurring": False},
            "issuing_authority": "MNRE",
            "source_version_ids": ["src_emu_live__v1"],
            "published_at": now_iso,
            "is_immutable": True,
            "is_synthetic": False,
        }),
    ]
    try:
        for col, did, payload in created_docs:
            repo.create(col, did, payload, sys_ctx)

        found_res = client.post(
            "/api/v1/discovery/search",
            headers=headers,
            json={"query": "rooftop solar subsidy"},
        )
        assert found_res.status_code == 200
        payload = found_res.json()
        assert payload["catalogue_empty"] is False
        assert any(c["scheme_id"] == "emu_solar_test" for c in payload["candidates"])

        # Prompt 22 live orchestrator verification across Sarvam + Gemini over grounded Firestore state
        conv_res = client.post(
            "/api/v1/conversation/message",
            headers=headers,
            json={
                "message": "मला रूफटॉप सोलर सबसिडी योजनेबद्दल माहिती सांगा",
                "stage": "need_intake",
                "locale": "mr-IN",
            },
        )
        assert conv_res.status_code == 200
        conv_body = conv_res.json()
        assert conv_body["grounded"] is True
        assert conv_body["provider_used"] in ("sarvam", "gemini")
        if conv_body["provider_used"] == "sarvam":
            assert conv_body["fallback_used"] is False
        assert conv_body["reply_text"].strip()
        assert len(conv_body["source_references"]) >= 1
    finally:
        for col, did, _ in created_docs:
            repo.delete(col, did, sys_ctx)
        repo.delete("sessions", sid, sys_ctx)
        mgr.reset()
