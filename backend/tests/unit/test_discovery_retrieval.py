"""Unit tests for Prompt 13 LLM intent extraction, review-gated retrieval, and discovery API."""

from datetime import date, datetime, timedelta, timezone
import json
from typing import Any

from fastapi.testclient import TestClient
import httpx
from pydantic import SecretStr

from app.api.v1.discovery import (
    get_discovery_rate_limiter,
    get_llm_service,
    get_retrieval_service,
)
from app.api.v1.sessions import get_session_service
from app.config import Settings
from app.main import create_app
from app.repositories.base import BatchOperation, DocumentRepository, QueryOptions, TransactionSession
from app.security.boundary import AccessContext, authorize_collection_access
from app.services.llm import LLMReasoningService
from app.services.rate_limit import SessionRateLimiter
from app.services.retrieval import CatalogueRetrievalService
from app.services.session_service import GuestSessionService

NOW = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)


class _IsolatedDiscoveryRepo(DocumentRepository):
    """In-memory repository storing test fixtures across catalogue & session collections."""

    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "sessions": {},
            "facts": {},
            "schemes": {},
            "scheme_versions": {},
            "source_versions": {},
            "scheme_localizations": {},
        }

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
        self.docs[collection][doc_id].update(updates)
        return {"id": doc_id, **self.docs[collection][doc_id]}

    def delete(self, collection: str, doc_id: str, context: AccessContext) -> bool:
        return self.docs.get(collection, {}).pop(doc_id, None) is not None

    def query(
        self, collection: str, context: AccessContext, options: QueryOptions | None = None
    ) -> list[dict[str, Any]]:
        authorize_collection_access(context, collection, "read")
        return [{"id": doc_id, **data} for doc_id, data in self.docs.get(collection, {}).items()]

    def batch_write(self, operations: list[BatchOperation], context: AccessContext) -> int:
        return 0

    def run_transaction(self, fn: Any) -> Any:  # type: ignore[override]
        return fn(TransactionSession())


