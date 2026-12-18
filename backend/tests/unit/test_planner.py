"""Unit tests for personalized application planner, task ordering, recomputation, and concurrency."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, TypeVar

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.base import (
    BatchOperation,
    DocumentRepository,
    QueryOptions,
    TransactionSession,
)
from app.repositories.errors import DocumentAlreadyExistsError, DocumentNotFoundError
from app.security.boundary import (
    CITIZEN_SCOPED_COLLECTIONS,
    AccessContext,
    authorize_collection_access,
)

NOW = datetime.now(timezone.utc)
ResultT = TypeVar("ResultT")


class _IsolatedPlannerRepo(DocumentRepository):
    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "sessions": {},
            "facts": {},
            "document_checks": {},
            "evaluations": {},
            "plans": {},
            "plan_tasks": {},
            "status_events": {},
            "schemes": {},
            "scheme_versions": {},
            "scheme_localizations": {},
            "source_versions": {},
            "fields": {},
            "eligibility_rules": {},
            "document_types": {},
            "document_groups": {},
            "document_group_members": {},
            "prerequisite_services": {},
            "dependency_edges": {},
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
            record_session_id=(doc_id if collection == "sessions" else item.get("session_id") if item else None),
        )
        if item is None:
            return False
        del self.docs[collection][doc_id]
        return True

    def query(
        self, collection: str, context: AccessContext, options: QueryOptions | None = None
    ) -> list[dict[str, Any]]:
        authorize_collection_access(context, collection, "read")
        results: list[dict[str, Any]] = []
        for doc_id, item in self.docs.get(collection, {}).items():
            if context.actor_role == "citizen" and collection in CITIZEN_SCOPED_COLLECTIONS:
                sid = doc_id if collection == "sessions" else item.get("session_id")
                if sid != context.session_id:
                    continue
            row = {"id": doc_id, **deepcopy(item)}
            if options:
                ok = True
                for flt in options.filters:
                    val = row.get(flt.field)
                    if flt.op == "==" and val != flt.value:
                        ok = False
                    elif flt.op == "!=" and val == flt.value:
                        ok = False
                if not ok:
                    continue
            results.append(row)
        return results

    def batch_write(self, operations: list[BatchOperation], context: AccessContext) -> int:
        for op in operations:
            if op.op in ("create", "set"):
                self.docs.setdefault(op.collection, {})[op.doc_id] = {
                    k: v for k, v in deepcopy(op.data or {}).items() if k != "id"
                }
            elif op.op == "update":
                self.docs.setdefault(op.collection, {})[op.doc_id].update(deepcopy(op.data or {}))
            elif op.op == "delete":
                self.docs.setdefault(op.collection, {}).pop(op.doc_id, None)
        return len(operations)

    def run_transaction(
        self, fn: Callable[[TransactionSession], ResultT], context: AccessContext
    ) -> ResultT:
        repo = self

        class _MemTx(TransactionSession):
            def get(self, collection: str, doc_id: str) -> dict[str, Any] | None:
                return repo.get(collection, doc_id, context)

            def create(self, collection: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
                return repo.create(collection, doc_id, data, context)

            def set(
                self, collection: str, doc_id: str, data: dict[str, Any], *, merge: bool = False
            ) -> dict[str, Any]:
                authorize_collection_access(
                    context,
                    collection,
                    "write",
                    record_session_id=(doc_id if collection == "sessions" else data.get("session_id")),
                )
                col = repo.docs.setdefault(collection, {})
                payload = {k: v for k, v in deepcopy(data).items() if k != "id"}
                if merge and doc_id in col:
                    col[doc_id].update(payload)
                else:
                    col[doc_id] = payload
                return {"id": doc_id, **deepcopy(col[doc_id])}

            def update(self, collection: str, doc_id: str, updates: dict[str, Any]) -> None:
                repo.update(collection, doc_id, updates, context)

            def delete(self, collection: str, doc_id: str) -> None:
                repo.delete(collection, doc_id, context)

        return fn(_MemTx())


def _seed_planner_catalogue(repo: _IsolatedPlannerRepo) -> None:
    src_date = NOW.isoformat()
    today_iso = NOW.date().isoformat()
    exp_iso = (NOW.date() + timedelta(days=365)).isoformat()
    repo.docs["source_versions"] = {
        "src_mahadbt_v1": {
            "source_id": "src_mahadbt",
            "version": 1,
            "url": "https://mahadbt.maharashtra.gov.in/",
            "publisher": "MahaDBT",
            "document_title": "MahaDBT Scholarship Portal Guide",
            "evidence_locator": "sec-1",
            "checksum": "a" * 64,
            "retrieved_at": src_date,
            "reviewed_at": src_date,
            "reviewer_id": "rev_1",
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "approval_state": "APPROVED",
            "is_synthetic": False,
        },
        "src_mahadbt_v2": {
            "source_id": "src_mahadbt",
            "version": 2,
            "url": "https://mahadbt.maharashtra.gov.in/v2",
            "publisher": "MahaDBT v2",
            "document_title": "MahaDBT v2 Scholarship Portal Guide",
            "evidence_locator": "sec-2",
            "checksum": "b" * 64,
            "retrieved_at": src_date,
            "reviewed_at": src_date,
            "reviewer_id": "rev_1",
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "approval_state": "APPROVED",
            "is_synthetic": False,
        },
    }
    repo.docs["schemes"] = {
        "sch_shahu": {
            "canonical_slug": "mh-rcsm-shahu",
            "primary_domain_id": "education",
            "beneficiary_type": "student",
            "active_version_id": "sch_shahu__v1",
            "is_synthetic": False,
        }
    }
    repo.docs["scheme_versions"] = {
        "sch_shahu__v1": {
            "scheme_id": "sch_shahu",
            "revision": 1,
            "official_name": "Rajarshi Shahu Fee Reimbursement",
            "coverage_status": "WORKFLOW_READY",
            "coverage_level": "complete",
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "beneficiary_type": "student",
            "application_channel": "official_portal",
            "issuing_authority": "Directorate of Higher Education, Maharashtra",
            "official_url": "https://mahadbt.maharashtra.gov.in/",
            "benefit": {
                "benefit_type": "tuition_reimbursement",
                "amount_inr": 25000.0,
                "recurring": True,
            },
            "processing_time_text": {
                "mr-IN": "३०-४५ दिवस",
                "hi-IN": "30-45 दिन",
                "en-IN": "30-45 days",
            },
            "source_version_ids": ["src_mahadbt_v1"],
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "published_at": src_date,
            "is_immutable": True,
            "is_synthetic": False,
        }
    }
    for loc, ttl in (
        ("en-IN", "Rajarshi Shahu Fee Reimbursement"),
        ("mr-IN", "राजर्षी शाहू शिक्षण शुल्क योजना"),
        ("hi-IN", "राजर्षि शाहू शुल्क प्रतिपूर्ति योजना"),
    ):
        repo.docs["scheme_localizations"][f"sch_shahu__v1__{loc}"] = {
            "scheme_version_id": "sch_shahu__v1",
            "locale": loc,
            "title": ttl,
            "summary": ttl,
            "eligibility_overview": ttl,
            "source_version_ids": ["src_mahadbt_v1"],
            "is_synthetic": False,
        }
    repo.docs["eligibility_rules"] = {
        "rule_inc": {
            "scheme_version_id": "sch_shahu__v1",
            "expression": {
                "node_type": "comparison",
                "rule_id": "r_inc_cap",
                "field_key": "annual_income_inr",
                "op": "LTE",
                "value": 800000,
                "max_value": None,
                "units": "INR",
                "source_version_id": "src_mahadbt_v1",
                "reason_code": "INCOME_WITHIN_8L",
            },
            "coverage_level": "complete",
            "source_version_id": "src_mahadbt_v1",
            "reason_code": "INCOME_WITHIN_8L",
            "is_synthetic": False,
        }
    }
    repo.docs["document_types"] = {
        "dt_domicile": {
            "code": "mh_domicile",
            "labels": {
                "mr-IN": "अधिवास प्रमाणपत्र",
                "hi-IN": "अधिवास प्रमाणपत्र",
                "en-IN": "Maharashtra Domicile Certificate",
            },
            "issuer": "Tahsildar / Aaple Sarkar",
            "source_version_ids": ["src_mahadbt_v1"],
            "is_synthetic": False,
        }
    }
    repo.docs["document_groups"] = {
        "grp_domicile": {
            "scheme_version_id": "sch_shahu__v1",
            "title": {
                "mr-IN": "अधिवास दाखला",
                "hi-IN": "अधिवास प्रमाणपत्र",
                "en-IN": "Domicile Proof",
            },
            "min_required": 1,
            "condition_expression": None,
            "source_version_id": "src_mahadbt_v1",
            "is_mandatory": True,
            "is_synthetic": False,
        }
    }
    repo.docs["document_group_members"] = {
        "gm_dom": {
            "group_id": "grp_domicile",
            "document_type_id": "dt_domicile",
            "is_preferred": True,
            "is_synthetic": False,
        }
    }
    repo.docs["prerequisite_services"] = {
        "svc_aaple_domicile": {
            "title": {
                "mr-IN": "आपले सरकार अधिवास सेवा",
                "hi-IN": "आपले सरकार अधिवास सेवा",
                "en-IN": "Aaple Sarkar Domicile Service",
            },
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "issuer": "MahaIT / Revenue Dept",
            "official_url": "https://aaplesarkar.mahaonline.gov.in/",
            "known_fee_inr": 33.6,
            "known_timeline_text": {"mr-IN": "१५ दिवस", "hi-IN": "15 दिन", "en-IN": "15 days"},
            "active_version": 1,
            "source_version_ids": ["src_mahadbt_v1"],
            "is_synthetic": False,
        }
    }
    repo.docs["dependency_edges"] = {
        "edge_dom": {
            "from_node_type": "document_type",
            "from_node_id": "dt_domicile",
            "to_node_type": "prerequisite_service",
            "to_node_id": "svc_aaple_domicile",
            "relation": "ISSUED_BY",
            "source_version_id": "src_mahadbt_v1",
            "is_synthetic": False,
        }
    }
    repo.docs["application_steps"] = {
        "step_1_docs": {
            "parent_type": "scheme_version",
            "parent_id": "sch_shahu__v1",
            "step_number": 1,
            "title": {
                "mr-IN": "कागदपत्रे तपासा",
                "hi-IN": "दस्तावेज़ जांचें",
                "en-IN": "Verify Prerequisite Documents",
            },
            "description": {
                "mr-IN": "अधिवास दाखला तयार ठेवा.",
                "hi-IN": "अधिवास प्रमाणपत्र तैयार रखें।",
                "en-IN": "Ensure domicile certificate is uploaded cleanly.",
            },
            "completion_criteria": {
                "mr-IN": "दाखला सज्ज",
                "hi-IN": "दस्तावेज़ तैयार",
                "en-IN": "Domicile PDF ready",
            },
            "depends_on_step_ids": [],
            "expected_input_type": "document_check",
            "official_deep_link": None,
            "illustration_ref": "diag_rcsm_docs_v1",
            "source_version_id": "src_mahadbt_v1",
            "is_synthetic": False,
        },
        "step_2_portal": {
            "parent_type": "scheme_version",
            "parent_id": "sch_shahu__v1",
            "step_number": 2,
            "title": {
                "mr-IN": "MahaDBT पोर्टलवर अर्ज सबमिट करा",
                "hi-IN": "MahaDBT पोर्टल पर आवेदन जमा करें",
                "en-IN": "Submit Application on MahaDBT Portal",
            },
            "description": {
                "mr-IN": "महाडीबीटीवर लॉगिन करून फॉर्म भरा.",
                "hi-IN": "MahaDBT पर लॉगिन करके फॉर्म भरें।",
                "en-IN": "Log in on MahaDBT, upload proofs, and save your Application ID.",
            },
            "completion_criteria": {
                "mr-IN": "अर्ज क्रमांक मिळाला",
                "hi-IN": "आवेदन संख्या मिली",
                "en-IN": "Application ID recorded",
            },
            "depends_on_step_ids": ["step_1_docs"],
            "expected_input_type": "portal_action",
            "official_deep_link": "https://mahadbt.maharashtra.gov.in/",
            "illustration_ref": "diag_mahadbt_submit_v1",
            "source_version_id": "src_mahadbt_v1",
            "is_synthetic": False,
        },
        "step_3_optional_tip": {
            "parent_type": "scheme_version",
            "parent_id": "sch_shahu__v1",
            "step_number": 3,
            "title": {
                "mr-IN": "ऐच्छिक: शिष्यवृत्ती सूचना वाचा",
                "hi-IN": "वैकल्पिक: छात्रवृत्ति निर्देश पढ़ें",
                "en-IN": "Optional: Read Institute Desk Notice",
            },
            "description": {
                "mr-IN": "हार्डकॉपी वेळापत्रक पहा.",
                "hi-IN": "हार्डकॉपी समयसारणी देखें।",
                "en-IN": "Check optional college desk submission window.",
            },
            "completion_criteria": {
                "mr-IN": "माहिती वाचली",
                "hi-IN": "जानकारी पढ़ी गई",
                "en-IN": "Reviewed optional notice",
            },
            "depends_on_step_ids": ["step_2_portal"],
            "expected_input_type": "info_read",
            "official_deep_link": None,
            "illustration_ref": None,
            "source_version_id": "src_mahadbt_v1",
            "is_synthetic": False,
        },
    }


def _build_test_client(repo: _IsolatedPlannerRepo) -> TestClient:
    from app.api.v1 import documents as docs_api
    from app.api.v1 import eligibility as elig_api
    from app.api.v1 import plans as plans_api
    from app.api.v1 import sessions as sessions_api
    from app.services.document_checks import DocumentReadinessService
    from app.services.eligibility import EligibilityEvaluationService
    from app.services.planner import ApplicationPlannerService
    from app.services.rate_limit import SessionRateLimiter
    from app.services.session_service import GuestSessionService

    settings = Settings(app_env="test")
    app = create_app(settings)
    limiter = SessionRateLimiter(max_requests=200, window_seconds=60)
    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[docs_api.get_document_readiness_service] = lambda: DocumentReadinessService(
        repo, settings
    )
    app.dependency_overrides[plans_api.get_planner_service] = lambda: ApplicationPlannerService(
        repo, settings
    )
    app.dependency_overrides[elig_api.get_eligibility_service] = lambda: EligibilityEvaluationService(repo)
    app.dependency_overrides[elig_api.get_eligibility_rate_limiter] = lambda: limiter
    return TestClient(app)


def test_planner_dependencies_idempotency_concurrency_and_recomputation():
    repo = _IsolatedPlannerRepo()
    _seed_planner_catalogue(repo)
    client = _build_test_client(repo)

    s1 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()
    sid = s1["session"]["id"]
    hdrs = {"Authorization": f"Bearer {s1['guest_token']}", "X-Session-Id": sid}

    # Eligible confirmed income fact + candidate selection
    repo.docs["sessions"][sid]["candidate_scheme_ids"] = ["sch_shahu"]
    repo.docs["sessions"][sid]["selected_scheme_id"] = "sch_shahu"
    repo.docs["facts"]["f_inc"] = {
        "session_id": sid,
        "fact_key": "annual_income_inr",
        "value": 350000,
        "value_type": "integer",
        "provenance": "user_mcq",
        "confirmed": True,
        "confirmed_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    }

    # 1. Generate plan idempotently twice -> missing Domicile creates prerequisite obstacle blocking Step 1 & 2
    g1 = client.post(
        "/api/v1/plans/generate",
        headers={**hdrs, "Idempotency-Key": "idem_gen_1"},
        json={"locale": "en-IN"},
    )
    assert g1.status_code == 200
    d1 = g1.json()
    assert d1["plan"]["revision"] == 1
    assert d1["unresolved_prerequisite_count"] == 1
    assert d1["eligibility_summary"]["overall_result"] == "PASS"
    assert len(d1["tasks"]) == 4  # 1 prereq + 3 steps
    prereq_task, step1_task, step2_task, step3_task = d1["tasks"]
    assert prereq_task["task_type"] == "prerequisite_service"
    assert prereq_task["status"] == "PENDING"
    assert step1_task["status"] == "BLOCKED"
    assert step2_task["status"] == "BLOCKED"
    assert step3_task["is_mandatory"] is False

    g2 = client.post(
        "/api/v1/plans/generate",
        headers={**hdrs, "Idempotency-Key": "idem_gen_1"},
        json={"locale": "en-IN"},
    )
    assert g2.status_code == 200
    assert g2.json()["plan"]["id"] == d1["plan"]["id"]
    assert g2.json()["plan"]["revision"] == 1  # Strictly idempotent

    # Cannot skip mandatory or bypass blocked dependencies or skip explicit_confirmation
    blocked_patch = client.patch(
        f"/api/v1/plans/{d1['plan']['id']}/tasks/{step1_task['id']}",
        headers=hdrs,
        json={"expected_revision": 1, "status": "COMPLETED_BY_USER", "explicit_confirmation": True},
    )
    assert blocked_patch.status_code == 422

    unconfirmed_patch = client.patch(
        f"/api/v1/plans/{d1['plan']['id']}/tasks/{prereq_task['id']}",
        headers=hdrs,
        json={"expected_revision": 1, "status": "COMPLETED_BY_USER", "explicit_confirmation": False},
    )
    assert unconfirmed_patch.status_code == 422

    # 2. Confirm Domicile present in /documents -> GET /plans/current recomputes & unblocks Step 1 cleanly
    chk = client.post(
        "/api/v1/documents/check",
        headers=hdrs,
        json={
            "document_type_id": "dt_domicile",
            "action": "confirm_available",
            "explicit_confirmation": True,
        },
    )
    assert chk.status_code == 200

    cur = client.get("/api/v1/plans/current", headers=hdrs)
    assert cur.status_code == 200
    d_cur = cur.json()
    assert d_cur["plan"]["revision"] == 2
    assert d_cur["recomputed"] is True
    assert "document_readiness_changed" in d_cur["recompute_reasons"]
    assert d_cur["unresolved_prerequisite_count"] == 0
    assert len(d_cur["tasks"]) == 3  # Only 3 scheme steps remain
    assert d_cur["tasks"][0]["status"] == "PENDING"
    assert d_cur["tasks"][1]["status"] == "BLOCKED"  # Still depends on Step 1

    # 3. Attempt skip on mandatory Step 1 -> 422
    skip_mand = client.patch(
        f"/api/v1/plans/{d_cur['plan']['id']}/tasks/{step1_task['id']}",
        headers=hdrs,
        json={"expected_revision": 2, "status": "SKIPPED", "explicit_confirmation": True},
    )
    assert skip_mand.status_code == 422

    # 4. Mark Step 1 complete -> advances revision=3 and unblocks Step 2
    comp1 = client.patch(
        f"/api/v1/plans/{d_cur['plan']['id']}/tasks/{step1_task['id']}",
        headers=hdrs,
        json={"expected_revision": 2, "status": "COMPLETED_BY_USER", "explicit_confirmation": True},
    )
    assert comp1.status_code == 200
    d_comp1 = comp1.json()
    assert d_comp1["plan"]["revision"] == 3
    assert d_comp1["tasks"][0]["status"] == "COMPLETED_BY_USER"
    assert d_comp1["tasks"][1]["status"] == "PENDING"
    assert d_comp1["plan"]["current_task_id"] == step2_task["id"]

    # 5. Stale revision -> 409 Conflict
    stale_patch = client.patch(
        f"/api/v1/plans/{d_comp1['plan']['id']}/tasks/{step2_task['id']}",
        headers=hdrs,
        json={"expected_revision": 2, "status": "COMPLETED_BY_USER", "explicit_confirmation": True},
    )
    assert stale_patch.status_code == 409

    # 6. Complete mandatory Step 2 -> unlocks Stage 6 /review even while optional Step 3 is skipped/pending
    comp2 = client.patch(
        f"/api/v1/plans/{d_comp1['plan']['id']}/tasks/{step2_task['id']}",
        headers=hdrs,
        json={"expected_revision": 3, "status": "COMPLETED_BY_USER", "explicit_confirmation": True},
    )
    assert comp2.status_code == 200
    d_comp2 = comp2.json()
    assert d_comp2["mandatory_completed"] == 2
    assert d_comp2["can_proceed_to_review"] is True
    assert d_comp2["plan"]["status"] == "READY_FOR_REVIEW"

    # 7. Eligibility becomes FAIL -> recomputes plan to BLOCKED while marking failure cleanly
    repo.docs["facts"]["f_inc"]["value"] = 1200000
    repo.docs["facts"]["f_inc"]["updated_at"] = (NOW + timedelta(seconds=5)).isoformat()
    fail_plan = client.get("/api/v1/plans/current", headers=hdrs).json()
    assert fail_plan["eligibility_summary"]["overall_result"] == "FAIL"
    assert fail_plan["plan"]["status"] == "BLOCKED"
    assert fail_plan["can_proceed_to_review"] is False

    # Fix income back -> eligibility PASS again; test immutable new scheme version preserving untouched step_1
    repo.docs["facts"]["f_inc"]["value"] = 400000
    repo.docs["facts"]["f_inc"]["updated_at"] = (NOW + timedelta(seconds=10)).isoformat()
    pass_plan = client.get("/api/v1/plans/current", headers=hdrs).json()
    # Confirm step 1 again on restored eligibility
    c_restored = client.patch(
        f"/api/v1/plans/{pass_plan['plan']['id']}/tasks/{step1_task['id']}",
        headers=hdrs,
        json={
            "expected_revision": pass_plan["plan"]["revision"],
            "status": "COMPLETED_BY_USER",
            "explicit_confirmation": True,
        },
    ).json()
    assert c_restored["tasks"][0]["status"] == "COMPLETED_BY_USER"

    # Change eligibility answer while remaining PASS -> recomputes evaluation_id while preserving completed step 1!
    repo.docs["facts"]["f_inc"]["value"] = 380000
    repo.docs["facts"]["f_inc"]["updated_at"] = (NOW + timedelta(seconds=15)).isoformat()
    preserved_res = client.get("/api/v1/plans/current", headers=hdrs).json()
    assert preserved_res["recomputed"] is True
    assert "eligibility_facts_changed" in preserved_res["recompute_reasons"]
    assert preserved_res["preserved_completed_count"] == 1
    assert preserved_res["tasks"][0]["status"] == "COMPLETED_BY_USER"

    # New scheme version v2 keeps step_1 on src_mahadbt_v1 and updates step_2 to src_mahadbt_v2
    repo.docs["scheme_versions"]["sch_shahu__v2"] = {
        **deepcopy(repo.docs["scheme_versions"]["sch_shahu__v1"]),
        "revision": 2,
        "source_version_ids": ["src_mahadbt_v1", "src_mahadbt_v2"],
    }
    for loc, ttl in (
        ("en-IN", "Rajarshi Shahu Fee Reimbursement"),
        ("mr-IN", "राजर्षी शाहू शिक्षण शुल्क योजना"),
        ("hi-IN", "राजर्षि शाहू शुल्क प्रतिपूर्ति योजना"),
    ):
        repo.docs["scheme_localizations"][f"sch_shahu__v2__{loc}"] = {
            "scheme_version_id": "sch_shahu__v2",
            "locale": loc,
            "title": ttl,
            "summary": ttl,
            "eligibility_overview": ttl,
            "source_version_ids": ["src_mahadbt_v2"],
            "is_synthetic": False,
        }
    repo.docs["document_groups"]["grp_domicile_v2"] = {
        **deepcopy(repo.docs["document_groups"]["grp_domicile"]),
        "scheme_version_id": "sch_shahu__v2",
    }
    repo.docs["document_group_members"]["gm_dom_v2"] = {
        "group_id": "grp_domicile_v2",
        "document_type_id": "dt_domicile",
        "is_preferred": True,
        "is_synthetic": False,
    }
    repo.docs["application_steps"]["step_1_v2"] = {
        **deepcopy(repo.docs["application_steps"]["step_1_docs"]),
        "parent_id": "sch_shahu__v2",
    }
    repo.docs["application_steps"]["step_2_v2"] = {
        **deepcopy(repo.docs["application_steps"]["step_2_portal"]),
        "parent_id": "sch_shahu__v2",
        "depends_on_step_ids": ["step_1_v2"],
        "source_version_id": "src_mahadbt_v2",
    }
    repo.docs["eligibility_rules"]["rule_inc_v2"] = {
        **deepcopy(repo.docs["eligibility_rules"]["rule_inc"]),
        "scheme_version_id": "sch_shahu__v2",
    }
    repo.docs["schemes"]["sch_shahu"]["active_version_id"] = "sch_shahu__v2"

    v2_res = client.get("/api/v1/plans/current", headers={**hdrs}, params={"locale": "mr-IN"})
    assert v2_res.status_code == 200
    d_v2 = v2_res.json()
    assert d_v2["scheme_version_id"] == "sch_shahu__v2"
    assert "scheme_version_changed" in d_v2["recompute_reasons"]
    assert d_v2["tasks"][0]["localized_title"] == "कागदपत्रे तपासा"
    assert d_v2["tasks"][1]["step_detail"]["official_deep_link"] == "https://mahadbt.maharashtra.gov.in/"


def test_planner_cross_session_authorization_isolation():
    repo = _IsolatedPlannerRepo()
    _seed_planner_catalogue(repo)
    client = _build_test_client(repo)

    s1 = client.post("/api/v1/sessions", json={"locale": "en-IN", "consent_accepted": True}).json()
    s2 = client.post("/api/v1/sessions", json={"locale": "hi-IN", "consent_accepted": True}).json()
    sid1, sid2 = s1["session"]["id"], s2["session"]["id"]

    repo.docs["sessions"][sid1]["candidate_scheme_ids"] = ["sch_shahu"]
    repo.docs["sessions"][sid1]["selected_scheme_id"] = "sch_shahu"

    g1 = client.post(
        "/api/v1/plans/generate",
        headers={"Authorization": f"Bearer {s1['guest_token']}", "X-Session-Id": sid1},
        json={},
    ).json()
    plan_id = g1["plan"]["id"]
    task_id = g1["tasks"][0]["id"]

    # Session 2 cannot read or mutate Session 1's plan
    cross_patch = client.patch(
        f"/api/v1/plans/{plan_id}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {s2['guest_token']}", "X-Session-Id": sid2},
        json={"expected_revision": 1, "status": "COMPLETED_BY_USER", "explicit_confirmation": True},
    )
    assert cross_patch.status_code in (403, 404)

    # Missing Bearer token fails authentication
    unauth = client.get("/api/v1/plans/current", headers={"X-Session-Id": sid1})
    assert unauth.status_code == 401
