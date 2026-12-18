"""Security, privacy, cascading deletion, stale/failure modes, and latency audit against Firestore Emulator."""

from datetime import datetime, timedelta, timezone
import os
import time

from fastapi.testclient import TestClient
import pytest

from app.config import Settings, get_settings
from app.main import create_app
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.security.boundary import AccessContext

pytestmark = pytest.mark.skipif(
    not os.getenv("FIRESTORE_EMULATOR_HOST"),
    reason="Set FIRESTORE_EMULATOR_HOST (via firebase emulators:exec) to run security & privacy emulator audit.",
)

NOW = datetime.now(timezone.utc)


def _seed_isolated_scheme(repo: FirestoreRepository, prefix: str) -> list[tuple[str, str]]:
    ctx = AccessContext(actor_role="system")
    now_iso = NOW.isoformat()
    today_iso = NOW.date().isoformat()
    exp_iso = (NOW.date() + timedelta(days=120)).isoformat()
    records = [
        ("source_versions", f"{prefix}_src__v1", {
            "source_id": f"{prefix}_src",
            "version": 1,
            "url": "https://aaplesarkar.mahaonline.gov.in/",
            "publisher": "MahaIT Audit Fixture",
            "document_title": "Audit Fixture Source",
            "evidence_locator": "sec-1",
            "checksum": "f" * 64,
            "retrieved_at": now_iso,
            "reviewed_at": now_iso,
            "reviewer_id": "rev_audit",
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "approval_state": "APPROVED",
            "is_synthetic": False,
        }),
        ("schemes", f"{prefix}_sch", {
            "canonical_slug": f"{prefix}-audit-scheme",
            "primary_domain_id": "social_welfare",
            "beneficiary_type": "senior_citizen",
            "active_version_id": f"{prefix}_sch__v1",
            "is_synthetic": False,
        }),
        ("scheme_versions", f"{prefix}_sch__v1", {
            "scheme_id": f"{prefix}_sch",
            "revision": 1,
            "official_name": "Audit Verified Pension Scheme",
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "beneficiary_type": "senior_citizen",
            "coverage_status": "WORKFLOW_READY",
            "coverage_level": "complete",
            "application_channel": "official_portal",
            "official_url": "https://aaplesarkar.mahaonline.gov.in/",
            "benefit": {"benefit_type": "monthly_pension", "amount_inr": 1500.0, "recurring": True},
            "processing_time_text": {"mr-IN": "३० दिवस", "hi-IN": "30 दिन", "en-IN": "30 days"},
            "issuing_authority": "Dept of Social Justice MH",
            "source_version_ids": [f"{prefix}_src__v1"],
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "published_at": now_iso,
            "is_immutable": True,
            "is_synthetic": False,
        }),
        ("fields", "applicant_age", {
            "fact_key": "applicant_age",
            "value_type": "integer",
            "sensitivity": "low",
            "prompts": {"mr-IN": "वय?", "hi-IN": "आयु?", "en-IN": "What is the applicant's age?"},
            "options": [],
            "min_value": 0,
            "max_value": 120,
            "source_version_ids": [f"{prefix}_src__v1"],
            "is_synthetic": False,
        }),
        ("eligibility_rules", f"{prefix}_rule_age", {
            "scheme_version_id": f"{prefix}_sch__v1",
            "expression": {
                "node_type": "comparison",
                "rule_id": f"{prefix}_age_65",
                "field_key": "applicant_age",
                "op": "GTE",
                "value": 65,
                "max_value": None,
                "units": "years",
                "source_version_id": f"{prefix}_src__v1",
                "reason_code": "MIN_AGE_65",
            },
            "coverage_level": "complete",
            "source_version_id": f"{prefix}_src__v1",
            "reason_code": "MIN_AGE_65",
            "is_synthetic": False,
        }),
        ("application_steps", f"{prefix}_step_1", {
            "parent_type": "scheme_version",
            "parent_id": f"{prefix}_sch__v1",
            "step_number": 1,
            "title": {"mr-IN": "पायरी १", "hi-IN": "चरण 1", "en-IN": "Submit Portal Form"},
            "description": {"mr-IN": "वर्णन", "hi-IN": "विवरण", "en-IN": "Complete form"},
            "completion_criteria": {"mr-IN": "पूर्ण", "hi-IN": "पूर्ण", "en-IN": "ID saved"},
            "depends_on_step_ids": [],
            "expected_input_type": "portal_action",
            "official_deep_link": "https://aaplesarkar.mahaonline.gov.in/",
            "source_version_id": f"{prefix}_src__v1",
            "is_synthetic": False,
        }),
    ]
    created_keys: list[tuple[str, str]] = []
    for col, did, data in records:
        repo.create(col, did, data, ctx)
        created_keys.append((col, did))
    return created_keys


