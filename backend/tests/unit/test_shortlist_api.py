"""Unit tests for personalized scheme shortlisting, ranking, selection, and stale checks."""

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


class _IsolatedShortlistRepo(DocumentRepository):
    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "sessions": {},
            "facts": {},
            "evaluations": {},
            "schemes": {},
            "scheme_versions": {},
            "scheme_localizations": {},
            "source_versions": {},
            "eligibility_rules": {},
            "document_types": {},
            "document_groups": {},
            "document_group_members": {},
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


def _seed_shortlist_fixtures(repo: _IsolatedShortlistRepo) -> None:
    future_iso = (NOW + timedelta(days=90)).date().isoformat()
    repo.docs["source_versions"]["src_sl__v1"] = {
        "source_id": "src_sl",
        "version": 1,
        "url": "https://mahadbt.maharashtra.gov.in/",
        "publisher": "Government of Maharashtra",
        "document_title": "Verified Shortlist Policy",
        "evidence_locator": "sec-1",
        "checksum": "abcd1234abcd1234abcd1234abcd1234",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "rev_1",
        "effective_to": future_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }

    repo.docs["document_types"]["doc_income"] = {
        "code": "income_certificate",
        "labels": _loc("उत्पन्न प्रमाणपत्र", "आय प्रमाणपत्र", "Income Certificate"),
        "issuer": "Tahsildar",
        "source_version_ids": ["src_sl__v1"],
        "is_synthetic": False,
    }

    def add_scheme(
        sid: str,
        domain: str,
        name: str,
        mr_name: str,
        level: str,
        states: list[str],
        channel: str,
        rule_expr: dict[str, Any],
        *,
        status_cov: str = "WORKFLOW_READY",
        amount: float | None = 12000.0,
    ) -> None:
        sv = f"{sid}__v1"
        repo.docs["schemes"][sid] = {
            "canonical_slug": sid,
            "primary_domain_id": domain,
            "secondary_tags": ["scholarship"] if domain == "education" else ["pension"],
            "beneficiary_type": "student" if domain == "education" else "senior_citizen",
            "active_version_id": sv,
            "is_synthetic": False,
        }
        repo.docs["scheme_versions"][sv] = {
            "scheme_id": sid,
            "revision": 1,
            "official_name": name,
            "jurisdiction": {"level": level, "state_codes": states, "district_codes": []},
            "beneficiary_type": "student" if domain == "education" else "senior_citizen",
            "coverage_status": status_cov,
            "coverage_level": "complete" if status_cov == "WORKFLOW_READY" else "partial",
            "application_channel": channel,
            "official_url": "https://mahadbt.maharashtra.gov.in/",
            "benefit": {
                "benefit_type": "scholarship",
                "amount_inr": amount,
                "amount_description": _loc(mr_name, name, f"{name} benefit"),
                "recurring": True,
            },
            "effective_to": future_iso,
            "issuing_authority": "Authority",
            "source_version_ids": ["src_sl__v1"],
            "published_at": NOW.isoformat(),
            "is_immutable": True,
            "is_synthetic": False,
        }
        for lc, tt in (("mr-IN", mr_name), ("hi-IN", name), ("en-IN", name)):
            repo.docs["scheme_localizations"][f"{sv}__{lc}"] = {
                "scheme_version_id": sv,
                "locale": lc,
                "title": tt,
                "summary": f"{tt} summary",
                "eligibility_overview": f"{tt} overview",
                "important_notes": [],
                "source_version_ids": ["src_sl__v1"],
                "is_synthetic": False,
            }
        repo.docs["eligibility_rules"][f"rule_{sid}"] = {
            "scheme_version_id": sv,
            "coverage_level": "complete",
            "source_version_id": "src_sl__v1",
            "reason_code": f"ELIG_{sid.upper()}",
            "is_synthetic": False,
            "expression": rule_expr,
        }
        repo.docs["document_groups"][f"grp_{sid}"] = {
            "scheme_version_id": sv,
            "title": _loc("उत्पन्न पुरावा", "आय प्रमाण", "Income Proof"),
            "min_required": 1,
            "source_version_id": "src_sl__v1",
            "is_mandatory": True,
            "is_synthetic": False,
        }
        repo.docs["document_group_members"][f"mem_{sid}"] = {
            "group_id": f"grp_{sid}",
            "document_type_id": "doc_income",
            "is_preferred": True,
            "notes": {},
            "is_synthetic": False,
        }

    # 1. PASS MH Education scheme (should rank #1 inside eligible!)
    add_scheme(
        "sch_pass_mh_edu",
        "education",
        "Maharashtra Tuition Fee Scholarship",
        "महाराष्ट्र शिक्षण शुल्क शिष्यवृत्ती",
        "state",
        ["MH"],
        "official_portal",
        {
            "node_type": "comparison",
            "rule_id": "r_p1",
            "field_key": "residency_state",
            "op": "EQ",
            "value": "MH",
            "source_version_id": "src_sl__v1",
            "reason_code": "MH_DOMICILE",
        },
    )
    # 2. PASS Central scheme (lower rank than MH Education when session domain=education & state=MH)
    add_scheme(
        "sch_pass_central",
        "social_welfare",
        "Central Pension Grant",
        "केंद्रीय पेन्शन योजना",
        "central",
        [],
        "bank",
        {
            "node_type": "comparison",
            "rule_id": "r_p2",
            "field_key": "residency_state",
            "op": "EQ",
            "value": "MH",
            "source_version_id": "src_sl__v1",
            "reason_code": "MH_RESIDENT",
        },
    )
    # 3. UNKNOWN scheme (requires missing annual_income)
    add_scheme(
        "sch_unknown_edu",
        "education",
        "Merit Means Scholarship",
        "गुणवत्ता व उत्पन्न शिष्यवृत्ती",
        "state",
        ["MH"],
        "official_portal",
        {
            "node_type": "comparison",
            "rule_id": "r_unk",
            "field_key": "family_annual_income_inr",
            "op": "LTE",
            "value": 250000,
            "source_version_id": "src_sl__v1",
            "reason_code": "INCOME_2_5L",
        },
    )
    # 4. FAIL scheme (requires age >= 65, fact will be 22)
    add_scheme(
        "sch_fail_sw",
        "social_welfare",
        "Senior Pension",
        "ज्येष्ठ पेन्शन",
        "state",
        ["MH"],
        "offline",
        {
            "node_type": "comparison",
            "rule_id": "r_fail",
            "field_key": "age_years",
            "op": "GTE",
            "value": 65,
            "source_version_id": "src_sl__v1",
            "reason_code": "AGE_65_PLUS",
        },
    )
    # 5. Stale scheme (cannot be selected)
    add_scheme(
        "sch_stale_x",
        "education",
        "Stale Scheme",
        "जुनी योजना",
        "state",
        ["MH"],
        "offline",
        {
            "node_type": "comparison",
            "rule_id": "r_st",
            "field_key": "residency_state",
            "op": "EQ",
            "value": "MH",
            "source_version_id": "src_sl__v1",
            "reason_code": "STALE_RULE",
        },
        status_cov="STALE",
    )


