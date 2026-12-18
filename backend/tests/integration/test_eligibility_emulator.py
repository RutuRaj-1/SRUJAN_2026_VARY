"""Firestore Emulator integration tests for Prompt 15 deterministic eligibility evaluation."""

from datetime import datetime, timedelta, timezone
import os

from fastapi.testclient import TestClient
import pytest

from app.config import Settings, get_settings
from app.main import create_app
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.security.boundary import AccessContext


@pytest.mark.skipif(
    not os.getenv("FIRESTORE_EMULATOR_HOST"),
    reason="Requires FIRESTORE_EMULATOR_HOST for Firestore Emulator verification.",
)
def test_eligibility_evaluate_and_invalidate_in_firestore_emulator() -> None:
    get_settings.cache_clear()
    settings = Settings(
        _env_file=None,
        app_env="test",
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai"),
        google_application_credentials=None,
        firestore_emulator_host=os.getenv("FIRESTORE_EMULATOR_HOST"),
    )
    app = create_app(settings)
    client = TestClient(app)

    sess_res = client.post(
        "/api/v1/sessions",
        json={"locale": "en-IN", "consent_accepted": True, "active_stage": "eligibility"},
    ).json()
    sid = sess_res["session"]["id"]
    tok = sess_res["guest_token"]

    now = datetime.now(timezone.utc)
    future_iso = (now + timedelta(days=60)).date().isoformat()
    manager = FirestoreClientManager(settings)
    repo = FirestoreRepository(manager)
    admin_ctx = AccessContext(actor_role="admin", session_id=sid)
    citizen_ctx = AccessContext(actor_role="citizen", session_id=sid)

    created_eval_ids: list[str] = []
    try:
        repo.create(
            "source_versions",
            "src_emu_shravan__v1",
            {
                "id": "src_emu_shravan__v1",
                "source_id": "src_emu_shravan",
                "version": 1,
                "url": "https://sjsa.maharashtra.gov.in/",
                "publisher": "SJSA Maharashtra",
                "document_title": "Shravan Bal Guidelines",
                "evidence_locator": "sec-1",
                "checksum": "abcd1234abcd1234abcd1234abcd1234",
                "retrieved_at": now.isoformat(),
                "reviewed_at": now.isoformat(),
                "reviewer_id": "rev_emu",
                "effective_to": future_iso,
                "approval_state": "APPROVED",
                "is_synthetic": False,
            },
            admin_ctx,
        )
        repo.create(
            "schemes",
            "sch_emu_shravan",
            {
                "id": "sch_emu_shravan",
                "canonical_slug": "emu-shravan-bal",
                "primary_domain_id": "social_welfare",
                "secondary_tags": ["pension"],
                "beneficiary_type": "senior_citizen",
                "active_version_id": "sch_emu_shravan__v1",
                "is_synthetic": False,
            },
            admin_ctx,
        )
        repo.create(
            "scheme_versions",
            "sch_emu_shravan__v1",
            {
                "id": "sch_emu_shravan__v1",
                "scheme_id": "sch_emu_shravan",
                "revision": 1,
                "official_name": "Shravan Bal Seva State Pension",
                "aliases": {},
                "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
                "beneficiary_type": "senior_citizen",
                "coverage_status": "WORKFLOW_READY",
                "coverage_level": "complete",
                "application_channel": "official_portal",
                "official_url": "https://aaplesarkar.mahaonline.gov.in/",
                "benefit": {
                    "benefit_type": "pension",
                    "amount_inr": 1500.0,
                    "amount_description": {},
                    "recurring": True,
                },
                "effective_to": future_iso,
                "issuing_authority": "SJSA MH",
                "source_version_ids": ["src_emu_shravan__v1"],
                "published_at": now.isoformat(),
                "is_immutable": True,
                "is_synthetic": False,
            },
            admin_ctx,
        )
        repo.create(
            "eligibility_rules",
            "rule_emu_shravan_v1",
            {
                "id": "rule_emu_shravan_v1",
                "scheme_version_id": "sch_emu_shravan__v1",
                "coverage_level": "complete",
                "source_version_id": "src_emu_shravan__v1",
                "reason_code": "SHRAVAN_BAL_ELIGIBLE",
                "is_synthetic": False,
                "expression": {
                    "node_type": "logical",
                    "op": "AND",
                    "children": [
                        {
                            "node_type": "comparison",
                            "rule_id": "r_age_65",
                            "field_key": "age_years",
                            "op": "GTE",
                            "value": 65,
                            "source_version_id": "src_emu_shravan__v1",
                            "reason_code": "AGE_65_PLUS",
                        },
                        {
                            "node_type": "comparison",
                            "rule_id": "r_inc_21k",
                            "field_key": "family_annual_income_inr",
                            "op": "LTE",
                            "value": 21000,
                            "units": "INR",
                            "source_version_id": "src_emu_shravan__v1",
                            "reason_code": "INCOME_WITHIN_21K",
                        },
                    ],
                },
            },
            admin_ctx,
        )

        repo.create(
            "facts",
            f"f_{sid}_age",
            {
                "id": f"f_{sid}_age",
                "session_id": sid,
                "owner_id": None,
                "fact_key": "age_years",
                "value": 67,
                "value_type": "integer",
                "provenance": "user_text",
                "confirmed": True,
                "confirmed_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            citizen_ctx,
        )
        repo.create(
            "facts",
            f"f_{sid}_inc",
            {
                "id": f"f_{sid}_inc",
                "session_id": sid,
                "owner_id": None,
                "fact_key": "family_annual_income_inr",
                "value": 18000,
                "value_type": "integer",
                "units": "INR",
                "provenance": "user_text",
                "confirmed": True,
                "confirmed_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            citizen_ctx,
        )

        client.patch(
            f"/api/v1/sessions/{sid}",
            headers={"Authorization": f"Bearer {tok}"},
            json={"candidate_scheme_ids": ["sch_emu_shravan"]},
        )

        res1 = client.post(
            "/api/v1/eligibility/evaluate",
            headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
            json={},
        )
        assert res1.status_code == 200
        eval1_id = res1.json()["assessments"][0]["evaluation_id"]
        created_eval_ids.append(eval1_id)
        assert res1.json()["assessments"][0]["overall_status"] == "PASS"

        stored1 = repo.get("evaluations", eval1_id, citizen_ctx)
        assert stored1 is not None and stored1["is_valid"] is True

        # Update confirmed income above 21000 -> old eval invalidated cleanly and new eval returns FAIL
        repo.update(
            "facts",
            f"f_{sid}_inc",
            {"value": 25000, "updated_at": (now + timedelta(seconds=10)).isoformat()},
            citizen_ctx,
        )
        res2 = client.post(
            "/api/v1/eligibility/evaluate",
            headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
            json={},
        )
        assert res2.status_code == 200
        created_eval_ids.append(res2.json()["assessments"][0]["evaluation_id"])
        assert res2.json()["invalidated_evaluation_ids"] == [eval1_id]
        assert res2.json()["assessments"][0]["overall_status"] == "FAIL"
        assert repo.get("evaluations", eval1_id, citizen_ctx)["is_valid"] is False  # type: ignore[index]

        # Seed QuestionFieldDoc items & verify adaptive questionnaire GET + POST /answers in Emulator
        repo.create(
            "fields",
            "age_years",
            {
                "id": "age_years",
                "fact_key": "age_years",
                "value_type": "integer",
                "units": None,
                "sensitivity": "low",
                "prompts": {"mr-IN": "वय?", "hi-IN": "आयु?", "en-IN": "Age?"},
                "help_text": {},
                "options": [],
                "min_value": 0.0,
                "max_value": 120.0,
                "source_version_ids": ["src_emu_shravan__v1"],
                "is_synthetic": False,
            },
            admin_ctx,
        )
        repo.create(
            "fields",
            "family_annual_income_inr",
            {
                "id": "family_annual_income_inr",
                "fact_key": "family_annual_income_inr",
                "value_type": "integer",
                "units": "INR",
                "sensitivity": "high",
                "prompts": {"mr-IN": "उत्पन्न?", "hi-IN": "आय?", "en-IN": "Annual income?"},
                "help_text": {},
                "options": [],
                "min_value": 0.0,
                "max_value": 5000000.0,
                "source_version_ids": ["src_emu_shravan__v1"],
                "is_synthetic": False,
            },
            admin_ctx,
        )
        ans_res = client.post(
            "/api/v1/eligibility/answers",
            headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
            json={
                "fact_key": "family_annual_income_inr",
                "action": "confirm",
                "value": 19000,
                "provenance": "user_text",
                "explicit_confirmation": True,
            },
        )
        assert ans_res.status_code == 200
        assert ans_res.json()["summary_counts"]["eligible"] == 1
        assert ans_res.json()["assessment_complete"] is True
        for ev_item in ans_res.json()["evaluation"]["assessments"]:
            created_eval_ids.append(ev_item["evaluation_id"])
    finally:
        for eid in created_eval_ids:
            repo.delete("evaluations", eid, admin_ctx)
        repo.delete("fields", "age_years", admin_ctx)
        repo.delete("fields", "family_annual_income_inr", admin_ctx)
        repo.delete("facts", f"f_{sid}_age", admin_ctx)
        repo.delete("facts", f"f_{sid}_inc", admin_ctx)
        repo.delete("facts", f"fact_{sid}__family_annual_income_inr", admin_ctx)
        repo.delete("eligibility_rules", "rule_emu_shravan_v1", admin_ctx)
        repo.delete("scheme_versions", "sch_emu_shravan__v1", admin_ctx)
        repo.delete("schemes", "sch_emu_shravan", admin_ctx)
        repo.delete("source_versions", "src_emu_shravan__v1", admin_ctx)
        repo.delete("sessions", sid, admin_ctx)