def _seed_catalogue_fixtures(repo: _IsolatedDiscoveryRepo) -> None:
    today = date.today()
    past_iso = (today - timedelta(days=10)).isoformat()
    future_iso = (today + timedelta(days=180)).isoformat()

    # Approved source
    repo.docs["source_versions"]["src_ok__v1"] = {
        "source_id": "src_ok",
        "version": 1,
        "url": "https://mahadbt.maharashtra.gov.in/",
        "publisher": "Govt of Maharashtra",
        "document_title": "Test Reviewed Portal",
        "evidence_locator": "section-1",
        "checksum": "abc1234567890abcdef1234567890abcd",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "rev_1",
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }
    # Unapproved DRAFT source
    repo.docs["source_versions"]["src_draft__v1"] = {
        "source_id": "src_draft",
        "version": 1,
        "url": "https://sjsa.maharashtra.gov.in/",
        "publisher": "Draft Source",
        "document_title": "Draft Source Doc",
        "evidence_locator": "draft-1",
        "checksum": "def1234567890abcdef1234567890abcd",
        "retrieved_at": NOW.isoformat(),
        "approval_state": "DRAFT",
        "is_synthetic": False,
    }

    def add_record(
        *,
        scheme_id: str,
        domain: str,
        name: str,
        mr_title: str,
        hi_title: str,
        btype: str,
        level: str,
        states: list[str],
        coverage_status: str,
        src_id: str = "src_ok__v1",
        effective_to: str | None = future_iso,
        is_synthetic: bool = False,
        tags: list[str] | None = None,
        benefit_type: str = "scholarship",
    ) -> None:
        sv_id = f"{scheme_id}__v1"
        repo.docs["schemes"][scheme_id] = {
            "canonical_slug": f"slug_{scheme_id}",
            "primary_domain_id": domain,
            "secondary_tags": tags or [],
            "beneficiary_type": btype,
            "active_version_id": sv_id,
            "is_synthetic": is_synthetic,
        }
        repo.docs["scheme_versions"][sv_id] = {
            "scheme_id": scheme_id,
            "revision": 1,
            "official_name": name,
            "aliases": {"mr-IN": [mr_title], "hi-IN": [hi_title], "en-IN": [name]},
            "jurisdiction": {"level": level, "state_codes": states, "district_codes": []},
            "beneficiary_type": btype,
            "coverage_status": coverage_status,
            "coverage_level": "complete" if coverage_status == "WORKFLOW_READY" else "partial",
            "application_channel": "official_portal",
            "official_url": "https://mahadbt.maharashtra.gov.in/",
            "benefit": {
                "benefit_type": benefit_type,
                "amount_inr": 12000.0,
                "amount_description": {"en-IN": "Reviewed test benefit"},
                "recurring": True,
            },
            "effective_to": effective_to,
            "issuing_authority": "Official Authority",
            "source_version_ids": [src_id],
            "published_at": NOW.isoformat() if coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY") else None,
            "is_immutable": coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"),
            "is_synthetic": is_synthetic,
        }
        for loc, title in (("mr-IN", mr_title), ("hi-IN", hi_title), ("en-IN", name)):
            repo.docs["scheme_localizations"][f"{sv_id}__{loc}"] = {
                "scheme_version_id": sv_id,
                "locale": loc,
                "title": title,
                "summary": f"{title} summary",
                "eligibility_overview": f"{title} overview",
                "important_notes": [],
                "source_version_ids": [src_id],
                "is_synthetic": is_synthetic,
            }

    # 1. Valid WORKFLOW_READY MH Education scheme
    add_record(
        scheme_id="edu_mh_reviewed_shahu",
        domain="education",
        name="Rajarshi Shahu Tuition Fee Scholarship",
        mr_title="राजर्षी शाहू शिक्षण शुल्क शिष्यवृत्ती",
        hi_title="राजर्षि शाहू शिक्षण शुल्क छात्रवृत्ति",
        btype="student",
        level="state",
        states=["MH"],
        coverage_status="WORKFLOW_READY",
        tags=["tuition-fee", "scholarship", "mahadbt"],
    )
    # 2. Valid REVIEWED_DISCOVERY Central Education scheme
    add_record(
        scheme_id="edu_central_reviewed_csss",
        domain="education",
        name="Central Sector College Scholarship",
        mr_title="केंद्रीय क्षेत्र महाविद्यालय शिष्यवृत्ती",
        hi_title="केंद्रीय क्षेत्र कॉलेज छात्रवृत्ति",
        btype="student",
        level="central",
        states=[],
        coverage_status="REVIEWED_DISCOVERY",
        tags=["college", "scholarship", "nsp"],
    )
    # 3. Valid WORKFLOW_READY Senior Citizen pension (should NOT leak to unrelated education query, or ranks in pension)
    add_record(
        scheme_id="sw_mh_reviewed_shravan",
        domain="social_welfare",
        name="Shravan Bal Senior Pension",
        mr_title="श्रवण बाळ ज्येष्ठ पेन्शन",
        hi_title="श्रवण बाल वृद्ध पेंशन",
        btype="senior_citizen",
        level="state",
        states=["MH"],
        coverage_status="WORKFLOW_READY",
        tags=["pension", "senior-citizen"],
        benefit_type="pension",
    )
    # 4-8. MUST BE EXCLUDED by retrieval review gates!
    add_record(
        scheme_id="edu_draft_leaked",
        domain="education",
        name="Draft Unreviewed Scholarship",
        mr_title="अप्रसिद्ध शिष्यवृत्ती",
        hi_title="असमीक्षित छात्रवृत्ति",
        btype="student",
        level="state",
        states=["MH"],
        coverage_status="DRAFT",
        src_id="src_draft__v1",
    )
    add_record(
        scheme_id="edu_stale_leaked",
        domain="education",
        name="Stale Flagged Scholarship",
        mr_title="जुनी शिष्यवृत्ती",
        hi_title="पुरानी छात्रवृत्ति",
        btype="student",
        level="state",
        states=["MH"],
        coverage_status="STALE",
    )
    add_record(
        scheme_id="edu_archived_leaked",
        domain="education",
        name="Archived Scholarship",
        mr_title="संग्रहित शिष्यवृत्ती",
        hi_title="संग्रहित छात्रवृत्ति",
        btype="student",
        level="state",
        states=["MH"],
        coverage_status="ARCHIVED",
    )
    add_record(
        scheme_id="edu_expired_leaked",
        domain="education",
        name="Expired Validity Scholarship",
        mr_title="कालबाह्य शिष्यवृत्ती",
        hi_title="समाप्त छात्रवृत्ति",
        btype="student",
        level="state",
        states=["MH"],
        coverage_status="REVIEWED_DISCOVERY",
        effective_to=past_iso,
    )
    add_record(
        scheme_id="edu_synthetic_leaked",
        domain="education",
        name="Synthetic Fixture Scholarship",
        mr_title="सिंथेटिक शिष्यवृत्ती",
        hi_title="सिंथेटिक छात्रवृत्ति",
        btype="student",
        level="state",
        states=["MH"],
        coverage_status="WORKFLOW_READY",
        is_synthetic=True,
    )
    # 9. Other state scheme (KA) excluded when MH state is inferred/specified
    add_record(
        scheme_id="edu_ka_other_state",
        domain="education",
        name="Karnataka Student Scholarship",
        mr_title="कर्नाटक शिष्यवृत्ती",
        hi_title="कर्नाटक छात्रवृत्ति",
        btype="student",
        level="state",
        states=["KA"],
        coverage_status="REVIEWED_DISCOVERY",
        tags=["scholarship"],
    )