@pytest.mark.skipif(
    not os.getenv("FIRESTORE_EMULATOR_HOST"),
    reason="Requires FIRESTORE_EMULATOR_HOST for isolated security/latency audit.",
)
def test_security_privacy_cascading_delete_and_emulator_latency_audit() -> None:
    get_settings.cache_clear()
    settings = Settings(
        _env_file=None,
        app_env="test",
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai"),
        google_application_credentials=None,
        firestore_emulator_host=os.getenv("FIRESTORE_EMULATOR_HOST"),
        sarvam_api_key=None,
        gemini_api_key=None,
    )
    app = create_app(settings)
    client = TestClient(app)
    mgr = FirestoreClientManager(settings)
    repo = FirestoreRepository(mgr)
    sys_ctx = AccessContext(actor_role="system")
    created_keys = _seed_isolated_scheme(repo, "audit24")

    s1_id: str | None = None
    s2_id: str | None = None
    timings_ms: dict[str, float] = {}

    try:
        t0 = time.perf_counter()
        assert client.get("/api/v1/health").status_code == 200
        timings_ms["health_get"] = round((time.perf_counter() - t0) * 1000, 2)

        t0 = time.perf_counter()
        s1 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()
        timings_ms["session_create"] = round((time.perf_counter() - t0) * 1000, 2)
        s2 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()

        s1_id = s1["session"]["id"]
        s2_id = s2["session"]["id"]
        h1 = {"Authorization": f"Bearer {s1['guest_token']}", "X-Session-Id": s1_id}
        h2_cross = {"Authorization": f"Bearer {s2['guest_token']}", "X-Session-Id": s1_id}

        # Secret isolation check
        raw_sess_json = str(s1)
        assert "guest_token_hash" not in s1["session"]
        assert "AIza" not in raw_sess_json

        # Invalid identifier checks (422) & Auth checks (401/403)
        assert client.get("/api/v1/schemes/bad..id/details", headers=h1).status_code == 422
        assert client.get("/api/v1/documents/requirements?scheme_id=bad..id", headers=h1).status_code == 422
        assert client.get("/api/v1/application/readiness?scheme_id=bad..id", headers=h1).status_code == 422

        for method, path, payload in (
            ("POST", "/api/v1/discovery/search", {"query": "pension"}),
            ("GET", "/api/v1/eligibility/questions", None),
            ("POST", "/api/v1/eligibility/evaluate", {}),
            ("GET", "/api/v1/schemes/shortlist", None),
            ("GET", "/api/v1/documents/requirements", None),
            ("GET", "/api/v1/documents/resolution", None),
            ("POST", "/api/v1/plans/generate", {}),
            ("GET", "/api/v1/plans/current", None),
            ("POST", "/api/v1/conversation/message", {"message": "Hi", "stage": "need_intake"}),
            ("GET", "/api/v1/application/readiness", None),
            ("GET", "/api/v1/application/status", None),
        ):
            r_unauth = (
                client.get(path, headers={"X-Session-Id": s1_id})
                if method == "GET"
                else client.post(path, headers={"X-Session-Id": s1_id}, json=payload)
            )
            assert r_unauth.status_code == 401

            r_cross = (
                client.get(path, headers=h2_cross)
                if method == "GET"
                else client.post(path, headers=h2_cross, json=payload)
            )
            assert r_cross.status_code == 403

        # End-to-end persistence + latency check in real Firestore Emulator + unavailable AI fallback
        t0 = time.perf_counter()
        disc = client.post(
            "/api/v1/discovery/search",
            headers=h1,
            json={"query": "senior citizen pension Maharashtra"},
        )
        timings_ms["discovery_fallback"] = round((time.perf_counter() - t0) * 1000, 2)
        assert disc.status_code == 200
        assert disc.json()["fallback_used"] is True
        assert any(c["scheme_id"] == "audit24_sch" for c in disc.json()["candidates"])

        assert (
            client.patch(
                f"/api/v1/sessions/{s1_id}",
                headers=h1,
                json={"candidate_scheme_ids": ["audit24_sch"], "selected_scheme_id": "audit24_sch"},
            ).status_code
            == 200
        )

        # Answer age = 70 -> eligible PASS
        assert (
            client.post(
                "/api/v1/eligibility/answers",
                headers=h1,
                json={
                    "fact_key": "applicant_age",
                    "action": "confirm",
                    "value": 70,
                    "provenance": "user_mcq",
                    "explicit_confirmation": True,
                },
            ).status_code
            == 200
        )

        t0 = time.perf_counter()
        ev = client.post("/api/v1/eligibility/evaluate", headers=h1, json={})
        timings_ms["eligibility_evaluate"] = round((time.perf_counter() - t0) * 1000, 2)
        assert ev.status_code == 200

        t0 = time.perf_counter()
        plan = client.post("/api/v1/plans/generate", headers=h1, json={}).json()
        timings_ms["plan_generate"] = round((time.perf_counter() - t0) * 1000, 2)
        assert (
            client.patch(
                f"/api/v1/plans/{plan['plan']['id']}/tasks/{plan['tasks'][0]['id']}",
                headers=h1,
                json={
                    "expected_revision": plan["plan"]["revision"],
                    "status": "COMPLETED_BY_USER",
                    "explicit_confirmation": True,
                },
            ).status_code
            == 200
        )

        t0 = time.perf_counter()
        sub = client.post(
            "/api/v1/application/submission",
            headers=h1,
            json={"explicit_confirmation": True, "reference_number": "123456789012"},
        )
        timings_ms["submission_confirm"] = round((time.perf_counter() - t0) * 1000, 2)
        assert sub.status_code == 200
        assert "123456789012" not in sub.json()["masked_reference"]

        # Cascading session deletion purges ALL 7 citizen-scoped collections in Firestore Emulator!
        del_res = client.delete(f"/api/v1/sessions/{s1_id}", headers=h1)
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True

        for col in (
            "sessions",
            "facts",
            "document_checks",
            "evaluations",
            "plans",
            "plan_tasks",
            "status_events",
        ):
            leftover = repo.query(col, sys_ctx)
            if col == "sessions":
                assert all(r["id"] != s1_id for r in leftover)
            else:
                assert all(r.get("session_id") != s1_id for r in leftover)

        s1_id = None  # already deleted
        print(f"\n[EMULATOR BENCHMARKS MS] {timings_ms}")
    finally:
        for sid in (s1_id, s2_id):
            if sid:
                try:
                    repo.delete("sessions", sid, sys_ctx)
                except Exception:
                    pass
        for col, did in created_keys:
            try:
                repo.delete(col, did, sys_ctx)
            except Exception:
                pass
        mgr.reset()
