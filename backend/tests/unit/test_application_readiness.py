"""Unit & API tests for pre-submission readiness, submission confirmation, masking, and follow-up timeline."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.security.boundary import AccessContext
from app.services.application_readiness import ApplicationReadinessService
from app.services.document_checks import DocumentReadinessService
from app.services.eligibility import EligibilityEvaluationService
from app.services.planner import ApplicationPlannerService
from app.services.rate_limit import SessionRateLimiter
from app.services.session_service import GuestSessionService
from tests.unit.test_planner import _IsolatedPlannerRepo, _seed_planner_catalogue

NOW = datetime.now(timezone.utc)


def _build_app_client(repo: _IsolatedPlannerRepo) -> TestClient:
    from app.api.v1 import application as app_api
    from app.api.v1 import documents as docs_api
    from app.api.v1 import eligibility as elig_api
    from app.api.v1 import plans as plans_api
    from app.api.v1 import sessions as sessions_api

    settings = Settings(app_env="test")
    app = create_app(settings)
    limiter = SessionRateLimiter(max_requests=200, window_seconds=60)
    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[docs_api.get_document_readiness_service] = lambda: DocumentReadinessService(
        repo, settings
    )
    app.dependency_overrides[elig_api.get_eligibility_service] = lambda: EligibilityEvaluationService(repo)
    app.dependency_overrides[plans_api.get_planner_service] = lambda: ApplicationPlannerService(
        repo, settings
    )
    app.dependency_overrides[app_api.get_application_readiness_service] = lambda: ApplicationReadinessService(
        repo, settings
    )
    app.dependency_overrides[elig_api.get_eligibility_rate_limiter] = lambda: limiter
    return TestClient(app)


def test_readiness_categories_submission_masking_and_followup_provenance():
    repo = _IsolatedPlannerRepo()
    _seed_planner_catalogue(repo)
    client = _build_app_client(repo)

    s1 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()
    sid = s1["session"]["id"]
    hdrs = {"Authorization": f"Bearer {s1['guest_token']}", "X-Session-Id": sid}

    # 1. Without selected scheme -> unable_to_assess cleanly
    r0 = client.get("/api/v1/application/readiness", headers=hdrs)
    assert r0.status_code == 200
    assert r0.json()["readiness_category"] == "unable_to_assess"
    assert r0.json()["can_record_submission"] is False

    # 2. Select scheme, add eligible fact, leave Domicile missing -> action_required
    repo.docs["sessions"][sid]["candidate_scheme_ids"] = ["sch_shahu"]
    repo.docs["sessions"][sid]["selected_scheme_id"] = "sch_shahu"
    repo.docs["facts"]["f_inc"] = {
        "session_id": sid,
        "fact_key": "annual_income_inr",
        "value": 300000,
        "value_type": "integer",
        "provenance": "user_mcq",
        "confirmed": True,
        "confirmed_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    }

    r1 = client.get("/api/v1/application/readiness", headers=hdrs)
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["readiness_category"] == "action_required"
    assert d1["can_record_submission"] is False
    routes = {i["recommended_route"] for i in d1["issues"]}
    assert "/documents" in routes
    assert "/apply" in routes

    # Cannot submit before ready or without explicit_confirmation=true
    sub_blocked = client.post(
        "/api/v1/application/submission",
        headers=hdrs,
        json={"explicit_confirmation": True, "reference_number": "123456789012"},
    )
    assert sub_blocked.status_code == 422

    # 3. Confirm Domicile + complete mandatory tasks -> ready!
    assert (
        client.post(
            "/api/v1/documents/check",
            headers=hdrs,
            json={
                "document_type_id": "dt_domicile",
                "action": "confirm_available",
                "explicit_confirmation": True,
            },
        ).status_code
        == 200
    )
    plan = client.get("/api/v1/plans/current", headers=hdrs).json()
    pid = plan["plan"]["id"]
    rev = plan["plan"]["revision"]
    for t in plan["tasks"]:
        if t["is_mandatory"]:
            upd = client.patch(
                f"/api/v1/plans/{pid}/tasks/{t['id']}",
                headers=hdrs,
                json={"expected_revision": rev, "status": "COMPLETED_BY_USER", "explicit_confirmation": True},
            )
            assert upd.status_code == 200
            rev = upd.json()["plan"]["revision"]

    r_ready = client.get("/api/v1/application/readiness", headers=hdrs).json()
    assert r_ready["readiness_category"] == "ready"
    assert r_ready["can_record_submission"] is True
    assert r_ready["issues"] == []

    # 4. Unconfirmed submission fails; confirmed submission succeeds and MASKS reference number
    assert (
        client.post(
            "/api/v1/application/submission",
            headers=hdrs,
            json={"explicit_confirmation": False, "reference_number": "123456789012"},
        ).status_code
        == 422
    )

    sub_ok = client.post(
        "/api/v1/application/submission",
        headers=hdrs,
        json={
            "explicit_confirmation": True,
            "expected_plan_revision": r_ready["plan_revision"],
            "reference_number": "123456789012",
            "locale": "en-IN",
        },
    )
    assert sub_ok.status_code == 200
    st = sub_ok.json()
    assert st["plan_status"] == "SUBMISSION_REPORTED"
    assert st["masked_reference"] is not None
    assert "123456789012" not in st["masked_reference"]
    assert st["latest_provenance"] == "user_reported"
    assert st["events"][-1]["is_official_verified"] is False
    assert "CITIZEN-REPORTED" in st["events"][-1]["provenance_label"]

    # 5. Citizen CANNOT forge provenance="official_verified" -> 403 Forbidden
    forged = client.post(
        "/api/v1/application/status-events",
        headers=hdrs,
        json={
            "event_type": "OUTCOME_REPORTED",
            "status": "OUTCOME_REPORTED",
            "provenance": "official_verified",
            "reference_number": "MHA2026998877",
        },
    )
    assert forged.status_code == 403

    # 6. Citizen reports correction -> appended cleanly with masked ref
    corr = client.post(
        "/api/v1/application/status-events",
        headers=hdrs,
        json={
            "event_type": "CORRECTION_REPORTED",
            "status": "CORRECTION_REPORTED",
            "provenance": "user_reported",
            "reference_number": "MH2026998877",
            "locale": "mr-IN",
        },
    )
    assert corr.status_code == 200
    c_body = corr.json()
    assert c_body["plan_status"] == "CORRECTION_REPORTED"
    assert "998877" not in c_body["masked_reference"]
    assert c_body["masked_reference"].endswith("8877")

    # 7. Authorized official/system role can record official_verified status
    svc = ApplicationReadinessService(repo, Settings(app_env="test"))
    from app.schemas.session import SessionDoc

    sys_sess = SessionDoc.model_validate({"id": sid, **repo.docs["sessions"][sid]})
    verified_res = svc.add_status_event(
        session_doc=sys_sess,
        context=AccessContext(actor_role="system", session_id=sid),
        event_type="OUTCOME_REPORTED",
        status="OUTCOME_REPORTED",
        provenance="official_verified",
        reference_number="GOV2026000123",
    )
    assert verified_res.latest_provenance == "official_verified"
    assert verified_res.events[-1].is_official_verified is True

    # 8. Stale version triggers unable_to_assess safely on /readiness
    repo.docs["scheme_versions"]["sch_shahu__v1"]["coverage_status"] = "STALE"
    r_stale = client.get("/api/v1/application/readiness", headers=hdrs)
    assert r_stale.status_code == 200
    assert r_stale.json()["readiness_category"] == "unable_to_assess"


def test_readiness_and_status_cross_session_isolation():
    repo = _IsolatedPlannerRepo()
    _seed_planner_catalogue(repo)
    client = _build_app_client(repo)

    s1 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()
    s2 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()
    sid1 = s1["session"]["id"]

    repo.docs["sessions"][sid1]["candidate_scheme_ids"] = ["sch_shahu"]
    repo.docs["sessions"][sid1]["selected_scheme_id"] = "sch_shahu"
    # Cross-session call with s2 token against s1 ID must be 403; unauthenticated must be 401
    cross_hdrs = {"Authorization": f"Bearer {s2['guest_token']}", "X-Session-Id": sid1}
    assert client.get("/api/v1/application/readiness", headers=cross_hdrs).status_code == 403
    assert client.get("/api/v1/application/status", headers=cross_hdrs).status_code == 403
    assert client.get("/api/v1/application/readiness", headers={"X-Session-Id": sid1}).status_code == 401
