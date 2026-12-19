"""Unit tests for dynamic adaptive questionnaire prioritization, branching, and validation."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.base import BatchOperation, DocumentRepository, QueryOptions
from app.repositories.errors import DocumentAlreadyExistsError, DocumentNotFoundError
from app.security.boundary import AccessContext, authorize_collection_access

NOW = datetime.now(timezone.utc)


class _IsolatedQuestionnaireRepo(DocumentRepository):
    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "sessions": {},
            "facts": {},
            "document_checks": {},
            "evaluations": {},
            "schemes": {},
            "scheme_versions": {},
            "source_versions": {},
            "eligibility_rules": {},
            "fields": {},
        }

    def get(self, collection: str, doc_id: str, context: AccessContext) -> dict[str, Any] | None:
        item = self.docs.get(collection, {}).get(doc_id)
        authorize_collection_access(
            context,
            collection,
            "read",
            record_session_id=(
                doc_id if collection == "sessions" else item.get("session_id") if item else None
            ),
        )
        if item is None:
            return None
        return {"id": doc_id, **deepcopy(item)}

    def create(
        self, collection: str, doc_id: str, data: dict[str, Any], context: AccessContext
    ) -> dict[str, Any]:
        authorize_collection_access(
            context,
            collection,
            "write",
            record_session_id=(doc_id if collection == "sessions" else data.get("session_id")),
        )
        col = self.docs.setdefault(collection, {})
        if doc_id in col:
            raise DocumentAlreadyExistsError(f"{collection}/{doc_id} already exists.")
        payload = {k: v for k, v in deepcopy(data).items() if k != "id"}
        col[doc_id] = payload
        return {"id": doc_id, **deepcopy(payload)}

    def update(
        self, collection: str, doc_id: str, updates: dict[str, Any], context: AccessContext
    ) -> dict[str, Any]:
        col = self.docs.setdefault(collection, {})
        if doc_id not in col:
            raise DocumentNotFoundError(f"{collection}/{doc_id} not found.")
        authorize_collection_access(
            context,
            collection,
            "write",
            record_session_id=(doc_id if collection == "sessions" else col[doc_id].get("session_id")),
        )
        col[doc_id].update(deepcopy(updates))
        return {"id": doc_id, **deepcopy(col[doc_id])}

    def delete(self, collection: str, doc_id: str, context: AccessContext) -> bool:
        item = self.docs.get(collection, {}).get(doc_id)
        authorize_collection_access(
            context,
            collection,
            "write",
            record_session_id=(
                doc_id if collection == "sessions" else item.get("session_id") if item else None
            ),
        )
        return self.docs.get(collection, {}).pop(doc_id, None) is not None

    def query(
        self,
        collection: str,
        context: AccessContext,
        options: QueryOptions | None = None,
    ) -> list[dict[str, Any]]:
        authorize_collection_access(context, collection, "read")
        results: list[dict[str, Any]] = []
        for doc_id, payload in self.docs.get(collection, {}).items():
            row = {"id": doc_id, **deepcopy(payload)}
            if options and options.filters:
                matched = True
                for flt in options.filters:
                    if flt.op == "==" and row.get(flt.field) != flt.value:
                        matched = False
                        break
                if not matched:
                    continue
            results.append(row)
        return results

    def batch_write(self, operations: list[BatchOperation], context: AccessContext) -> int:
        return len(operations)

    def run_transaction(self, callback: Any) -> Any:
        return callback(None)


def _loc(mr: str, hi: str, en: str) -> dict[str, str]:
    return {"mr-IN": mr, "hi-IN": hi, "en-IN": en}


def _seed_two_scheme_catalogue(repo: _IsolatedQuestionnaireRepo) -> None:
    future_iso = (NOW + timedelta(days=90)).date().isoformat()
    repo.docs["source_versions"]["src_q__v1"] = {
        "source_id": "src_q",
        "version": 1,
        "url": "https://mahadbt.maharashtra.gov.in/",
        "publisher": "Government of Maharashtra",
        "document_title": "Verified Questionnaire Rules",
        "evidence_locator": "sec-1",
        "checksum": "abcd1234abcd1234abcd1234abcd1234",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "rev_1",
        "effective_to": future_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }

    fields = [
        {
            "fact_key": "residency_state",
            "value_type": "enum",
            "units": None,
            "sensitivity": "high",
            "prompts": _loc("अधिवास राज्य कोणते?", "अधिवास राज्य?", "Domicile state?"),
            "help_text": _loc("कायमचे राज्य", "स्थायी राज्य", "Permanent domicile"),
            "options": [
                {"value": "MH", "labels": _loc("महाराष्ट्र", "महाराष्ट्र", "Maharashtra")},
                {"value": "OTHER", "labels": _loc("इतर", "अन्य", "Other")},
            ],
            "source_version_ids": ["src_q__v1"],
            "is_synthetic": False,
        },
        {
            "fact_key": "application_type",
            "value_type": "enum",
            "units": None,
            "sensitivity": "low",
            "prompts": _loc("अर्जाचा प्रकार?", "आवेदन प्रकार?", "Application type?"),
            "help_text": {},
            "options": [
                {"value": "fresh", "labels": _loc("नवीन", "नया", "Fresh")},
                {"value": "renewal", "labels": _loc("नूतनीकरण", "नवीनीकरण", "Renewal")},
            ],
            "source_version_ids": ["src_q__v1"],
            "is_synthetic": False,
        },
        {
            "fact_key": "previous_exam_passed",
            "value_type": "boolean",
            "units": None,
            "sensitivity": "low",
            "prompts": _loc("मागील परीक्षा उत्तीर्ण?", "पिछली परीक्षा उत्तीर्ण?", "Passed prior year exam?"),
            "help_text": {},
            "options": [],
            "source_version_ids": ["src_q__v1"],
            "is_synthetic": False,
        },
        {
            "fact_key": "family_annual_income_inr",
            "value_type": "integer",
            "units": "INR",
            "sensitivity": "high",
            "prompts": _loc("वार्षिक उत्पन्न?", "वार्षिक आय?", "Annual family income?"),
            "help_text": {},
            "options": [],
            "min_value": 0.0,
            "max_value": 5000000.0,
            "source_version_ids": ["src_q__v1"],
            "is_synthetic": False,
        },
        {
            "fact_key": "admission_date",
            "value_type": "date",
            "units": None,
            "sensitivity": "low",
            "prompts": _loc("प्रवेश दिनांक?", "प्रवेश तिथि?", "Admission date?"),
            "help_text": {},
            "options": [],
            "source_version_ids": ["src_q__v1"],
            "is_synthetic": False,
        },
        {
            "fact_key": "course_stream_note",
            "value_type": "string",
            "units": None,
            "sensitivity": "low",
            "prompts": _loc("अभ्यासक्रम नाव?", "पाठ्यक्रम का नाम?", "Course stream label?"),
            "help_text": {},
            "options": [],
            "source_version_ids": ["src_q__v1"],
            "is_synthetic": False,
        },
    ]
    for f in fields:
        repo.docs["fields"][f["fact_key"]] = f

    # Scheme 1: shares residency_state + uses nested OR(fresh, AND(renewal, previous_exam_passed))
    for sid, name in (
        ("sch_a", "Maharashtra Scholarship A"),
        ("sch_b", "Maharashtra Pension B"),
    ):
        sv_id = f"{sid}__v1"
        repo.docs["schemes"][sid] = {
            "canonical_slug": sid,
            "primary_domain_id": "education" if sid == "sch_a" else "social_welfare",
            "beneficiary_type": "student" if sid == "sch_a" else "senior_citizen",
            "active_version_id": sv_id,
            "is_synthetic": False,
        }
        repo.docs["scheme_versions"][sv_id] = {
            "scheme_id": sid,
            "revision": 1,
            "official_name": name,
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "beneficiary_type": "student" if sid == "sch_a" else "senior_citizen",
            "coverage_status": "WORKFLOW_READY",
            "coverage_level": "complete",
            "application_channel": "official_portal",
            "official_url": "https://mahadbt.maharashtra.gov.in/",
            "benefit": {"benefit_type": "direct_benefit", "recurring": True},
            "effective_to": future_iso,
            "issuing_authority": "Authority MH",
            "source_version_ids": ["src_q__v1"],
            "published_at": NOW.isoformat(),
            "is_immutable": True,
            "is_synthetic": False,
        }

    repo.docs["eligibility_rules"]["r_sch_a"] = {
        "scheme_version_id": "sch_a__v1",
        "coverage_level": "complete",
        "source_version_id": "src_q__v1",
        "reason_code": "SCH_A_ELIGIBLE",
        "is_synthetic": False,
        "expression": {
            "node_type": "logical",
            "op": "AND",
            "children": [
                {
                    "node_type": "comparison",
                    "rule_id": "ra_state",
                    "field_key": "residency_state",
                    "op": "EQ",
                    "value": "MH",
                    "source_version_id": "src_q__v1",
                    "reason_code": "MH_ONLY",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "ra_inc",
                    "field_key": "family_annual_income_inr",
                    "op": "LTE",
                    "value": 800000,
                    "units": "INR",
                    "source_version_id": "src_q__v1",
                    "reason_code": "INC_8L",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "ra_date",
                    "field_key": "admission_date",
                    "op": "GTE",
                    "value": "2026-01-01",
                    "source_version_id": "src_q__v1",
                    "reason_code": "ADMISSION_2026",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "ra_text",
                    "field_key": "course_stream_note",
                    "op": "NEQ",
                    "value": "DISTANCE_INVALID",
                    "source_version_id": "src_q__v1",
                    "reason_code": "VALID_STREAM",
                },
                {
                    "node_type": "logical",
                    "op": "OR",
                    "children": [
                        {
                            "node_type": "comparison",
                            "rule_id": "ra_fresh",
                            "field_key": "application_type",
                            "op": "EQ",
                            "value": "fresh",
                            "source_version_id": "src_q__v1",
                            "reason_code": "FRESH",
                        },
                        {
                            "node_type": "logical",
                            "op": "AND",
                            "children": [
                                {
                                    "node_type": "comparison",
                                    "rule_id": "ra_renew",
                                    "field_key": "application_type",
                                    "op": "EQ",
                                    "value": "renewal",
                                    "source_version_id": "src_q__v1",
                                    "reason_code": "RENEWAL",
                                },
                                {
                                    "node_type": "comparison",
                                    "rule_id": "ra_prev",
                                    "field_key": "previous_exam_passed",
                                    "op": "EQ",
                                    "value": True,
                                    "source_version_id": "src_q__v1",
                                    "reason_code": "PREV_PASSED",
                                },
                            ],
                        },
                    ],
                },
            ],
        },
    }

    # Scheme B shares BOTH residency_state AND family_annual_income_inr!
    repo.docs["eligibility_rules"]["r_sch_b"] = {
        "scheme_version_id": "sch_b__v1",
        "coverage_level": "complete",
        "source_version_id": "src_q__v1",
        "reason_code": "SCH_B_ELIGIBLE",
        "is_synthetic": False,
        "expression": {
            "node_type": "logical",
            "op": "AND",
            "children": [
                {
                    "node_type": "comparison",
                    "rule_id": "rb_state",
                    "field_key": "residency_state",
                    "op": "EQ",
                    "value": "MH",
                    "source_version_id": "src_q__v1",
                    "reason_code": "MH_ONLY",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "rb_inc",
                    "field_key": "family_annual_income_inr",
                    "op": "LTE",
                    "value": 250000,
                    "units": "INR",
                    "source_version_id": "src_q__v1",
                    "reason_code": "INC_2_5L",
                },
            ],
        },
    }


def _make_q_client() -> tuple[TestClient, _IsolatedQuestionnaireRepo, str, str, str]:
    repo = _IsolatedQuestionnaireRepo()
    _seed_two_scheme_catalogue(repo)

    app = create_app(Settings(app_env="test"))
    app.state.firestore_manager._client = object()  # type: ignore[attr-defined]
    app.state.firestore_manager._repo_override = repo  # type: ignore[attr-defined]

    from app.api.v1 import eligibility as elig_api, sessions as sessions_api
    from app.services.eligibility import EligibilityEvaluationService
    from app.services.questionnaire import AdaptiveQuestionnaireService
    from app.services.session_service import GuestSessionService

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[elig_api.get_eligibility_service] = lambda: EligibilityEvaluationService(repo)
    app.dependency_overrides[elig_api.get_questionnaire_service] = lambda: AdaptiveQuestionnaireService(repo)

    client = TestClient(app)
    s1 = client.post(
        "/api/v1/sessions",
        json={"locale": "mr-IN", "voice_output_enabled": False, "consent_accepted": True},
    ).json()
    s2 = client.post(
        "/api/v1/sessions",
        json={"locale": "en-IN", "voice_output_enabled": False, "consent_accepted": True},
    ).json()

    sid = s1["session"]["id"]
    tok = s1["guest_token"]
    other_tok = s2["guest_token"]

    client.patch(
        f"/api/v1/sessions/{sid}",
        headers={"Authorization": f"Bearer {tok}"},
        json={"candidate_scheme_ids": ["sch_a", "sch_b"]},
    )
    return client, repo, sid, tok, other_tok


def test_deduplication_prioritization_conditional_branch_skipping_and_auth() -> None:
    client, _, sid, tok, other_tok = _make_q_client()

    # Cross-session & missing auth checks
    assert client.get("/api/v1/eligibility/questions").status_code == 401
    assert (
        client.get(
            "/api/v1/eligibility/questions",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
        ).status_code
        == 403
    )

    q_res = client.get(
        "/api/v1/eligibility/questions?locale=mr-IN",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
    )
    assert q_res.status_code == 200
    data = q_res.json()

    # Shared fields (residency_state, family_annual_income_inr resolve 2 schemes) MUST rank ahead of 1-scheme fields!
    keys = [q["fact_key"] for q in data["questions"]]
    assert len(keys) == len(set(keys))  # strictly deduplicated
    assert set(keys[:2]) == {"residency_state", "family_annual_income_inr"}
    assert data["questions"][0]["schemes_resolved_count"] == 2
    assert data["questions"][0]["prompt"] in {"अधिवास राज्य कोणते?", "वार्षिक उत्पन्न?"}
    assert data["summary_counts"] == {
        "eligible": 0,
        "potentially_eligible": 2,
        "unmet": 0,
        "skipped_gate": 0,
    }

    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # Confirm application_type="fresh" -> previous_exam_passed conditional branch MUST disappear!
    r_fresh = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "application_type",
            "action": "confirm",
            "value": "fresh",
            "provenance": "user_mcq",
            "explicit_confirmation": True,
        },
    )
    assert r_fresh.status_code == 200
    remaining_after_fresh = [q["fact_key"] for q in r_fresh.json()["questions"]]
    assert "previous_exam_passed" not in remaining_after_fresh

    # Correct application_type="renewal" -> previous_exam_passed dynamically re-appears!
    r_renew = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "application_type",
            "action": "confirm",
            "value": "renewal",
            "provenance": "user_mcq",
            "explicit_confirmation": True,
        },
    )
    assert r_renew.status_code == 200
    assert "previous_exam_passed" in [q["fact_key"] for q in r_renew.json()["questions"]]

    # Answer residency_state=MH and family_annual_income_inr=500000 -> Scheme B PASS/FAIL updates immediately!
    # Here income 500000 > 250000 so Scheme B becomes FAIL (unmet=1), Scheme A remains UNKNOWN (potentially_eligible=1)
    client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "residency_state",
            "action": "confirm",
            "value": "MH",
            "provenance": "user_mcq",
            "explicit_confirmation": True,
        },
    )
    r_inc = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "family_annual_income_inr",
            "action": "confirm",
            "value": 500000,
            "provenance": "user_text",
            "explicit_confirmation": True,
        },
    )
    assert r_inc.status_code == 200
    assert r_inc.json()["summary_counts"]["unmet"] == 1
    assert r_inc.json()["summary_counts"]["potentially_eligible"] == 1

    # Complete Scheme A across remaining boolean, date, and text fields -> assessment_complete & PASS!
    for fk, val, prov in (
        ("previous_exam_passed", True, "user_voice_confirmed"),
        ("admission_date", "2026-07-15", "user_text"),
        ("course_stream_note", "BTECH_CS", "user_text"),
    ):
        last = client.post(
            "/api/v1/eligibility/answers",
            headers=headers,
            json={
                "fact_key": fk,
                "action": "confirm",
                "value": val,
                "provenance": prov,
                "explicit_confirmation": True,
            },
        )
        assert last.status_code == 200

    final_state = last.json()
    assert final_state["assessment_complete"] is True
    assert final_state["remaining_questions"] == 0
    assert final_state["summary_counts"]["eligible"] == 1
    assert final_state["summary_counts"]["unmet"] == 1

    # Correct income downward to 200000 -> previously failed Scheme B recalculates to PASS!
    corrected = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "family_annual_income_inr",
            "action": "confirm",
            "value": 200000,
            "provenance": "user_text",
            "explicit_confirmation": True,
        },
    )
    assert corrected.status_code == 200
    assert corrected.json()["summary_counts"]["eligible"] == 2
    assert corrected.json()["summary_counts"]["unmet"] == 0


def test_validation_guards_contradiction_resolution_and_idk_skip() -> None:
    client, repo, sid, tok, _ = _make_q_client()
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # Unconfirmed explicit_confirmation=False or system_inferred provenance MUST reject (422)
    assert (
        client.post(
            "/api/v1/eligibility/answers",
            headers=headers,
            json={
                "fact_key": "residency_state",
                "action": "confirm",
                "value": "MH",
                "provenance": "user_mcq",
                "explicit_confirmation": False,
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/eligibility/answers",
            headers=headers,
            json={
                "fact_key": "residency_state",
                "action": "confirm",
                "value": "MH",
                "provenance": "system_inferred",
                "explicit_confirmation": True,
            },
        ).status_code
        == 422
    )
    # Invalid option, out-of-range integer, bad date, unmasked Aadhaar -> 422
    for fk, bad_val in (
        ("residency_state", "KA"),
        ("family_annual_income_inr", -100),
        ("admission_date", "15-07-2026"),
        ("course_stream_note", "1234 5678 9012"),
    ):
        assert (
            client.post(
                "/api/v1/eligibility/answers",
                headers=headers,
                json={
                    "fact_key": fk,
                    "action": "confirm",
                    "value": bad_val,
                    "provenance": "user_text",
                    "explicit_confirmation": True,
                },
            ).status_code
            == 422
        )

    # Seed contradictory confirmed facts -> flagged first, then resolved cleanly via POST /answers!
    for idx, val in enumerate(("MH", "OTHER")):
        repo.docs["facts"][f"f_dup_{idx}"] = {
            "session_id": sid,
            "owner_id": None,
            "fact_key": "residency_state",
            "value": val,
            "value_type": "enum",
            "provenance": "user_mcq",
            "confirmed": True,
            "confirmed_at": NOW.isoformat(),
            "updated_at": NOW.isoformat(),
        }
    q_conflict = client.get("/api/v1/eligibility/questions", headers=headers).json()
    assert q_conflict["questions"][0]["fact_key"] == "residency_state"
    assert q_conflict["questions"][0]["is_contradictory"] is True

    resolved = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "residency_state",
            "action": "confirm",
            "value": "MH",
            "provenance": "user_mcq",
            "explicit_confirmation": True,
        },
    )
    assert resolved.status_code == 200
    assert resolved.json()["evaluation"]["contradictory_fact_keys"] == []

    # "I don't know" skip does NOT reject scheme (remains potentially_eligible)
    skipped = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "family_annual_income_inr",
            "action": "skip",
            "provenance": "user_mcq",
            "explicit_confirmation": False,
        },
    )
    assert skipped.status_code == 200
    assert "family_annual_income_inr" in skipped.json()["skipped_fact_keys"]
    assert skipped.json()["summary_counts"]["unmet"] == 0
    assert skipped.json()["summary_counts"]["potentially_eligible"] == 2


def test_question_bank_canonical_aliases_and_7_locale_enrichment() -> None:
    """Confirming state_of_residence satisfies residency_state without duplicate FactDocs,
    enriches all 7 locales, assigns select/cards UI controls, and rejects PIN/OTP inputs.
    """
    from app.services.question_bank import QUESTION_BANK

    assert len(QUESTION_BANK) >= 45
    assert "applicant_age_years" in QUESTION_BANK
    assert "marital_category" in QUESTION_BANK

    client, repo, _sid, token, _other = _make_q_client()
    # Add `state_of_residence` + `marital_category` (6 options -> select) and update sch_b rule
    repo.docs["fields"]["state_of_residence"] = {
        "fact_key": "state_of_residence",
        "value_type": "enum",
        "sensitivity": "low",
        "prompts": {
            "mr-IN": "राज्य?",
            "hi-IN": "राज्य?",
            "en-IN": "State of residence?",
        },
        "help_text": {},
        "options": [
            {"value": "MH", "labels": {"mr-IN": "महाराष्ट्र", "hi-IN": "महाराष्ट्र", "en-IN": "Maharashtra"}},
            {"value": "OTHER", "labels": {"mr-IN": "इतर", "hi-IN": "अन्य", "en-IN": "Other State"}},
        ],
        "source_version_ids": ["src_q__v1"],
        "is_synthetic": False,
    }
    repo.docs["fields"]["marital_category"] = {
        "fact_key": "marital_category",
        "value_type": "enum",
        "sensitivity": "low",
        "prompts": {
            "mr-IN": "वैवाहिक स्थिती?",
            "hi-IN": "वैवाहिक स्थिति?",
            "en-IN": "Marital status?",
        },
        "help_text": {},
        "options": [
            {"value": v, "labels": {"mr-IN": v, "hi-IN": v, "en-IN": v}}
            for v in (
                "married",
                "widowed",
                "divorced",
                "abandoned_destitute",
                "single_unmarried_allowed",
                "second_unmarried_ineligible",
            )
        ],
        "source_version_ids": ["src_q__v1"],
        "is_synthetic": False,
    }
    repo.docs["eligibility_rules"]["r_sch_b"] = {
        "scheme_version_id": "sch_b__v1",
        "coverage_level": "complete",
        "source_version_id": "src_q__v1",
        "reason_code": "SCH_B_ELIGIBLE",
        "is_synthetic": False,
        "expression": {
            "node_type": "logical",
            "op": "AND",
            "children": [
                {
                    "node_type": "comparison",
                    "rule_id": "rb_state",
                    "field_key": "state_of_residence",
                    "op": "EQ",
                    "value": "MH",
                    "source_version_id": "src_q__v1",
                    "reason_code": "MH_ONLY",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "rb_marital",
                    "field_key": "marital_category",
                    "op": "IN",
                    "value": ["married", "widowed"],
                    "source_version_id": "src_q__v1",
                    "reason_code": "MARITAL_OK",
                },
            ],
        },
    }

    headers = {"Authorization": f"Bearer {token}", "X-Session-Id": _sid}

    q1 = client.get("/api/v1/eligibility/questions?locale=bn-IN", headers=headers).json()
    q_map = {q["fact_key"]: q for q in q1["questions"]}
    # residency_state collapses into canonical state_of_residence (count=2, not asked twice!)
    assert "state_of_residence" in q_map
    assert "residency_state" not in q_map
    assert q_map["state_of_residence"]["schemes_resolved_count"] == 2
    assert q_map["state_of_residence"]["category"] == "residence"
    assert q_map["state_of_residence"]["ui_control"] == "cards"
    assert q_map["marital_category"]["ui_control"] == "select"
    # 7-locale enrichment provides native Bengali help text & option labels when DB doc lacks bn-IN
    assert q_map["state_of_residence"]["help_text"] is not None
    assert "মহারাষ্ট্র" in [o["labels"].get("bn-IN") for o in q_map["state_of_residence"]["options"]]

    # Confirming state_of_residence = MH resolves BOTH sch_a (residency_state) and sch_b (state_of_residence)
    ans = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "state_of_residence",
            "action": "confirm",
            "value": "MH",
            "provenance": "user_mcq",
            "explicit_confirmation": True,
            "locale": "bn-IN",
        },
    )
    assert ans.status_code == 200
    ans_data = ans.json()
    assert len(ans_data["answered_facts"]) == 1  # No duplicate FactDocs!
    rem_keys = {q["fact_key"] for q in ans_data["questions"]}
    assert "residency_state" not in rem_keys
    assert "state_of_residence" not in rem_keys

    # Reject banking PIN / OTP strings
    pin_resp = client.post(
        "/api/v1/eligibility/answers",
        headers=headers,
        json={
            "fact_key": "course_stream_note",
            "action": "confirm",
            "value": "PIN: 4321",
            "provenance": "user_text",
            "explicit_confirmation": True,
        },
    )
    assert pin_resp.status_code == 422
