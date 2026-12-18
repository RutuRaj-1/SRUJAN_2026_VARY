"""Unit tests for document readiness engine, group scoring, local OCR, and privacy."""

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


def _build_synthetic_pdf(text_line: str) -> bytes:
    """Create a tiny valid in-memory PDF with an embedded text stream (no external tools)."""
    escaped = text_line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(buf)


class _IsolatedDocCheckRepo(DocumentRepository):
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


def _seed_doc_catalogue(repo: _IsolatedDocCheckRepo) -> None:
    future_iso = (NOW + timedelta(days=90)).date().isoformat()
    repo.docs["source_versions"]["src_doc__v1"] = {
        "source_id": "src_doc",
        "version": 1,
        "url": "https://mahadbt.maharashtra.gov.in/",
        "publisher": "Government of Maharashtra",
        "document_title": "Verified Document Guidelines",
        "evidence_locator": "sec-5",
        "checksum": "abcd1234abcd1234abcd1234abcd1234",
        "retrieved_at": NOW.isoformat(),
        "reviewed_at": NOW.isoformat(),
        "reviewer_id": "rev_1",
        "effective_to": future_iso,
        "approval_state": "APPROVED",
        "is_synthetic": False,
    }

    repo.docs["schemes"]["sch_docs"] = {
        "canonical_slug": "sch-docs",
        "primary_domain_id": "education",
        "beneficiary_type": "student",
        "active_version_id": "sch_docs__v1",
        "is_synthetic": False,
    }
    repo.docs["scheme_versions"]["sch_docs__v1"] = {
        "scheme_id": "sch_docs",
        "revision": 1,
        "official_name": "Maharashtra Student Fee Scheme",
        "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
        "beneficiary_type": "student",
        "coverage_status": "WORKFLOW_READY",
        "coverage_level": "complete",
        "application_channel": "official_portal",
        "official_url": "https://mahadbt.maharashtra.gov.in/",
        "benefit": {"benefit_type": "scholarship", "amount_inr": 20000.0, "recurring": True},
        "effective_to": future_iso,
        "issuing_authority": "DHE MH",
        "source_version_ids": ["src_doc__v1"],
        "published_at": NOW.isoformat(),
        "is_immutable": True,
        "is_synthetic": False,
    }
    for lc, title in (
        ("mr-IN", "महाराष्ट्र विद्यार्थी शुल्क योजना"),
        ("hi-IN", "महाराष्ट्र छात्र शुल्क योजना"),
        ("en-IN", "Maharashtra Student Fee Scheme"),
    ):
        repo.docs["scheme_localizations"][f"sch_docs__v1__{lc}"] = {
            "scheme_version_id": "sch_docs__v1",
            "locale": lc,
            "title": title,
            "summary": title,
            "eligibility_overview": title,
            "source_version_ids": ["src_doc__v1"],
            "is_synthetic": False,
        }

    # Document types:
    # - dt_domicile / dt_ration: alternatives inside grp_1_residence (1-of-2)
    # - dt_undertaking: generated during application inside grp_2_undertaking (1-of-1)
    # - dt_cap: conditional (application_type == "fresh")
    repo.docs["document_types"]["dt_domicile"] = {
        "code": "mh_domicile",
        "labels": _loc("महाराष्ट्र अधिवास प्रमाणपत्र", "महाराष्ट्र अधिवास", "Maharashtra Domicile Certificate"),
        "issuer": "Tahsildar / SDO",
        "validity_days": None,
        "source_version_ids": ["src_doc__v1"],
        "is_synthetic": False,
    }
    repo.docs["document_types"]["dt_ration"] = {
        "code": "ration_card",
        "labels": _loc("रेशन कार्ड (पर्यायी)", "राशन कार्ड (विकल्प)", "Maharashtra Ration Card (15+ yrs alternative)"),
        "issuer": "Food & Civil Supplies Dept",
        "validity_days": None,
        "source_version_ids": ["src_doc__v1"],
        "is_synthetic": False,
    }
    repo.docs["document_types"]["dt_undertaking"] = {
        "code": "two_child_self_declaration",
        "labels": _loc("दोन अपत्यांचे स्वयंघोषणापत्र", "स्वयं घोषणा पत्र", "Self-Declaration Undertaking (Generated During Application)"),
        "issuer": "Applicant Self-Declaration generated during application",
        "source_version_ids": ["src_doc__v1"],
        "is_synthetic": False,
    }
    repo.docs["document_types"]["dt_cap"] = {
        "code": "cap_allotment_letter",
        "labels": _loc("CAP वाटप पत्र", "CAP आवंटन पत्र", "CAP Seat Allotment Letter"),
        "issuer": "CET Cell",
        "validity_days": 365,
        "source_version_ids": ["src_doc__v1"],
        "is_synthetic": False,
    }

    repo.docs["document_groups"]["grp_1_res"] = {
        "scheme_version_id": "sch_docs__v1",
        "title": _loc("निवास पुरावा", "निवास प्रमाण", "Residence Proof (Any 1 of 2)"),
        "min_required": 1,
        "condition_expression": None,
        "source_version_id": "src_doc__v1",
        "is_mandatory": True,
        "is_synthetic": False,
    }
    repo.docs["document_groups"]["grp_2_decl"] = {
        "scheme_version_id": "sch_docs__v1",
        "title": _loc("स्वयंघोषणापत्र", "स्वयं घोषणा", "Portal Self-Declaration"),
        "min_required": 1,
        "condition_expression": None,
        "source_version_id": "src_doc__v1",
        "is_mandatory": True,
        "is_synthetic": False,
    }
    repo.docs["document_groups"]["grp_3_cap"] = {
        "scheme_version_id": "sch_docs__v1",
        "title": _loc("CAP प्रवेश पत्र", "CAP आवंटन", "CAP Allotment (Fresh Only)"),
        "min_required": 1,
        "condition_expression": {
            "node_type": "comparison",
            "rule_id": "c_cap",
            "field_key": "application_type",
            "op": "EQ",
            "value": "fresh",
            "source_version_id": "src_doc__v1",
            "reason_code": "FRESH_ONLY",
        },
        "source_version_id": "src_doc__v1",
        "is_mandatory": False,
        "is_synthetic": False,
    }

    repo.docs["document_group_members"]["m1"] = {
        "group_id": "grp_1_res",
        "document_type_id": "dt_domicile",
        "is_preferred": True,
        "notes": {},
        "is_synthetic": False,
    }
    repo.docs["document_group_members"]["m2"] = {
        "group_id": "grp_1_res",
        "document_type_id": "dt_ration",
        "is_preferred": False,
        "notes": {},
        "is_synthetic": False,
    }
    repo.docs["document_group_members"]["m3"] = {
        "group_id": "grp_2_decl",
        "document_type_id": "dt_undertaking",
        "is_preferred": True,
        "notes": {},
        "is_synthetic": False,
    }
    repo.docs["document_group_members"]["m4"] = {
        "group_id": "grp_3_cap",
        "document_type_id": "dt_cap",
        "is_preferred": True,
        "notes": {},
        "is_synthetic": False,
    }


