"""Unit tests for recursive dependency graph traversal, cycle detection, and shortest paths."""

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


class _IsolatedDepGraphRepo(DocumentRepository):
    def __init__(self) -> None:
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "sessions": {},
            "facts": {},
            "document_checks": {},
            "evaluations": {},
            "schemes": {},
            "scheme_versions": {},
            "scheme_localizations": {},
            "source_versions": {},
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


def _seed_graph_fixtures(repo: _IsolatedDepGraphRepo) -> None:
    future_iso = (NOW + timedelta(days=90)).date().isoformat()
    repo.docs["source_versions"]["src_dg__v1"] = {
        "source_id": "src_dg",
        "version": 1,
        "url": "https://aaplesarkar.mahaonline.gov.in/",
        "publisher": "Govt of Maharashtra",
        "document_title": "Verified Service Graph",
        "evidence_locator": "sec-1",
        "checksum": "abcd1234abcd1234abcd1234abcd1234",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "rev_1",
        "effective_to": future_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }
    repo.docs["schemes"]["sch_graph"] = {
        "canonical_slug": "sch-graph",
        "primary_domain_id": "education",
        "beneficiary_type": "student",
        "active_version_id": "sch_graph__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["sch_graph__v1"] = {
        "scheme_id": "sch_graph",
        "revision": 1,
        "official_name": "Maharashtra Graph Scholarship",
        "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
        "beneficiary_type": "student",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "official_portal",
        "official_url": "https://mahadbt.maharashtra.gov.in/",
        "benefit": {"benefit_type": "scholarship", "amount_inr": 15000.0, "recurring": True},
        "effective_to": future_iso,
        "issuing_authority": "DHE MH",
        "source_version_ids": ["src_dg__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }
    for lc, tt in (
        ("mr-IN", "महाराष्ट्र शिष्यवृत्ती"),
        ("hi-IN", "महाराष्ट्र छात्रवृत्ति"),
        ("en-IN", "Maharashtra Graph Scholarship"),
    ):
        repo.docs["scheme_localizations"][f"sch_graph__v1__{lc}"] = {
            "scheme_version_id": "sch_graph__v1",
            "locale": lc,
            "title": tt,
            "summary": tt,
            "eligibility_overview": tt,
            "source_version_ids": ["src_dg__v1"],
            "is_synthetic": False,
        }

    # Document types
    docs = [
        ("dt_aadhaar", "aadhaar", "Aadhaar Card", "UIDAI"),
        ("dt_birth", "birth_cert", "Birth Certificate", "Municipal Corp"),
        ("dt_domicile", "domicile", "Maharashtra Domicile Certificate", "Tahsildar"),
        ("dt_income", "income", "Tahsildar Income Certificate", "Tahsildar"),
        ("dt_passport", "passport", "Passport", "MEA"),
        ("dt_voter", "voter_id", "Voter ID (EPIC)", "ECI"),
        ("dt_no_svc", "local_caste_letter", "Historical Verification Letter", "Sub-Divisional Office"),
        ("dt_undertaking", "two_child_self_declaration", "Self-Declaration Undertaking", "Applicant Self-Declaration"),
    ]
    for did, code, en_label, issuer in docs:
        repo.docs["document_types"][did] = {
            "code": code,
            "labels": _loc(en_label, en_label, en_label),
            "issuer": issuer,
            "source_version_ids": ["src_dg__v1"],
            "is_synthetic": False,
        }

    # Groups:
    # grp_1_domicile -> dt_domicile (REQUIRES dt_aadhaar)
    # grp_2_income -> dt_income (REQUIRES dt_aadhaar [SHARED prereq!]; plus RENEWED_BY if expired)
    # grp_3_identity -> dt_passport (2-step: REQUIRES dt_birth) OR dt_voter (1-step shortest!)
    # grp_4_decl -> dt_undertaking (generated during application!)
    # grp_5_nosvc -> dt_no_svc (has no service record!)
    groups = [
        ("grp_1_dom", "Domicile Group", True),
        ("grp_2_inc", "Income Group", True),
        ("grp_3_id", "Identity Group (1-of-2)", True),
        ("grp_4_decl", "Undertaking Group", True),
        ("grp_5_nosvc", "Special Verification Group", True),
    ]
    for gid, title, mand in groups:
        repo.docs["document_groups"][gid] = {
            "scheme_version_id": "sch_graph__v1",
            "title": _loc(title, title, title),
            "min_required": 1,
            "source_version_id": "src_dg__v1",
            "is_mandatory": mand,
            "is_synthetic": False,
        }

    for mid, gid, did, pref in (
        ("m1", "grp_1_dom", "dt_domicile", True),
        ("m2", "grp_2_inc", "dt_income", True),
        ("m3", "grp_3_id", "dt_passport", True),  # marked preferred, but longer 2-step chain!
        ("m4", "grp_3_id", "dt_voter", False),   # 1-step shortest verified path!
        ("m5", "grp_4_decl", "dt_undertaking", True),
        ("m6", "grp_5_nosvc", "dt_no_svc", True),
    ):
        repo.docs["document_group_members"][mid] = {
            "group_id": gid,
            "document_type_id": did,
            "is_preferred": pref,
            "notes": {},
            "is_synthetic": False,
        }

    # Prerequisite services
    svcs = [
        ("svc_uidai", "UIDAI Aadhaar Update", "UIDAI", "https://myaadhaar.uidai.gov.in/", 50.0),
        ("svc_domicile", "Aaple Sarkar Domicile", "Revenue Dept", "https://aaplesarkar.mahaonline.gov.in/", None),
        ("svc_income", "Aaple Sarkar Income Cert", "Tahsildar", "https://aaplesarkar.mahaonline.gov.in/", None),
        ("svc_income_renew", "Income Certificate Annual Renewal", "Tahsildar", "https://aaplesarkar.mahaonline.gov.in/", None),
        ("svc_birth", "CRS Birth Certificate", "Municipal Corp", "https://crsorgi.gov.in/", 0.0),
        ("svc_passport", "Passport Seva", "MEA", "https://passportindia.gov.in/", 1500.0),
        ("svc_voter", "NVSP / Voters Service Portal", "Election Commission", "https://voters.eci.gov.in/", 0.0),
    ]
    for sid, title, issuer, url, fee in svcs:
        repo.docs["prerequisite_services"][sid] = {
            "title": _loc(title, title, title),
            "jurisdiction": {"level": "central", "state_codes": [], "district_codes": []},
            "issuer": issuer,
            "official_url": url,
            "offline_channel": _loc("CSC / Setu", "CSC / सेतु", "Nearest CSC / Setu Center"),
            "known_fee_inr": fee,
            "known_timeline_text": _loc("15 दिवस", "15 दिन", "Up to 15 working days"),
            "source_version_ids": ["src_dg__v1"],
            "is_synthetic": False,
        }

    repo.docs["application_steps"]["st_inc_1"] = {
        "parent_type": "prerequisite_service",
        "parent_id": "svc_income",
        "step_number": 1,
        "title": _loc("फॉर्म भरा", "फॉर्म भरें", "Submit Income Application"),
        "description": _loc("कागदपत्रे अपलोड करा", "दस्तावेज़ अपलोड करें", "Upload income proofs on Aaple Sarkar"),
        "completion_criteria": _loc("डाउनलोड", "डाउनलोड", "Signed PDF downloaded"),
        "official_deep_link": "https://aaplesarkar.mahaonline.gov.in/",
        "source_version_id": "src_dg__v1",
        "is_synthetic": False,
    }

    # Directed edges (shared prerequisite + multi-hop + renewal edge)
    edge_defs = [
        ("e_aad_svc", "document_type", "dt_aadhaar", "prerequisite_service", "svc_uidai", "ISSUED_BY"),
        ("e_dom_svc", "document_type", "dt_domicile", "prerequisite_service", "svc_domicile", "ISSUED_BY"),
        ("e_dom_aad", "document_type", "dt_domicile", "document_type", "dt_aadhaar", "REQUIRES"),
        ("e_inc_svc", "document_type", "dt_income", "prerequisite_service", "svc_income", "ISSUED_BY"),
        ("e_inc_ren", "document_type", "dt_income", "prerequisite_service", "svc_income_renew", "RENEWED_BY"),
        ("e_inc_aad", "document_type", "dt_income", "document_type", "dt_aadhaar", "REQUIRES"),
        ("e_bir_svc", "document_type", "dt_birth", "prerequisite_service", "svc_birth", "ISSUED_BY"),
        ("e_pas_svc", "document_type", "dt_passport", "prerequisite_service", "svc_passport", "ISSUED_BY"),
        ("e_pas_bir", "document_type", "dt_passport", "document_type", "dt_birth", "REQUIRES"),
        ("e_vot_svc", "document_type", "dt_voter", "prerequisite_service", "svc_voter", "ISSUED_BY"),
    ]
    for eid, ft, fid, tt, tid, rel in edge_defs:
        repo.docs["dependency_edges"][eid] = {
            "from_node_type": ft,
            "from_node_id": fid,
            "to_node_type": tt,
            "to_node_id": tid,
            "relation": rel,
            "source_version_id": "src_dg__v1",
            "is_synthetic": False,
        }


def _make_dg_client() -> tuple[TestClient, _IsolatedDepGraphRepo, str, str, str]:
    repo = _IsolatedDepGraphRepo()
    _seed_graph_fixtures(repo)
    settings = Settings(app_env="test")
    app = create_app(settings)
    app.state.firestore_manager._client = object()  # type: ignore[attr-defined]
    app.state.firestore_manager._repo_override = repo  # type: ignore[attr-defined]

    from app.api.v1 import documents as docs_api, sessions as sessions_api
    from app.services.dependency_graph import DependencyResolutionService
    from app.services.document_checks import DocumentReadinessService
    from app.services.session_service import GuestSessionService

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[docs_api.get_document_readiness_service] = lambda: DocumentReadinessService(repo, settings)
    app.dependency_overrides[docs_api.get_dependency_resolution_service] = lambda: DependencyResolutionService(repo, settings)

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
        json={"selected_scheme_id": "sch_graph", "selected_scheme_version_id": "sch_graph__v1"},
    )
    return client, repo, sid, tok, other_tok


def test_topological_ordering_shared_prereq_dedup_shortest_path_and_recompute() -> None:
    client, repo, sid, tok, other_tok = _make_dg_client()
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    assert client.get("/api/v1/documents/resolution").status_code == 401
    assert (
        client.get(
            "/api/v1/documents/resolution",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
        ).status_code
        == 403
    )

    # Mark dt_income as expired so we test RENEWED_BY edge selection!
    past_iso = (NOW - timedelta(days=5)).date().isoformat()
    client.post(
        "/api/v1/documents/check",
        headers=headers,
        json={
            "document_type_id": "dt_income",
            "action": "confirm_available",
            "expiry_date": past_iso,
            "explicit_confirmation": True,
        },
    )

    res1 = client.get("/api/v1/documents/resolution?locale=en-IN", headers=headers)
    assert res1.status_code == 200
    body = res1.json()

    # Alternative shortest path: grp_3_id chooses 1-step dt_voter instead of 2-step dt_passport!
    id_rec = next(r for r in body["alternative_recommendations"] if r["group_id"] == "grp_3_id")
    assert id_rec["recommended_document_id"] == "dt_voter"

    # Shared prerequisite deduplication & topological order:
    # dt_aadhaar appears ONCE before dt_domicile and dt_income!
    task_doc_ids = [t["target_document_id"] for t in body["tasks"]]
    assert task_doc_ids.count("dt_aadhaar") == 1
    assert task_doc_ids.index("dt_aadhaar") < task_doc_ids.index("dt_domicile")
    assert task_doc_ids.index("dt_aadhaar") < task_doc_ids.index("dt_income")

    tasks_by_doc = {t["target_document_id"]: t for t in body["tasks"]}
    assert tasks_by_doc["dt_aadhaar"]["task_status"] == "available"
    assert set(tasks_by_doc["dt_aadhaar"]["unblocked_target_ids"]) == {"dt_domicile", "dt_income"}
    assert tasks_by_doc["dt_domicile"]["task_status"] == "blocked"
    assert tasks_by_doc["dt_income"]["action_relation"] == "RENEWED_BY"
    assert tasks_by_doc["dt_undertaking"]["generated_during_application"] is True
    assert "dt_undertaking" in body["generated_in_app_doc_ids"]
    assert "dt_domicile" in body["before_submission_doc_ids"]

    # Unavailable service disclosed honestly without inventing portal/fee/timeline
    assert "dt_no_svc" in body["unavailable_service_doc_ids"]
    assert tasks_by_doc["dt_no_svc"]["service_available"] is False
    assert tasks_by_doc["dt_no_svc"]["official_url"] is None

    # Confirm dt_aadhaar directly in session facts/checks -> recomputation removes dt_aadhaar & unblocks domicile!
    repo.docs["document_checks"][f"doccheck_{sid}__dt_aadhaar"] = {
        "session_id": sid,
        "document_type_id": "dt_aadhaar",
        "status": "CONFIRMED_PRESENT",
        "reported_available": True,
        "extracted_fields": {},
        "confirmed_fields": {},
        "mismatch_notes": [],
        "is_synthetic_sample": False,
        "updated_at": NOW.isoformat(),
    }
    res2 = client.get("/api/v1/documents/resolution?locale=en-IN", headers=headers).json()
    task_docs_after = {t["target_document_id"]: t for t in res2["tasks"]}
    assert "dt_aadhaar" not in task_docs_after
    assert task_docs_after["dt_domicile"]["task_status"] == "available"


def test_cycle_detection_breaks_loops_safely() -> None:
    client, repo, sid, tok, _ = _make_dg_client()
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # Inject a cycle: dt_aadhaar REQUIRES dt_domicile (creating dt_domicile -> dt_aadhaar -> dt_domicile loop!)
    repo.docs["dependency_edges"]["e_cycle_loop"] = {
        "from_node_type": "document_type",
        "from_node_id": "dt_aadhaar",
        "to_node_type": "document_type",
        "to_node_id": "dt_domicile",
        "relation": "REQUIRES",
        "source_version_id": "src_dg__v1",
        "is_synthetic": False,
    }

    res = client.get("/api/v1/documents/resolution", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert len(body["cycles_detected"]) >= 1
    assert any(e["is_cycle_edge"] is True for e in body["graph_edges"])