def _make_discovery_client(
    llm_handler: Any | None = None,
    *,
    seed: bool = True,
    sarvam_key: str | None = "test-sarvam",
    gemini_key: str | None = "test-gemini",
    rate_limit: int = 30,
) -> tuple[TestClient, str, str, str]:
    repo = _IsolatedDiscoveryRepo()
    if seed:
        _seed_catalogue_fixtures(repo)

    settings = Settings(
        app_env="test",
        sarvam_api_key=SecretStr(sarvam_key) if sarvam_key else None,
        gemini_api_key=SecretStr(gemini_key) if gemini_key else None,
    )
    async_client = httpx.AsyncClient(transport=httpx.MockTransport(llm_handler)) if llm_handler else None
    llm_svc = LLMReasoningService(settings, client=async_client)
    sess_svc = GuestSessionService(repo)
    ret_svc = CatalogueRetrievalService(repo)
    limiter = SessionRateLimiter(max_requests=rate_limit, window_seconds=60.0)

    app = create_app(settings)
    app.dependency_overrides[get_session_service] = lambda: sess_svc
    app.dependency_overrides[get_llm_service] = lambda: llm_svc
    app.dependency_overrides[get_retrieval_service] = lambda: ret_svc
    app.dependency_overrides[get_discovery_rate_limiter] = lambda: limiter

    client = TestClient(app)
    s1 = client.post(
        "/api/v1/sessions",
        json={"locale": "mr-IN", "consent_accepted": True},
    ).json()
    s2 = client.post(
        "/api/v1/sessions",
        json={"locale": "en-IN", "consent_accepted": True},
    ).json()
    return client, s1["session"]["id"], s1["guest_token"], s2["guest_token"]


def test_discovery_excludes_draft_stale_archived_expired_synthetic_and_ranks_mh_first() -> None:
    def sarvam_handler(request: httpx.Request) -> httpx.Response:
        # Attempt to set confirmed=True inside LLM output to verify Pydantic/sanitizer forces False
        content = json.dumps(
            {
                "primary_domain": "education",
                "candidate_domains": ["education"],
                "assistance_required": "tuition_fee_scholarship",
                "beneficiary_type": "student",
                "state_code": "MH",
                "keywords": ["scholarship", "tuition", "शिष्यवृत्ती"],
                "inferred_facts": [
                    {
                        "fact_key": "residency_state",
                        "value": "MH",
                        "value_type": "string",
                        "confidence": 0.9,
                        "confirmed": True,
                        "source_phrase": "महाराष्ट्र",
                    }
                ],
                "ambiguous": False,
            }
        )
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client, sid, tok, wrong_tok = _make_discovery_client(sarvam_handler)

    # Unauthorized / cross-session checks
    assert client.post("/api/v1/discovery/search", json={"query": "scholarship"}).status_code == 401
    assert (
        client.post(
            "/api/v1/discovery/search",
            headers={"Authorization": f"Bearer {wrong_tok}", "X-Session-Id": sid},
            json={"query": "scholarship"},
        ).status_code
        == 403
    )

    resp = client.post(
        "/api/v1/discovery/search",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={"query": "मला महाराष्ट्रातील कॉलेज शिष्यवृत्ती हवी आहे"},
    )
    assert resp.status_code == 200
    data = resp.json()

    # Inferred facts MUST remain unconfirmed!
    assert data["intent"]["provider_used"] == "sarvam"
    assert len(data["intent"]["inferred_facts"]) == 1
    assert data["intent"]["inferred_facts"][0]["confirmed"] is False
    assert data["intent"]["inferred_facts"][0]["needs_explicit_confirmation"] is True

    # Strictly ONLY valid reviewed MH/Central education schemes returned (WORKFLOW_READY MH ranked 1st)
    returned_ids = [c["scheme_id"] for c in data["candidates"]]
    assert returned_ids == ["edu_mh_reviewed_shahu", "edu_central_reviewed_csss"]
    assert all(c["coverage_status"] in ("REVIEWED_DISCOVERY", "WORKFLOW_READY") for c in data["candidates"])
    assert data["candidates"][0]["localized_title"] == "राजर्षी शाहू शिक्षण शुल्क शिष्यवृत्ती"
    assert len(data["candidates"][0]["source_references"]) >= 1
    assert len(data["candidates"][0]["match_reasons"]) >= 1


