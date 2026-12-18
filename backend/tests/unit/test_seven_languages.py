"""Cross-service unit & endpoint tests covering all seven supported JANSETU AI locales."""

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.api.v1 import (
    application as app_api,
    conversation as conv_api,
    discovery as disc_api,
    documents as docs_api,
    eligibility as elig_api,
    plans as plans_api,
    schemes as schemes_api,
    sessions as sessions_api,
)
from app.config import Settings
from app.main import create_app
from app.schemas.enums import ALL_LOCALES, SupportedLocale
from app.security.boundary import AccessContext
from app.services.application_readiness import ApplicationReadinessService
from app.services.dependency_graph import DependencyResolutionService
from app.services.document_checks import DocumentReadinessService
from app.services.eligibility import EligibilityEvaluationService
from app.services.llm import LLMReasoningService, extract_intent_deterministic
from app.services.orchestrator import ConversationalOrchestratorService
from app.services.planner import ApplicationPlannerService
from app.services.rate_limit import SessionRateLimiter
from app.services.retrieval import CatalogueRetrievalService
from app.services.scheme_details import SchemeDetailsService
from app.services.session_service import GuestSessionService
from app.services.shortlist import SchemeShortlistService
from app.services.speech import select_compatible_speaker
from tests.unit.test_planner import _IsolatedPlannerRepo, _seed_planner_catalogue


def _build_full_test_client(repo: _IsolatedPlannerRepo) -> TestClient:
    settings = Settings(_env_file=None, app_env="test")
    app = create_app(settings)
    limiter = SessionRateLimiter(max_requests=500, window_seconds=60)
    llm = LLMReasoningService(settings)

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[disc_api.get_llm_service] = lambda: llm
    app.dependency_overrides[disc_api.get_retrieval_service] = lambda: CatalogueRetrievalService(
        repo
    )
    app.dependency_overrides[disc_api.get_discovery_rate_limiter] = lambda: limiter
    app.dependency_overrides[elig_api.get_eligibility_service] = (
        lambda: EligibilityEvaluationService(repo)
    )
    app.dependency_overrides[elig_api.get_eligibility_rate_limiter] = lambda: limiter
    app.dependency_overrides[schemes_api.get_shortlist_service] = lambda: SchemeShortlistService(
        repo
    )
    app.dependency_overrides[schemes_api.get_scheme_details_service] = (
        lambda: SchemeDetailsService(repo)
    )
    app.dependency_overrides[docs_api.get_document_readiness_service] = (
        lambda: DocumentReadinessService(repo, settings)
    )
    app.dependency_overrides[docs_api.get_dependency_resolution_service] = (
        lambda: DependencyResolutionService(repo, settings)
    )
    app.dependency_overrides[plans_api.get_planner_service] = lambda: ApplicationPlannerService(
        repo, settings
    )
    app.dependency_overrides[conv_api.get_orchestrator_service] = (
        lambda: ConversationalOrchestratorService(repo, settings, llm_service=llm)
    )
    app.dependency_overrides[app_api.get_application_readiness_service] = (
        lambda: ApplicationReadinessService(repo, settings)
    )

    return TestClient(app)


def test_all_seven_locales_registered_and_compatible_tts_speakers() -> None:
    expected: tuple[SupportedLocale, ...] = (
        "mr-IN",
        "hi-IN",
        "en-IN",
        "bn-IN",
        "te-IN",
        "ta-IN",
        "gu-IN",
    )
    assert ALL_LOCALES == expected
    settings = Settings(_env_file=None)
    assert settings.supported_locales == expected

    for loc in expected:
        v2_spk = select_compatible_speaker("bulbul:v2", loc)
        v3_spk = select_compatible_speaker("bulbul:v3", loc)
        assert isinstance(v2_spk, str) and len(v2_spk) > 0
        assert v3_spk == "shubh"


def test_multilingual_deterministic_intent_and_unconfirmed_inferred_facts() -> None:
    cases: dict[SupportedLocale, tuple[str, str]] = {
        "en-IN": ("I am a student from Maharashtra needing tuition scholarship", "education"),
        "hi-IN": ("मैं महाराष्ट्र का छात्र हूँ, मुझे छात्रवृत्ति योजना चाहिए", "education"),
        "mr-IN": ("मला ज्येष्ठ नागरिक पेन्शन योजना हवी आहे वय 68", "social_welfare"),
        "bn-IN": ("আমি মহারাষ্ট্রের প্রবীণ নাগরিক পেনশন প্রকল্প চাই বয়স 67", "social_welfare"),
        "te-IN": ("నేను మహారాష్ట్ర విద్యార్థిని, నాకు స్కాలర్‌షిప్ కావాలి", "education"),
        "ta-IN": ("நான் மகாராஷ்டிரா மாணவன், எனக்கு கல்வி உதவித்தொகை வேண்டும்", "education"),
        "gu-IN": ("હું મહારાષ્ટ્રનો વિદ્યાર્થી છું, મને શિષ્યવૃત્તિ યોજના જોઈએ છે", "education"),
    }

    for loc, (query, expected_domain) in cases.items():
        intent = extract_intent_deterministic(query=query, locale=loc)
        assert intent.detected_language == loc
        assert intent.primary_domain == expected_domain
        assert all(fact.confirmed is False for fact in intent.inferred_facts)
        assert all(fact.needs_explicit_confirmation is True for fact in intent.inferred_facts)