def _make_doc_client(
    *, ocr_enabled: bool = True, max_upload_bytes: int = 5 * 1024 * 1024
) -> tuple[TestClient, _IsolatedDocCheckRepo, str, str, str]:
    repo = _IsolatedDocCheckRepo()
    _seed_doc_catalogue(repo)
    settings = Settings(
        app_env="test",
        ocr_enabled=ocr_enabled,
        max_document_upload_bytes=max_upload_bytes,
    )
    app = create_app(settings)
    app.state.firestore_manager._client = object()  # type: ignore[attr-defined]
    app.state.firestore_manager._repo_override = repo  # type: ignore[attr-defined]

    from app.api.v1 import documents as docs_api, sessions as sessions_api
    from app.services.document_checks import DocumentReadinessService
    from app.services.session_service import GuestSessionService

    app.dependency_overrides[sessions_api.get_session_service] = lambda: GuestSessionService(repo)
    app.dependency_overrides[docs_api.get_document_readiness_service] = lambda: DocumentReadinessService(
        repo, settings
    )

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
            "selected_scheme_id": "sch_docs",
            "selected_scheme_version_id": "sch_docs__v1",
            "candidate_scheme_ids": ["sch_docs"],
        },
    )
    repo.docs["facts"][f"f_{sid}_app"] = {
        "session_id": sid,
        "owner_id": None,
        "fact_key": "application_type",
        "value": "fresh",
        "value_type": "string",
        "provenance": "user_mcq",
        "confirmed": True,
        "confirmed_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    }
    return client, repo, sid, tok, other_tok


def test_group_readiness_alternatives_conditional_expiry_and_auth() -> None:
    client, repo, sid, tok, other_tok = _make_doc_client()
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    assert client.get("/api/v1/documents/requirements").status_code == 401
    assert (
        client.get(
            "/api/v1/documents/requirements",
            headers={"Authorization": f"Bearer {other_tok}", "X-Session-Id": sid},
        ).status_code
        == 403
    )

    # Initial requirements: 3 applicable groups (2 mandatory + 1 confirmed conditional "fresh"), 0% ready
    r0 = client.get("/api/v1/documents/requirements?locale=en-IN", headers=headers)
    assert r0.status_code == 200
    b0 = r0.json()
    assert b0["summary"]["applicable_groups_total"] == 3
    assert b0["summary"]["satisfied_groups_count"] == 0
    assert b0["summary"]["readiness_percent"] == 0.0
    decl_grp = next(g for g in b0["groups"] if g["group_id"] == "grp_2_decl")
    assert decl_grp["members"][0]["generated_during_application"] is True

    # Satisfy grp_1_res via ALTERNATIVE document dt_ration (1-of-2) -> readiness counts 1/3 groups = 33.3%!
    r1 = client.post(
        "/api/v1/documents/check",
        headers=headers,
        json={
            "document_type_id": "dt_ration",
            "action": "confirm_available",
            "explicit_confirmation": True,
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["summary"]["satisfied_groups_count"] == 1
    assert b1["summary"]["readiness_percent"] == 33.3
    res_grp = next(g for g in b1["groups"] if g["group_id"] == "grp_1_res")
    assert res_grp["is_group_satisfied"] is True
    assert res_grp["selected_alternative_id"] == "dt_ration"

    # Submit EXPIRED date on dt_cap -> status MUST be POSSIBLY_EXPIRED and group stays unsatisfied!
    past_date = (NOW - timedelta(days=5)).date().isoformat()
    r_exp = client.post(
        "/api/v1/documents/check",
        headers=headers,
        json={
            "document_type_id": "dt_cap",
            "action": "confirm_available",
            "expiry_date": past_date,
            "explicit_confirmation": True,
        },
    )
    assert r_exp.status_code == 200
    cap_grp = next(g for g in r_exp.json()["groups"] if g["group_id"] == "grp_3_cap")
    assert cap_grp["group_status"] == "POSSIBLY_EXPIRED"
    assert cap_grp["is_group_satisfied"] is False

    # Flip application_type -> "renewal" -> grp_3_cap becomes NOT_APPLICABLE; confirming dt_undertaking brings readiness to 100%!
    repo.docs["facts"][f"f_{sid}_app"]["value"] = "renewal"
    repo.docs["facts"][f"f_{sid}_app"]["updated_at"] = (NOW + timedelta(seconds=10)).isoformat()

    r_done = client.post(
        "/api/v1/documents/check",
        headers=headers,
        json={
            "document_type_id": "dt_undertaking",
            "action": "confirm_available",
            "explicit_confirmation": True,
        },
    )
    assert r_done.status_code == 200
    bd = r_done.json()
    assert bd["summary"]["applicable_groups_total"] == 2
    assert bd["summary"]["not_applicable_groups"] == 1
    assert bd["summary"]["satisfied_groups_count"] == 2
    assert bd["summary"]["readiness_percent"] == 100.0
    assert bd["summary"]["overall_ready"] is True


def test_local_ocr_pdf_masking_confirmation_gate_and_upload_errors() -> None:
    client, repo, sid, tok, _ = _make_doc_client(ocr_enabled=True, max_upload_bytes=100_000)
    headers = {"Authorization": f"Bearer {tok}", "X-Session-Id": sid}

    # Unconfirmed OCR submission blocked (422)
    assert (
        client.post(
            "/api/v1/documents/check",
            headers=headers,
            json={
                "document_type_id": "dt_domicile",
                "action": "confirm_ocr",
                "explicit_confirmation": False,
            },
        ).status_code
        == 422
    )

    # Unsupported file format (plain text pretending to be PDF) -> 415
    bad_file = client.post(
        "/api/v1/documents/ocr-extract",
        headers=headers,
        data={"document_type_id": "dt_domicile"},
        files={"file": ("fake.pdf", b"not-a-pdf-just-text", "application/pdf")},
    )
    assert bad_file.status_code == 415

    # Synthetic in-memory PDF with 12-digit test Aadhaar, INR amount, and future validity date
    future_date = (NOW + timedelta(days=120)).date().isoformat()
    pdf_bytes = _build_synthetic_pdf(
        f"SYNTHETIC DOC Aadhaar 1234 5678 9012 Income INR 180000 Valid {future_date}"
    )
    ocr_res = client.post(
        "/api/v1/documents/ocr-extract",
        headers=headers,
        data={"document_type_id": "dt_domicile"},
        files={"file": ("synthetic_domicile.pdf", pdf_bytes, "application/pdf")},
    )
    assert ocr_res.status_code == 200
    preview = ocr_res.json()
    assert preview["extraction_engine"] == "pypdf_local"
    assert preview["status"] == "extracted_unconfirmed"
    assert preview["persisted_file"] is False
    assert preview["transmitted_to_external_ai"] is False
    assert preview["requires_explicit_confirmation"] is True
    assert preview["detected_expiry_date"] == future_date
    # 12-digit number MUST be masked cleanly!
    assert "1234 5678 9012" not in str(preview["extracted_fields"])
    assert preview["extracted_fields"]["masked_identifier"] == "XXXX-XXXX-9012"
    # Upload alone does NOT persist into Firestore document_checks
    assert len(repo.docs["document_checks"]) == 0

    # Valid PNG magic bytes without Tesseract degrades safely (no external AI, manual fallback)
    png_stub = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    img_res = client.post(
        "/api/v1/documents/ocr-extract",
        headers=headers,
        data={"document_type_id": "dt_domicile"},
        files={"file": ("scan.png", png_stub, "image/png")},
    )
    assert img_res.status_code == 200
    assert img_res.json()["persisted_file"] is False
    assert img_res.json()["status"] in ("ocr_unavailable", "ocr_uncertain")

    # Explicitly confirm OCR preview -> persists CONFIRMED_PRESENT cleanly with masked identifier
    confirm_res = client.post(
        "/api/v1/documents/check",
        headers=headers,
        json={
            "document_type_id": "dt_domicile",
            "action": "confirm_ocr",
            "expiry_date": future_date,
            "confirmed_fields": preview["extracted_fields"],
            "ocr_confidence": preview["confidence"],
            "explicit_confirmation": True,
            "is_synthetic_sample": True,
        },
    )
    assert confirm_res.status_code == 200
    assert len(repo.docs["document_checks"]) == 1

    # OCR disabled mode -> 503 with manual guidance
    client_disabled, _, sid_d, tok_d, _ = _make_doc_client(ocr_enabled=False)
    dis_res = client_disabled.post(
        "/api/v1/documents/ocr-extract",
        headers={"Authorization": f"Bearer {tok_d}", "X-Session-Id": sid_d},
        data={"document_type_id": "dt_domicile"},
        files={"file": ("doc.pdf", pdf_bytes, "application/pdf")},
    )
    assert dis_res.status_code == 503
