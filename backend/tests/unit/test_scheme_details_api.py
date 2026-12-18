"""Unit tests for GET /api/v1/schemes/{scheme_id}/details (Prompt 18)."""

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


class _IsolatedDetailsRepo(DocumentRepository):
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
            "application_steps": {},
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


def _seed_details_catalogue(repo: _IsolatedDetailsRepo) -> None:
    future_iso = (NOW + timedelta(days=90)).date().isoformat()
    past_iso = (NOW - timedelta(days=3)).date().isoformat()

    repo.docs["source_versions"]["src_det__v1"] = {
        "source_id": "src_det",
        "version": 1,
        "url": "https://mahadbt.maharashtra.gov.in/",
        "publisher": "Directorate of Higher Education MH",
        "document_title": "Official Scheme GR & Guidelines",
        "evidence_locator": "GR-2026-SEC-4",
        "checksum": "abcd1234abcd1234abcd1234abcd1234",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "rev_mh",
        "effective_to": future_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }

    # Main candidate WORKFLOW_READY scheme with incomplete deadline/timeline/contact + conditional doc groups
    repo.docs["schemes"]["sch_rcsm"] = {
        "canonical_slug": "sch-rcsm",
        "primary_domain_id": "education",
        "beneficiary_type": "student",
        "active_version_id": "sch_rcsm__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["sch_rcsm__v1"] = {
        "scheme_id": "sch_rcsm",
        "revision": 2,
        "official_name": "Rajarshi Shahu Tuition Fee Scheme",
        "aliases": _loc(["शाहू शिष्यवृत्ती"], ["शाहू छात्रवृत्ति"], ["Shahu EBC"]),
        "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
        "beneficiary_type": "student",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "official_portal",
        "official_url": "https://mahadbt.maharashtra.gov.in/",
        "benefit": {
            "benefit_type": "tuition_reimbursement",
            "amount_inr": None,  # Unavailable fixed INR amount -> must NOT fabricate
            "amount_description": _loc("५०% शिक्षण शुल्क", "50% शिक्षण शुल्क", "50% CAP tuition fee waiver"),
            "recurring": True,
        },
        "effective_to": future_iso,
        "application_deadline": None,  # Intentionally missing -> must stay None
        "processing_time_text": {},  # Intentionally empty -> processing_timeline=None
        "issuing_authority": "Directorate of Higher Education, Maharashtra",
        "source_version_ids": ["src_det__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }
    for lc, title, summ in (
        ("mr-IN", "राजर्षी शाहू शुल्क शिष्यवृत्ती", "CAP प्रवेशित विद्यार्थ्यांसाठी शुल्क प्रतिपूर्ती."),
        ("hi-IN", "राजर्षि शाहू शुल्क छात्रवृत्ति", "CAP छात्रों के लिए शुल्क प्रतिपूर्ति।"),
        ("en-IN", "Rajarshi Shahu Fee Scholarship", "Tuition fee reimbursement for CAP regular students."),
    ):
        repo.docs["scheme_localizations"][f"sch_rcsm__v1__{lc}"] = {
            "scheme_version_id": "sch_rcsm__v1",
            "locale": lc,
            "title": title,
            "summary": summ,
            "eligibility_overview": "Maharashtra domicile and no dual government scholarship.",
            "important_notes": ["Verify portal notification for current academic cycle."],
            "source_version_ids": ["src_det__v1"],
            "reviewed_at": NOW.isoformat(),
            "is_synthetic": False,
        }

    repo.docs["eligibility_rules"]["rule_rcsm"] = {
        "scheme_version_id": "sch_rcsm__v1",
        "coverage_level": "complete",
        "source_version_id": "src_det__v1",
        "reason_code": "RCSM_RULES",
        "is_synthetic": False,
        "expression": {
            "node_type": "logical",
            "op": "AND",
            "children": [
                {
                    "node_type": "comparison",
                    "rule_id": "r_dom",
                    "field_key": "residency_state",
                    "op": "EQ",
                    "value": "MH",
                    "source_version_id": "src_det__v1",
                    "reason_code": "MH_DOMICILE",
                },
                {
                    "node_type": "logical",
                    "op": "NOT",
                    "children": [
                        {
                            "node_type": "comparison",
                            "rule_id": "r_excl",
                            "field_key": "receiving_other_scholarship",
                            "op": "EQ",
                            "value": True,
                            "source_version_id": "src_det__v1",
                            "reason_code": "NO_DUAL_SCHOLARSHIP",
                        }
                    ],
                },
            ],
        },
    }

    # Document types & 3 groups (Mandatory, Fresh-only CAP confirmed, Gap conditional unconfirmed)
    repo.docs["document_types"]["dt_dom"] = {
        "code": "mh_domicile",
        "labels": _loc("अधिवास दाखला", "अधिवास प्रमाणपत्र", "Maharashtra Domicile Certificate"),
        "issuer": "Tahsildar / SDO",
        "validity_days": None,
        "source_version_ids": ["src_det__v1"],
        "is_synthetic": False,
    }
    repo.docs["document_types"]["dt_cap"] = {
        "code": "cap_letter",
        "labels": _loc("CAP वाटप पत्र", "CAP आवंटन पत्र", "CAP Seat Allotment Letter"),
        "issuer": "CET Cell",
        "source_version_ids": ["src_det__v1"],
        "is_synthetic": False,
    }
    repo.docs["document_types"]["dt_gap"] = {
        "code": "gap_affidavit",
        "labels": _loc("गॅप प्रतिज्ञापत्र", "गैप शपथ पत्र", "Gap Certificate Affidavit"),
        "issuer": "Executive Magistrate",
        "source_version_ids": ["src_det__v1"],
        "is_synthetic": False,
    }

    repo.docs["document_groups"]["grp_dom"] = {
        "scheme_version_id": "sch_rcsm__v1",
        "title": _loc("अधिवास प्रमाणपत्र", "अधिवास प्रमाणपत्र", "Domicile Proof"),
        "min_required": 1,
        "condition_expression": None,
        "source_version_id": "src_det__v1",
        "is_mandatory": True,
        "is_synthetic": False,
    }
    repo.docs["document_groups"]["grp_cap_fresh"] = {
        "scheme_version_id": "sch_rcsm__v1",
        "title": _loc("CAP प्रवेश पत्र", "CAP प्रवेश पत्र", "CAP Allotment (Fresh Only)"),
        "min_required": 1,
        "condition_expression": {
            "node_type": "comparison",
            "rule_id": "c_fresh",
            "field_key": "application_type",
            "op": "EQ",
            "value": "fresh",
            "source_version_id": "src_det__v1",
            "reason_code": "FRESH_CAP_DOC",
        },
        "source_version_id": "src_det__v1",
        "is_mandatory": False,
        "is_synthetic": False,
    }
    repo.docs["document_groups"]["grp_gap_cond"] = {
        "scheme_version_id": "sch_rcsm__v1",
        "title": _loc("गॅप प्रमाणपत्र", "गैप प्रमाणपत्र", "Gap Affidavit (If Applicable)"),
        "min_required": 1,
        "condition_expression": {
            "node_type": "comparison",
            "rule_id": "c_gap",
            "field_key": "has_gap_year",
            "op": "EQ",
            "value": True,
            "source_version_id": "src_det__v1",
            "reason_code": "GAP_YEAR_DOC",
        },
        "source_version_id": "src_det__v1",
        "is_mandatory": False,
        "is_synthetic": False,
    }
    for gid, dtid in (
        ("grp_dom", "dt_dom"),
        ("grp_cap_fresh", "dt_cap"),
        ("grp_gap_cond", "dt_gap"),
    ):
        repo.docs["document_group_members"][f"mem_{gid}"] = {
            "group_id": gid,
            "document_type_id": dtid,
            "is_preferred": True,
            "notes": {},
            "is_synthetic": False,
        }

    # Portal deep link via ApplicationStepDoc
    repo.docs["application_steps"]["step_rcsm_1"] = {
        "parent_type": "scheme_version",
        "parent_id": "sch_rcsm__v1",
        "step_number": 1,
        "title": _loc("नोंदणी", "पंजीकरण", "Register on MahaDBT"),
        "description": _loc("नोंदणी करा", "पंजीकरण करें", "Create applicant profile"),
        "completion_criteria": _loc("पूर्ण", "पूर्ण", "Registered"),
        "official_deep_link": "https://mahadbt.maharashtra.gov.in/Login/Login",
        "source_version_id": "src_det__v1",
        "is_synthetic": False,
    }

    # Non-candidate scheme (associated with NO session -> 403)
    repo.docs["schemes"]["sch_other_not_candidate"] = {
        "canonical_slug": "sch-other",
        "primary_domain_id": "energy_ev",
        "beneficiary_type": "household",
        "active_version_id": "sch_other__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["sch_other__v1"] = {
        "scheme_id": "sch_other_not_candidate",
        "revision": 1,
        "official_name": "Other Scheme",
        "jurisdiction": {"level": "central", "state_codes": [], "district_codes": []},
        "beneficiary_type": "household",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "official_portal",
        "official_url": "https://pmsuryaghar.gov.in/",
        "benefit": {"benefit_type": "subsidy", "recurring": False},
        "effective_to": future_iso,
        "issuing_authority": "MNRE",
        "source_version_ids": ["src_det__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }

    # Expired version scheme (candidate membership present, but expired -> 422!)
    repo.docs["schemes"]["sch_expired"] = {
        "canonical_slug": "sch-exp",
        "primary_domain_id": "education",
        "beneficiary_type": "student",
        "active_version_id": "sch_expired__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["sch_expired__v1"] = {
        "scheme_id": "sch_expired",
        "revision": 1,
        "official_name": "Expired Scheme",
        "jurisdiction": {"level": "central", "state_codes": [], "district_codes": []},
        "beneficiary_type": "student",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "offline",
        "benefit": {"benefit_type": "grant", "recurring": False},
        "effective_to": past_iso,
        "issuing_authority": "MoE",
        "source_version_ids": ["src_det__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }


def _make_details_client() -> tuple[TestClient, _IsolatedDetailsRepo, str, str, str]:
    repo = _IsolatedDetailsRepo()
    _seed_details_catalogue(repo)
    app = create_app(Settings(app_env="test"))
    app.state.firestore_manager._client = object()  # type: ignore[attr-defined]
    app.state.firestore_manager._repo_override = repo  # type: ignore[attr-defined]

    from app.api.v1 import schemes as sch_api, sessions as sessions_api
    from app.services.scheme_details import SchemeDetailsService
    from app.services.session_service import GuestSessionService

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[sch_api.get_scheme_details_service] = lambda: SchemeDetailsService(repo)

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
        json={"candidate_scheme_ids": ["sch_rcsm", "sch_expired"]},
    )

    # Confirm state=MH, no dual scholarship=False, application_type="fresh" (has_gap_year UNCONFIRMED!)
    for fid, key, val, vt in (
        ("f_s", "residency_state", "MH", "string"),
        ("f_excl", "receiving_other_scholarship", False, "boolean"),
        ("f_app", "application_type", "fresh", "string"),
    ):
        repo.docs["facts"][fid] = {
            "session_id": sid,
            "owner_id": None,
            "fact_key": key,
            "value": val,
            "value_type": vt,
            "provenance": "user_mcq",
            "confirmed": True,
            "confirmed_at": NOW.isoformat(),
            "updated_at": NOW.isoformat(),
        }
    return client, repo, sid, tok, other_tok


def test_scheme_details_verified_conditional_docs_incomplete_fields_and_auth() -> None:
    client, repo, sid, tok, other_tok = _make_details_client()
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # Auth & candidate membership & expired version checks
    assert client.get("/api/v1/schemes/sch_rcsm/details").status_code == 401
    assert (
        client.get(
            "/api/v1/schemes/sch_rcsm/details",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
        ).status_code
        == 403
    )
    assert (
        client.get("/api/v1/schemes/sch_other_not_candidate/details", headers=headers).status_code
        == 403
    )
    assert client.get("/api/v1/schemes/sch_expired/details", headers=headers).status_code == 422

    # Marathi localized details retrieval
    res_mr = client.get("/api/v1/schemes/sch_rcsm/details?locale=mr-IN", headers=headers)
    assert res_mr.status_code == 200
    body = res_mr.json()

    assert body["localized_title"] == "राजर्षी शाहू शुल्क शिष्यवृत्ती"
    assert body["revision"] == 2
    assert body["freshness_status"] == "fresh"
    assert body["personalized_assessment"]["overall_status"] == "PASS"
    assert len(body["criteria"]) == 1
    assert len(body["exclusions"]) == 1
    assert body["exclusions"][0]["reason_code"] == "NO_DUAL_SCHOLARSHIP"

    # Incomplete fields remain cleanly null / unavailable (never fabricated!)
    assert body["application_deadline"] is None
    assert body["processing_timeline"] is None
    assert body["official_contact_info"] is None
    assert body["availability"]["has_amount_inr"] is False
    assert body["availability"]["has_application_deadline"] is False
    assert body["availability"]["has_processing_timeline"] is False
    assert body["availability"]["has_official_contact"] is False
    assert body["portal_deep_links"] == [
        "https://mahadbt.maharashtra.gov.in/",
        "https://mahadbt.maharashtra.gov.in/Login/Login",
    ]

    # Conditional document evaluation without assuming availability!
    docs_by_id = {g["group_id"]: g for g in body["document_groups"]}
    assert docs_by_id["grp_dom"]["applicability"] == "required"
    assert docs_by_id["grp_cap_fresh"]["applicability"] == "applicable_confirmed"
    assert docs_by_id["grp_gap_cond"]["applicability"] == "conditional_unconfirmed"
    assert all(g["availability_assumed"] is False for g in body["document_groups"])

    # Flip application_type -> "renewal" -> grp_cap_fresh becomes not_applicable!
    repo.docs["facts"]["f_app"]["value"] = "renewal"
    repo.docs["facts"]["f_app"]["updated_at"] = (NOW + timedelta(seconds=5)).isoformat()
    res_en = client.get("/api/v1/schemes/sch_rcsm/details?locale=en-IN", headers=headers)
    assert res_en.status_code == 200
    docs_en = {g["group_id"]: g for g in res_en.json()["document_groups"]}
    assert docs_en["grp_cap_fresh"]["applicability"] == "not_applicable"
    assert "Rajarshi Shahu Fee Scholarship." in res_en.json()["spoken_explanation"]
