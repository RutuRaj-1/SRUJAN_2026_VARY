"""Unit tests for deterministic tri-state eligibility engine, gates, and invalidation."""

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


class _IsolatedEligibilityRepo(DocumentRepository):
    """In-memory repository enforcing citizen session isolation and catalogue collections."""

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
        }

    def get(self, collection: str, doc_id: str, context: AccessContext) -> dict[str, Any] | None:
        item = self.docs.get(collection, {}).get(doc_id)
        authorize_collection_access(
            context,
            collection,
            "read",
            record_session_id=(doc_id if collection == "sessions" else item.get("session_id") if item else None),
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
            record_session_id=(doc_id if collection == "sessions" else item.get("session_id") if item else None),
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
        for op in operations:
            authorize_collection_access(context, op.collection, "write")
        return len(operations)

    def run_transaction(self, callback: Any) -> Any:
        return callback(None)


def _seed_eligibility_catalogue(repo: _IsolatedEligibilityRepo) -> None:
    future_iso = (NOW + timedelta(days=90)).date().isoformat()
    past_iso = (NOW - timedelta(days=5)).date().isoformat()

    repo.docs["source_versions"]["src_verified__v1"] = {
        "source_id": "src_verified",
        "version": 1,
        "url": "https://mahadbt.maharashtra.gov.in/",
        "publisher": "Government of Maharashtra",
        "document_title": "Verified Eligibility Guidelines",
        "evidence_locator": "section-3",
        "checksum": "abc1234567890abcdef1234567890abcd",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "reviewer_mh_1",
        "effective_to": future_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }
    repo.docs["source_versions"]["src_expired__v1"] = {
        "source_id": "src_expired",
        "version": 1,
        "url": "https://sjsa.maharashtra.gov.in/",
        "publisher": "Expired Source",
        "document_title": "Outdated Guidelines",
        "evidence_locator": "sec-1",
        "checksum": "exp1234567890abcdef1234567890abcd",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "reviewer_mh_1",
        "effective_to": past_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }

    # 1. Complex WORKFLOW_READY scheme exercising ALL 12 operators:
    # AND, OR, NOT, EQ, NEQ, IN, NOT_IN, LT, LTE, GT, GTE, BETWEEN
    repo.docs["schemes"]["scheme_all_ops"] = {
        "canonical_slug": "scheme-all-operators",
        "primary_domain_id": "women_empowerment",
        "secondary_tags": ["test"],
        "beneficiary_type": "woman",
        "active_version_id": "scheme_all_ops__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["scheme_all_ops__v1"] = {
        "scheme_id": "scheme_all_ops",
        "revision": 1,
        "official_name": "Maharashtra Comprehensive Operator Scheme",
        "aliases": {},
        "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
        "beneficiary_type": "woman",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "official_portal",
        "official_url": "https://mahadbt.maharashtra.gov.in/",
        "benefit": {
            "benefit_type": "direct_cash",
            "amount_inr": 1500.0,
            "amount_description": {"en-IN": "INR 1,500 monthly"},
            "recurring": True,
        },
        "effective_to": future_iso,
        "issuing_authority": "WCD Maharashtra",
        "source_version_ids": ["src_verified__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }
    repo.docs["eligibility_rules"]["rule_all_ops_v1"] = {
        "scheme_version_id": "scheme_all_ops__v1",
        "coverage_level": "complete",
        "source_version_id": "src_verified__v1",
        "reason_code": "COMPREHENSIVE_ELIGIBILITY",
        "is_synthetic": False,
        "expression": {
            "node_type": "logical",
            "op": "AND",
            "children": [
                {
                    "node_type": "comparison",
                    "rule_id": "r_state_eq",
                    "field_key": "residency_state",
                    "op": "EQ",
                    "value": "MH",
                    "source_version_id": "src_verified__v1",
                    "reason_code": "MH_DOMICILE_REQUIRED",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_citizen_neq",
                    "field_key": "employment_sector",
                    "op": "NEQ",
                    "value": "REGULAR_GOVT",
                    "source_version_id": "src_verified__v1",
                    "reason_code": "NO_REGULAR_GOVT_JOB",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_age_between",
                    "field_key": "age_years",
                    "op": "BETWEEN",
                    "value": 21,
                    "max_value": 65,
                    "source_version_id": "src_verified__v1",
                    "reason_code": "AGE_21_TO_65",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_income_lte",
                    "field_key": "family_annual_income_inr",
                    "op": "LTE",
                    "value": 250000,
                    "units": "INR",
                    "source_version_id": "src_verified__v1",
                    "reason_code": "INCOME_WITHIN_2_5L",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_tax_lt",
                    "field_key": "income_tax_paid_inr",
                    "op": "LT",
                    "value": 1,
                    "units": "INR",
                    "source_version_id": "src_verified__v1",
                    "reason_code": "NON_TAXPAYER",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_residency_gte",
                    "field_key": "mh_residence_years",
                    "op": "GTE",
                    "value": 15,
                    "source_version_id": "src_verified__v1",
                    "reason_code": "RESIDENCE_15_YRS",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_marks_gt",
                    "field_key": "bank_seed_score",
                    "op": "GT",
                    "value": 0,
                    "source_version_id": "src_verified__v1",
                    "reason_code": "POSITIVE_DBT_STATUS",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_cat_in",
                    "field_key": "marital_status",
                    "op": "IN",
                    "value": ["married", "widow", "divorced", "unmarried_single"],
                    "source_version_id": "src_verified__v1",
                    "reason_code": "ELIGIBLE_MARITAL_GROUP",
                },
                {
                    "node_type": "comparison",
                    "rule_id": "r_excl_notin",
                    "field_key": "excluded_role_code",
                    "op": "NOT_IN",
                    "value": ["MP", "MLA", "CORP_BOARD_CHAIR"],
                    "source_version_id": "src_verified__v1",
                    "reason_code": "NOT_ELECTED_OFFICIAL",
                },
                {
                    "node_type": "logical",
                    "op": "NOT",
                    "children": [
                        {
                            "node_type": "comparison",
                            "rule_id": "r_other_scheme",
                            "field_key": "receiving_competing_cash_benefit",
                            "op": "EQ",
                            "value": True,
                            "source_version_id": "src_verified__v1",
                            "reason_code": "NO_COMPETING_BENEFIT",
                        }
                    ],
                },
                {
                    "node_type": "logical",
                    "op": "OR",
                    "children": [
                        {
                            "node_type": "comparison",
                            "rule_id": "r_fresh_track",
                            "field_key": "application_type",
                            "op": "EQ",
                            "value": "fresh",
                            "source_version_id": "src_verified__v1",
                            "reason_code": "FRESH_TRACK",
                        },
                        {
                            "node_type": "logical",
                            "op": "AND",
                            "children": [
                                {
                                    "node_type": "comparison",
                                    "rule_id": "r_renew_track",
                                    "field_key": "application_type",
                                    "op": "EQ",
                                    "value": "renewal",
                                    "source_version_id": "src_verified__v1",
                                    "reason_code": "RENEWAL_TRACK",
                                },
                                {
                                    "node_type": "comparison",
                                    "rule_id": "r_ekyc_done",
                                    "field_key": "annual_ekyc_completed",
                                    "op": "EQ",
                                    "value": True,
                                    "source_version_id": "src_verified__v1",
                                    "reason_code": "RENEWAL_EKYC_VERIFIED",
                                },
                            ],
                        },
                    ],
                },
            ],
        },
    }

    # 2. Stale/expired/discovery-only schemes that MUST be skipped cleanly
    repo.docs["schemes"]["scheme_stale"] = {
        "canonical_slug": "scheme-stale",
        "primary_domain_id": "social_welfare",
        "beneficiary_type": "senior_citizen",
        "active_version_id": "scheme_stale__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["scheme_stale__v1"] = {
        "scheme_id": "scheme_stale",
        "revision": 1,
        "official_name": "Stale Scheme",
        "jurisdiction": {"level": "central", "state_codes": [], "district_codes": []},
        "beneficiary_type": "senior_citizen",
        "coverage_status": "STALE",
        "coverage_level": "partial",
        "application_channel": "offline",
        "benefit": {"benefit_type": "pension", "recurring": True},
        "issuing_authority": "Authority",
        "source_version_ids": ["src_verified__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }

    repo.docs["schemes"]["scheme_expired_src"] = {
        "canonical_slug": "scheme-expired-source",
        "primary_domain_id": "education",
        "beneficiary_type": "student",
        "active_version_id": "scheme_expired_src__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["scheme_expired_src__v1"] = {
        "scheme_id": "scheme_expired_src",
        "revision": 1,
        "official_name": "Expired Source Scheme",
        "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
        "beneficiary_type": "student",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "official_portal",
        "official_url": "https://mahadbt.maharashtra.gov.in/",
        "benefit": {"benefit_type": "scholarship", "recurring": True},
        "effective_to": future_iso,
        "issuing_authority": "Authority",
        "source_version_ids": ["src_expired__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }


def _make_client() -> tuple[TestClient, _IsolatedEligibilityRepo, str, str, str]:
    repo = _IsolatedEligibilityRepo()
    _seed_eligibility_catalogue(repo)
    app = create_app(Settings(app_env="test"))
    app.state.firestore_manager._client = object()  # type: ignore[attr-defined]
    app.state.firestore_manager._repo_override = repo  # type: ignore[attr-defined]

    from app.api.v1 import eligibility as elig_api, sessions as sessions_api
    from app.services.eligibility import EligibilityEvaluationService
    from app.services.session_service import GuestSessionService

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[elig_api.get_eligibility_service] = lambda: EligibilityEvaluationService(repo)

    client = TestClient(app)
    s1 = client.post(
        "/api/v1/sessions",
        json={"locale": "en-IN", "voice_output_enabled": False, "consent_accepted": True},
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
        json={
            "candidate_scheme_ids": ["scheme_all_ops", "scheme_stale", "scheme_expired_src"],
            "candidate_scheme_version_ids": ["scheme_all_ops__v1"],
        },
    )
    return client, repo, sid, tok, other_tok


def _seed_fact(
    repo: _IsolatedEligibilityRepo,
    session_id: str,
    fact_id: str,
    key: str,
    val: Any,
    vtype: str,
    *,
    confirmed: bool = True,
) -> None:
    repo.docs["facts"][fact_id] = {
        "session_id": session_id,
        "owner_id": None,
        "fact_key": key,
        "value": val,
        "value_type": vtype,
        "units": "INR" if "inr" in key else None,
        "provenance": "user_text" if confirmed else "system_inferred",
        "confirmed": confirmed,
        "confirmed_at": NOW.isoformat() if confirmed else None,
        "updated_at": NOW.isoformat(),
    }


def _seed_passing_facts(repo: _IsolatedEligibilityRepo, sid: str) -> None:
    facts: list[tuple[str, str, Any, str]] = [
        ("f_state", "residency_state", "MH", "string"),
        ("f_emp", "employment_sector", "PRIVATE", "string"),
        ("f_age", "age_years", 21, "integer"),  # Exact lower inclusive BETWEEN boundary!
        ("f_inc", "family_annual_income_inr", 250000, "integer"),  # Exact upper inclusive LTE boundary!
        ("f_tax", "income_tax_paid_inr", 0, "integer"),  # LT 1
        ("f_res", "mh_residence_years", 15, "integer"),  # Exact GTE 15 boundary!
        ("f_dbt", "bank_seed_score", 1, "integer"),  # GT 0
        ("f_mar", "marital_status", "married", "string"),
        ("f_exc", "excluded_role_code", "NONE", "string"),
        ("f_oth", "receiving_competing_cash_benefit", False, "boolean"),
        ("f_app", "application_type", "fresh", "string"),
        # Note: annual_ekyc_completed intentionally MISSING -> OR(fresh=PASS, AND(renewal, unknown)) MUST still PASS!
    ]
    for fid, key, val, vt in facts:
        _seed_fact(repo, sid, fid, key, val, vt, confirmed=True)


def test_tristate_all_operators_boundaries_doc_independence_and_cross_session_auth() -> None:
    client, repo, sid, tok, other_tok = _make_client()

    # Cross-session & missing auth checks
    assert client.post("/api/v1/eligibility/evaluate", json={}).status_code == 401
    assert (
        client.post(
            "/api/v1/eligibility/evaluate",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
            json={},
        ).status_code
        == 403
    )

    # Seed passing boundary facts + a MISSING document check (proving doc readiness stays separate!)
    _seed_passing_facts(repo, sid)
    repo.docs["document_checks"]["doc_1"] = {
        "session_id": sid,
        "document_type_id": "domicile_cert",
        "status": "NOT_PROVIDED",
        "reported_available": False,
        "extracted_fields": {},
        "confirmed_fields": {},
        "mismatch_notes": [],
        "is_synthetic_sample": False,
        "updated_at": NOW.isoformat(),
    }

    resp = client.post(
        "/api/v1/eligibility/evaluate",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={},
    )
    assert resp.status_code == 200
    body = resp.json()

    # Stale & expired-source candidates skipped cleanly
    skipped_reasons = {s["scheme_id"]: s["reason"] for s in body["skipped_candidates"]}
    assert skipped_reasons == {
        "scheme_stale": "stale_or_unpublished",
        "scheme_expired_src": "unapproved_source",
    }

    assert len(body["assessments"]) == 1
    ev = body["assessments"][0]
    assert ev["scheme_id"] == "scheme_all_ops"
    assert ev["scheme_version_id"] == "scheme_all_ops__v1"
    assert ev["overall_status"] == "PASS"
    assert ev["missing_facts"] == []
    assert ev["failed_conditions"] == []
    assert len(ev["satisfied_conditions"]) == 11
    assert "Document readiness is evaluated separately" in body["disclaimer"]

    # Boundary FAIL check: age = 66 (> 65 max BETWEEN) & income = 250001 (> 250000 LTE) + NOT inversion
    repo.docs["facts"]["f_age"]["value"] = 66
    repo.docs["facts"]["f_age"]["updated_at"] = (NOW + timedelta(seconds=5)).isoformat()
    repo.docs["facts"]["f_inc"]["value"] = 250001
    repo.docs["facts"]["f_inc"]["updated_at"] = (NOW + timedelta(seconds=5)).isoformat()
    repo.docs["facts"]["f_oth"]["value"] = True
    repo.docs["facts"]["f_oth"]["updated_at"] = (NOW + timedelta(seconds=5)).isoformat()

    resp2 = client.post(
        "/api/v1/eligibility/evaluate",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={},
    )
    assert resp2.status_code == 200
    body2 = resp2.json()
    # Prior PASS evaluation invalidated cleanly due to facts_changed!
    assert body2["invalidated_evaluation_ids"] == [ev["evaluation_id"]]
    assert repo.docs["evaluations"][ev["evaluation_id"]]["is_valid"] is False
    assert repo.docs["evaluations"][ev["evaluation_id"]]["invalidated_reason"] == "facts_changed"

    ev2 = body2["assessments"][0]
    assert ev2["overall_status"] == "FAIL"
    failed_keys = {c["field_key"] for c in ev2["failed_conditions"]}
    assert failed_keys == {
        "age_years",
        "family_annual_income_inr",
        "receiving_competing_cash_benefit",
    }


def test_unconfirmed_contradictory_missing_and_version_change_invalidation() -> None:
    client, repo, sid, tok, _ = _make_client()

    # Seed ONLY unconfirmed AI-inferred facts + missing age -> MUST return UNKNOWN, never PASS or FAIL!
    _seed_fact(repo, sid, "f_u1", "residency_state", "MH", "string", confirmed=False)
    _seed_fact(repo, sid, "f_u2", "family_annual_income_inr", 100000, "integer", confirmed=False)
    _seed_fact(repo, sid, "f_emp", "employment_sector", "PRIVATE", "string", confirmed=True)

    resp = client.post(
        "/api/v1/eligibility/evaluate",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={"scheme_ids": ["scheme_all_ops"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert set(body["unconfirmed_facts_ignored"]) == {
        "residency_state",
        "family_annual_income_inr",
    }
    ev = body["assessments"][0]
    assert ev["overall_status"] == "UNKNOWN"
    missing_keys = {m["field_key"] for m in ev["missing_facts"]}
    assert "residency_state" in missing_keys
    assert "family_annual_income_inr" in missing_keys
    assert "age_years" in missing_keys

    # Confirm state=MH, PLUS inject a contradictory second confirmed fact residency_state=KA -> UNKNOWN!
    _seed_passing_facts(repo, sid)
    _seed_fact(repo, sid, "f_state_conflict", "residency_state", "KA", "string", confirmed=True)

    resp_conflict = client.post(
        "/api/v1/eligibility/evaluate",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={"scheme_ids": ["scheme_all_ops"]},
    )
    assert resp_conflict.status_code == 200
    body_c = resp_conflict.json()
    assert body_c["contradictory_fact_keys"] == ["residency_state"]
    assert body_c["assessments"][0]["overall_status"] == "UNKNOWN"
    assert body_c["assessments"][0]["contradictory_fields"] == ["residency_state"]

    # Resolve conflict by removing conflicting fact -> PASS cleanly
    repo.docs["facts"].pop("f_state_conflict")
    resp_clean = client.post(
        "/api/v1/eligibility/evaluate",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={"scheme_ids": ["scheme_all_ops"]},
    )
    assert resp_clean.status_code == 200
    clean_ev = resp_clean.json()["assessments"][0]
    assert clean_ev["overall_status"] == "PASS"

    # Simulate publishing revision 2 on scheme_all_ops -> prior v1 evaluation MUST invalidate!
    repo.docs["scheme_versions"]["scheme_all_ops__v2"] = {
        **deepcopy(repo.docs["scheme_versions"]["scheme_all_ops__v1"]),
        "revision": 2,
    }
    repo.docs["eligibility_rules"]["rule_all_ops_v2"] = {
        **deepcopy(repo.docs["eligibility_rules"]["rule_all_ops_v1"]),
        "scheme_version_id": "scheme_all_ops__v2",
    }
    repo.docs["schemes"]["scheme_all_ops"]["active_version_id"] = "scheme_all_ops__v2"

    resp_v2 = client.post(
        "/api/v1/eligibility/evaluate",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
        json={"scheme_ids": ["scheme_all_ops"]},
    )
    assert resp_v2.status_code == 200
    body_v2 = resp_v2.json()
    assert clean_ev["evaluation_id"] in body_v2["invalidated_evaluation_ids"]
    assert (
        repo.docs["evaluations"][clean_ev["evaluation_id"]]["invalidated_reason"]
        == "scheme_version_changed"
    )
    assert body_v2["assessments"][0]["scheme_version_id"] == "scheme_all_ops__v2"
    assert body_v2["assessments"][0]["revision"] == 2