def test_switching_across_all_seven_locales_preserves_facts_and_renders_every_stage() -> None:
    repo = _IsolatedPlannerRepo()
    _seed_planner_catalogue(repo)
    client = _build_full_test_client(repo)

    # Create session in Marathi and confirm annual_income_inr fact
    create_resp = client.post(
        "/api/v1/sessions",
        json={"locale": "mr-IN", "voice_output_enabled": True, "consent_accepted": True},
    )
    assert create_resp.status_code == 201
    sid = create_resp.json()["session"]["id"]
    token = create_resp.json()["guest_token"]
    headers = {"Authorization": f"Bearer {token}", "X-Session-Id": sid}

    # Add confirmed fact using canonical FactDoc fields via system context
    sys_ctx = AccessContext(actor_role="system")
    now_iso = datetime.now(timezone.utc).isoformat()
    repo.create(
        "facts",
        f"{sid}__annual_income_inr",
        {
            "session_id": sid,
            "fact_key": "annual_income_inr",
            "value": 450000,
            "value_type": "integer",
            "provenance": "user_mcq",
            "confirmed": True,
            "confirmed_at": now_iso,
            "updated_at": now_iso,
        },
        sys_ctx,
    )

    discovery_queries: dict[SupportedLocale, str] = {
        "mr-IN": "महाविद्यालयीन शिक्षण शुल्क योजना",
        "hi-IN": "छात्रवृत्ति शुल्क योजना",
        "en-IN": "Rajarshi Shahu scholarship tuition fee",
        "bn-IN": "বৃত্তি এবং টিউশন ফি যোজনা",
        "te-IN": "విద్యార్థి స్కాలర్‌షిప్ ట్యూషన్ ఫీజు",
        "ta-IN": "மாணவர் கல்வி உதவித்தொகை",
        "gu-IN": "શિષ્યવૃત્તિ અને ટ્યુશન ફી યોજના",
    }

    for loc in ALL_LOCALES:
        patch_resp = client.patch(
            f"/api/v1/sessions/{sid}",
            headers=headers,
            json={"locale": loc},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["locale"] == loc
        assert repo.docs["facts"][f"{sid}__annual_income_inr"]["confirmed"] is True
        assert repo.docs["facts"][f"{sid}__annual_income_inr"]["value"] == 450000

        # Stage 1: Discovery
        search_resp = client.post(
            "/api/v1/discovery/search",
            headers=headers,
            json={"query": discovery_queries[loc], "domain_hint": "education"},
        )
        assert search_resp.status_code == 200
        search_data = search_resp.json()
        assert len(search_data["candidates"]) == 1
        assert search_data["candidates"][0]["scheme_id"] == "sch_shahu"

        # Stage 2: Eligibility evaluation -> PASS cleanly regardless of language
        eval_resp = client.post(
            "/api/v1/eligibility/evaluate",
            headers=headers,
            json={"scheme_ids": ["sch_shahu"]},
        )
        assert eval_resp.status_code == 200
        assert eval_resp.json()["assessments"][0]["overall_status"] == "PASS"

        # Stage 3: Shortlist + Details + Select
        shortlist_resp = client.get("/api/v1/schemes/shortlist", headers=headers)
        assert shortlist_resp.status_code == 200
        assert shortlist_resp.json()["counts"]["eligible"] == 1
        assert len(shortlist_resp.json()["voice_summary_text"]) > 5

        details_resp = client.get("/api/v1/schemes/sch_shahu/details", headers=headers)
        assert details_resp.status_code == 200
        details_data = details_resp.json()
        assert details_data["benefit_summary"]["amount_inr"] == 25000.0
        assert details_data["source_references"][0]["url"] == "https://mahadbt.maharashtra.gov.in/"
        assert len(details_data["spoken_explanation"]) > 5

        sel_resp = client.post(
            "/api/v1/schemes/select",
            headers=headers,
            json={"scheme_id": "sch_shahu", "scheme_version_id": "sch_shahu__v1"},
        )
        assert sel_resp.status_code == 200

        # Stage 5: Documents & Dependency Graph
        doc_resp = client.get("/api/v1/documents/requirements", headers=headers)
        assert doc_resp.status_code == 200
        assert len(doc_resp.json()["voice_summary_text"]) > 5

        dep_resp = client.get("/api/v1/documents/resolution", headers=headers)
        assert dep_resp.status_code == 200
        assert len(dep_resp.json()["voice_summary_text"]) > 5

        # Stage 4: Application Plan
        plan_resp = client.post(
            "/api/v1/plans/generate",
            headers={**headers, "Idempotency-Key": f"idem_7lang_{loc}"},
            json={"locale": loc},
        )
        assert plan_resp.status_code == 200
        assert len(plan_resp.json()["voice_summary_text"]) > 5

        # Copilot conversation
        conv_resp = client.post(
            "/api/v1/conversation/message",
            headers=headers,
            json={"message": discovery_queries[loc], "stage": "document_resolution"},
        )
        assert conv_resp.status_code == 200
        assert len(conv_resp.json()["reply_text"]) > 5

        # Stage 6 & 7: Readiness & Follow-up
        ready_resp = client.get("/api/v1/application/readiness", headers=headers)
        assert ready_resp.status_code == 200
        assert len(ready_resp.json()["voice_summary_text"]) > 5