def test_llm_failover_invalid_json_deterministic_multilingual_fallback_and_edge_cases() -> None:
    # 1. Sarvam returns invalid JSON -> falls back to Gemini returning valid Hindi intent
    def sarvam_bad_gemini_ok(request: httpx.Request) -> httpx.Response:
        if "sarvam" in str(request.url):
            return httpx.Response(200, json={"choices": [{"message": {"content": "NOT_JSON_ERROR"}}]})
        gemini_json = json.dumps(
            {
                "primary_domain": "social_welfare",
                "candidate_domains": ["social_welfare"],
                "beneficiary_type": "senior_citizen",
                "state_code": "MH",
                "keywords": ["पेंशन", "वृद्ध"],
                "inferred_facts": [],
                "ambiguous": False,
            }
        )
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": gemini_json}]}}]},
        )

    client, sid, tok, _ = _make_discovery_client(sarvam_bad_gemini_ok)
    hi_resp = client.post(
        "/api/v1/discovery/search",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={"query": "महाराष्ट्र में वृद्धावस्था पेंशन चाहिए", "language_code": "hi-IN"},
    )
    assert hi_resp.status_code == 200
    hi_data = hi_resp.json()
    assert hi_data["intent"]["provider_used"] == "gemini"
    assert hi_data["fallback_used"] is True
    assert [c["scheme_id"] for c in hi_data["candidates"]] == ["sw_mh_reviewed_shravan"]

    # 2. Both providers fail/unconfigured -> deterministic rule_fallback in Marathi/English + no-match handling
    def both_fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("upstream down", request=request)

    client_fb, sid_fb, tok_fb, _ = _make_discovery_client(both_fail, rate_limit=5)
    en_resp = client_fb.post(
        "/api/v1/discovery/search",
        headers={"Authorization": f"Bearer {tok_fb}", "X-Session-Id": sid_fb},
        json={"query": "Looking for Maharashtra college scholarship", "language_code": "en-IN"},
    )
    assert en_resp.status_code == 200
    en_data = en_resp.json()
    assert en_data["intent"]["provider_used"] == "rule_fallback"
    assert en_data["fallback_used"] is True
    assert "edu_mh_reviewed_shahu" in [c["scheme_id"] for c in en_data["candidates"]]

    # Ambiguous / zero-match query must NOT fabricate results
    no_match = client_fb.post(
        "/api/v1/discovery/search",
        headers={"Authorization": f"Bearer {tok_fb}", "X-Session-Id": sid_fb},
        json={"query": "xyzzy", "language_code": "en-IN"},
    )
    assert no_match.status_code == 200
    assert no_match.json()["candidates"] == []
    assert no_match.json()["no_match"] is True
    assert no_match.json()["intent"]["ambiguous"] is True

    # Empty catalogue scenario
    client_empty, sid_em, tok_em, _ = _make_discovery_client(both_fail, seed=False)
    empty_resp = client_empty.post(
        "/api/v1/discovery/search",
        headers={"Authorization": f"Bearer {tok_em}", "X-Session-Id": sid_em},
        json={"query": "scholarship"},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json()["catalogue_empty"] is True
    assert empty_resp.json()["candidates"] == []

    # Rate limit enforcement (remaining 3 calls on client_fb where limit=5 -> 6th returns 429)
    for _ in range(3):
        assert (
            client_fb.post(
                "/api/v1/discovery/search",
                headers={"Authorization": f"Bearer {tok_fb}", "X-Session-Id": sid_fb},
                json={"query": "pension"},
            ).status_code
            == 200
        )
    limited = client_fb.post(
        "/api/v1/discovery/search",
        headers={"Authorization": f"Bearer {tok_fb}", "X-Session-Id": sid_fb},
        json={"query": "pension"},
    )
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