def _make_shortlist_client() -> tuple[TestClient, _IsolatedShortlistRepo, str, str, str]:
    repo = _IsolatedShortlistRepo()
    _seed_shortlist_fixtures(repo)
    app = create_app(Settings(app_env="test"))
    app.state.firestore_manager._client = object()  # type: ignore[attr-defined]
    app.state.firestore_manager._repo_override = repo  # type: ignore[attr-defined]

    from app.api.v1 import eligibility as elig_api, schemes as sch_api, sessions as sessions_api
    from app.services.eligibility import EligibilityEvaluationService
    from app.services.session_service import GuestSessionService
    from app.services.shortlist import SchemeShortlistService

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[elig_api.get_eligibility_service] = lambda: EligibilityEvaluationService(repo)
    app.dependency_overrides[sch_api.get_shortlist_service] = lambda: SchemeShortlistService(repo)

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
        json={
            "confirmed_need_query": "Maharashtra Tuition Fee Scholarship",
            "confirmed_domain_id": "education",
            "confirmed_state_code": "MH",
            "candidate_scheme_ids": [
                "sch_pass_central",
                "sch_pass_mh_edu",
                "sch_unknown_edu",
                "sch_fail_sw",
            ],
        },
    )

    repo.docs["facts"][f"f_{sid}_state"] = {
        "session_id": sid,
        "owner_id": None,
        "fact_key": "residency_state",
        "value": "MH",
        "value_type": "string",
        "provenance": "user_mcq",
        "confirmed": True,
        "confirmed_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    }
    repo.docs["facts"][f"f_{sid}_age"] = {
        "session_id": sid,
        "owner_id": None,
        "fact_key": "age_years",
        "value": 22,
        "value_type": "integer",
        "provenance": "user_text",
        "confirmed": True,
        "confirmed_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    }
    return client, repo, sid, tok, other_tok


def test_shortlist_categorization_ranking_localization_and_auth() -> None:
    client, _, sid, tok, other_tok = _make_shortlist_client()

    assert client.get("/api/v1/schemes/shortlist").status_code == 401
    assert (
        client.get(
            "/api/v1/schemes/shortlist",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
        ).status_code
        == 403
    )

    res = client.get(
        "/api/v1/schemes/shortlist?locale=mr-IN",
        headers={"Authorization": f"Bearer {tok}", "X-Session-Id": sid},
    )
    assert res.status_code == 200
    body = res.json()

    assert body["counts"] == {
        "eligible": 2,
        "potentially_eligible": 1,
        "unmet": 1,
        "total": 4,
    }
    # Ranking: MH Education ranked ahead of Central Social Welfare inside eligible!
    eligible_ids = [item["scheme_id"] for item in body["eligible"]]
    assert eligible_ids == ["sch_pass_mh_edu", "sch_pass_central"]
    assert body["eligible"][0]["localized_title"] == "महाराष्ट्र शिक्षण शुल्क शिष्यवृत्ती"
    assert body["eligible"][0]["document_requirements"][0]["document_labels"] == [
        "उत्पन्न प्रमाणपत्र"
    ]
    assert body["potentially_eligible"][0]["scheme_id"] == "sch_unknown_edu"
    assert body["potentially_eligible"][0]["missing_facts"][0]["field_key"] == "family_annual_income_inr"
    assert body["unmet"][0]["scheme_id"] == "sch_fail_sw"
    assert "प्राथमिक पात्र योजना" in body["voice_summary_text"]


def test_select_scheme_routing_version_validation_and_outdated_refresh() -> None:
    client, repo, sid, tok, other_tok = _make_shortlist_client()
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # Initial shortlist builds baseline evaluations
    sl1 = client.get("/api/v1/schemes/shortlist?locale=en-IN", headers=headers).json()
    pass_eval_id = sl1["eligible"][0]["evaluation_id"]

    # Mutate confirmed fact (age -> 68) -> GET /shortlist MUST detect outdated evaluation & recategorize sch_fail_sw -> PASS!
    repo.docs["facts"][f"f_{sid}_age"]["value"] = 68
    repo.docs["facts"][f"f_{sid}_age"]["updated_at"] = (NOW + timedelta(seconds=10)).isoformat()

    sl2 = client.get("/api/v1/schemes/shortlist?locale=en-IN", headers=headers).json()
    assert sl2["refreshed_due_to_stale"] is True
    assert pass_eval_id in sl2["invalidated_evaluation_ids"]
    assert sl2["counts"]["eligible"] == 3
    assert sl2["counts"]["unmet"] == 0

    # Cross-session selection blocked
    assert (
        client.post(
            "/api/v1/schemes/select",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
            json={"scheme_id": "sch_pass_mh_edu"},
        ).status_code
        == 403
    )

    # Stale scheme or mismatched version blocked (422)
    assert (
        client.post(
            "/api/v1/schemes/select",
            headers=headers,
            json={"scheme_id": "sch_stale_x"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/schemes/select",
            headers=headers,
            json={"scheme_id": "sch_pass_mh_edu", "scheme_version_id": "sch_pass_mh_edu__v99"},
        ).status_code
        == 422
    )

    # Selecting PASS scheme unlocks /apply & persists to session
    sel_pass = client.post(
        "/api/v1/schemes/select",
        headers=headers,
        json={"scheme_id": "sch_pass_mh_edu", "scheme_version_id": "sch_pass_mh_edu__v1"},
    )
    assert sel_pass.status_code == 200
    assert sel_pass.json()["can_proceed_to_apply"] is True
    assert sel_pass.json()["next_recommended_route"] == "/apply"
    assert repo.docs["sessions"][sid]["selected_scheme_id"] == "sch_pass_mh_edu"
    assert repo.docs["sessions"][sid]["selected_scheme_version_id"] == "sch_pass_mh_edu__v1"

    # Selecting UNKNOWN scheme directs to /eligibility clarification
    sel_unk = client.post(
        "/api/v1/schemes/select",
        headers=headers,
        json={"scheme_id": "sch_unknown_edu"},
    )
    assert sel_unk.status_code == 200
    assert sel_unk.json()["can_proceed_to_apply"] is False
    assert sel_unk.json()["requires_eligibility_clarification"] is True
    assert sel_unk.json()["next_recommended_route"] == "/eligibility"
