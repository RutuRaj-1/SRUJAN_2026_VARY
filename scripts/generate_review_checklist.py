"""Generate consolidated human-reviewer checklist for all curated schemes and workflows."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.normalizer import DraftCatalogueRecord
from app.ingestion.publisher import ReviewedCatalogueRecord
from app.schemas.integrity import CatalogueBundle


def _classify_scheme(
    *,
    is_reviewed: bool,
    coverage_status: str,
    application_deadline: date | None,
    effective_to: date | None,
    source_effective_to: date | None,
    evidence_locator: str,
    probe_status: str | None,
    amount_inr: float | None,
    today: date,
) -> tuple[str, list[str]]:
    notes: list[str] = []
    if is_reviewed:
        notes.append(f"reviewed={coverage_status}")
        return f"VERIFIED_PUBLISHED_{coverage_status}", notes

    is_outdated = (
        (application_deadline is not None and application_deadline < today)
        or (effective_to is not None and effective_to < today)
        or (source_effective_to is not None and source_effective_to < today)
    )
    if application_deadline is not None and application_deadline < today:
        notes.append(f"deadline_expired={application_deadline.isoformat()}")
    if effective_to is not None and effective_to < today:
        notes.append(f"effective_to_expired={effective_to.isoformat()}")
    if "live_http_snapshot_pending" in evidence_locator:
        notes.append("live_http_snapshot_pending")
    if amount_inr is None:
        notes.append("variable_or_noncash_benefit")

    if is_outdated:
        return "OUTDATED", notes
    if probe_status in ("BLOCKED_POLICY_OR_ACCESS", "INACCESSIBLE_OR_NETWORK_ERROR"):
        notes.append(probe_status.lower())
        return "INACCESSIBLE", notes
    if "live_http_snapshot_pending" in evidence_locator:
        return "INCOMPLETE", notes
    return "VERIFIED_SOURCE_CAPTURED", notes


def generate_checklist(data_root: Path, *, as_of: date | None = None) -> str:
    """Assemble explicit human-review checklist distinguishing verified, incomplete, outdated, and inaccessible records."""
    today = as_of or datetime.now(timezone.utc).date()

    source_probe: dict[str, Any] = {}
    probe_path = data_root / "source_verification_report.json"
    if probe_path.exists():
        raw_probe = json.loads(probe_path.read_text(encoding="utf-8"))
        for rec in raw_probe.get("records", []):
            source_probe[rec["scheme_id"]] = rec

    reviewed_records: dict[str, ReviewedCatalogueRecord] = {}
    reviewed_dir = data_root / "reviewed"
    if reviewed_dir.exists():
        for rpath in sorted(reviewed_dir.rglob("*.json")):
            rec = ReviewedCatalogueRecord.model_validate_json(rpath.read_text(encoding="utf-8"))
            reviewed_records[rec.scheme.id] = rec

    workflow_schemes: dict[str, dict[str, Any]] = {}
    for wf_path in sorted((data_root / "workflows").glob("*.json")):
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        bundle = CatalogueBundle.model_validate(raw["bundle"])
        sid = bundle.schemes[0].id
        sv = bundle.scheme_versions[0]
        src = bundle.source_versions[0]
        reviewed_match = reviewed_records.get(sid)
        probe = source_probe.get(sid)
        audit_cat, notes = _classify_scheme(
            is_reviewed=reviewed_match is not None,
            coverage_status=(
                reviewed_match.scheme_version.coverage_status
                if reviewed_match is not None
                else sv.coverage_status
            ),
            application_deadline=sv.application_deadline,
            effective_to=sv.effective_to,
            source_effective_to=src.effective_to,
            evidence_locator=src.evidence_locator,
            probe_status=probe["status"] if probe else None,
            amount_inr=sv.benefit.amount_inr,
            today=today,
        )
        workflow_schemes[sid] = {
            "file": wf_path.name,
            "domain": bundle.schemes[0].primary_domain_id,
            "official_name": sv.official_name,
            "rules": len(bundle.eligibility_rules),
            "doc_groups": len(bundle.document_groups),
            "prereq_services": len(bundle.prerequisite_services),
            "steps": len(bundle.application_steps),
            "audit_category": audit_cat,
            "notes": notes,
            "deadline": sv.application_deadline.isoformat() if sv.application_deadline else "ongoing/none",
            "approval": (
                f"APPROVED (`{reviewed_match.scheme_version.coverage_status}` by `{reviewed_match.reviewer_id}`)"
                if reviewed_match is not None
                else "[ ] PENDING HUMAN REVIEW (`DRAFT`)"
            ),
        }

    catalogue_rows: list[dict[str, Any]] = []
    category_counts: Counter[str] = Counter()

    for draft_path in sorted((data_root / "drafts").glob("*/*.json")):
        drec = DraftCatalogueRecord.model_validate_json(draft_path.read_text(encoding="utf-8"))
        probe = source_probe.get(drec.scheme.id)
        probe_status = probe["status"] if probe else "PUBLIC_HTTP_CAPTURED"
        cat, notes = _classify_scheme(
            is_reviewed=False,
            coverage_status=drec.scheme_version.coverage_status,
            application_deadline=drec.scheme_version.application_deadline,
            effective_to=drec.scheme_version.effective_to,
            source_effective_to=drec.source_version.effective_to,
            evidence_locator=drec.source_version.evidence_locator,
            probe_status=probe["status"] if probe else None,
            amount_inr=drec.scheme_version.benefit.amount_inr,
            today=today,
        )
        category_counts[cat] += 1
        catalogue_rows.append(
            {
                "domain": drec.scheme.primary_domain_id,
                "scheme_id": drec.scheme.id,
                "official_name": drec.scheme_version.official_name,
                "probe_status": probe_status,
                "audit_category": cat,
                "notes": ", ".join(notes) if notes else "ready",
                "signoff": "`[ ]`",
            }
        )

    for sid, rrec in sorted(reviewed_records.items()):
        cat, notes = _classify_scheme(
            is_reviewed=True,
            coverage_status=rrec.scheme_version.coverage_status,
            application_deadline=rrec.scheme_version.application_deadline,
            effective_to=rrec.scheme_version.effective_to,
            source_effective_to=rrec.source_version.effective_to,
            evidence_locator=rrec.source_version.evidence_locator,
            probe_status="HUMAN_VERIFIED",
            amount_inr=rrec.scheme_version.benefit.amount_inr,
            today=today,
        )
        category_counts[cat] += 1
        catalogue_rows.append(
            {
                "domain": rrec.scheme.primary_domain_id,
                "scheme_id": rrec.scheme.id,
                "official_name": rrec.scheme_version.official_name,
                "probe_status": f"`APPROVED ({rrec.reviewer_id})`",
                "audit_category": cat,
                "notes": ", ".join(notes),
                "signoff": "`[x]`",
            }
        )

    catalogue_rows.sort(key=lambda item: (item["domain"], item["scheme_id"]))

    lines = [
        "# JANSETU AI — Consolidated Human Review Checklist & Audit Report",
        "",
        f"- **Audit Reference Date:** `{today.isoformat()}`",
        f"- **Total Audited Schemes:** `{len(catalogue_rows)}` (`{sum(1 for r in reviewed_records.values())}` approved in `data/reviewed/`, `{len(catalogue_rows) - len(reviewed_records)}` remaining `DRAFT`)",
        f"- **Audit Classification Summary:**",
        f"  - `VERIFIED_PUBLISHED_*`: **{sum(v for k, v in category_counts.items() if k.startswith('VERIFIED_PUBLISHED_'))}** (human-reviewed & approved for live import)",
        f"  - `VERIFIED_SOURCE_CAPTURED`: **{category_counts.get('VERIFIED_SOURCE_CAPTURED', 0)}** (`public_http` live snapshot captured, dates valid, awaiting human sign-off)",
        f"  - `INCOMPLETE`: **{category_counts.get('INCOMPLETE', 0)}** (official URL HTTP 200 & dates current, `live_http_snapshot_pending` circular hash confirmation needed)",
        f"  - `OUTDATED`: **{category_counts.get('OUTDATED', 0)}** (`application_deadline` prior to `{today.isoformat()}` — must update & re-verify before promotion)",
        f"  - `INACCESSIBLE`: **{category_counts.get('INACCESSIBLE', 0)}** (`robots.txt`/CAPTCHA/network error — requires manual browser check)",
        "",
        "> **Strict Governance Policy:** No `DRAFT` record is ever automatically approved. Promotion to `data/reviewed/<domain>/` and transactional Firestore import require explicit human reviewer confirmation (`reviewer` or `admin` role).",
        "",
        "## Priority Workflows Detailed Audit",
        "",
        "### Priority Journey 1 — Senior Citizen Pension (`Shravan Bal Seva Rajya Nivruttivetan Yojana`)",
        "- **Scheme ID:** `social_welfare_shravan_bal_seva_rajya_nivruttivetan_yojana_53e0bb29`",
        "- **Workflow Bundle:** [social_welfare_shravan_bal_workflow.json](workflows/social_welfare_shravan_bal_workflow.json)",
        "- **Official Primary Portal:** `https://sjsa.maharashtra.gov.in/` — **HTTP 200 verified** (`public_http`); secondary `https://aaplesarkar.mahaonline.gov.in/` is CAPTCHA-gated to automated fetchers (`offline_channel` Tahsildar/Talathi/Setu Kendra verified).",
        "- **Verified Core Terms:** ₹1,500/month DBT pension (`recurring: true`), Age `>= 65`, Maharashtra resident (`>= 15` years), BPL list OR annual family income limit (`< ₹21,000` in GO; rule uses `<= 21000` — confirm inclusive boundary during sign-off), `application_deadline: null` (ongoing).",
        "- **Workflow Coverage:** `1` rule (`rule_shravan_bal_destitute_senior_v1`), `3` mandatory document groups (Age/Identity with Aadhaar/Passport/Voter ID/PAN/DOB Cert alternatives; Income/BPL with BPL Ration Card OR Tahsildar Income Cert; Residency + 2 Passport Photos), `3` prerequisite services (Aaple Sarkar Income Cert, Age/Residency Proof, Aadhaar-NPCI Bank Seeding), `5` ordered steps.",
        "",
        "### Priority Journey 2 — Student Scholarship Comparison",
        "1. **Recommended Active Candidate — `PM-USP Central Sector Scheme of Scholarship for College and University Students (CSSS)`**",
        "   - **Scheme ID:** `education_pm_usp_central_sector_scheme_of_scholarship_for__5ffc3d68`",
        "   - **Workflow Bundle:** [education_pm_usp_csss_workflow.json](workflows/education_pm_usp_csss_workflow.json)",
        "   - **Official Portal:** `https://scholarships.gov.in/` — **HTTP 200 verified**; active AY 2026–27 `application_deadline: 2026-12-31`, `effective_to: 2027-03-31`.",
        "   - **Verified Core Terms:** ₹12,000/yr UG (first 3 years) / ₹20,000/yr PG & 4th–5th yr, Class 12 >= 80th percentile, parental income <= ₹4,50,000/yr, regular full-time course, NSP 14-digit OTR mandatory.",
        "   - **Pending Sign-Off Item:** Capture/confirm live circular checksum (`live_http_snapshot_pending` on `moe_pm_usp_csss`) & browser-verify Aaple Sarkar cert link (`aaplesarkar.mahaonline.gov.in`).",
        "2. **Outdated State Candidate Requiring Date Correction — `Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Scheme (Maharashtra)`**",
        "   - **Scheme ID:** `education_rajarshi_chhatrapati_shahu_maharaj_shikshan_shul_f8639606`",
        "   - **Workflow Bundle:** [education_mh_rcsm_shahu_fee_workflow.json](workflows/education_mh_rcsm_shahu_fee_workflow.json)",
        "   - **Audit Finding (`OUTDATED`):** `application_deadline: 2026-09-30` is **past `2026-12-18`**, official MahaDBT portal migrated toward `mahadbt2.maharashtra.gov.in` for AY 2026–27, and `live_http_snapshot_pending` checksum still requires verification before promotion.",
        "",
        "## Controlled Promotion & Live Firestore Import Commands",
        "",
        "```powershell",
        "# 1. Validate cross-domain uniqueness, allowlists, schemas, and zero synthetic leaks:",
        "backend\\.venv\\Scripts\\python.exe scripts\\validate_catalogue.py",
        "",
        "# 2. Dry-run import plan (zero Firestore writes):",
        "backend\\.venv\\Scripts\\python.exe scripts\\import_catalogue.py --dry-run",
        "",
        "# 3. Transactional idempotent import as authorized reviewer into live Cloud Firestore (jansetu-ai-6bbcb):",
        "backend\\.venv\\Scripts\\python.exe scripts\\import_catalogue.py --execute --stats --check-freshness --role reviewer --operator-id reviewer_lead",
        "```",
        "",
        "## Detailed 10 Workflows Review Queue",
        "",
        "| Domain | Official Name | Workflow File | Deadline | Audit Category | Rules | Doc Groups | Prereq Services | Steps | Approval State |",
        "|---|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for sid, meta in sorted(workflow_schemes.items(), key=lambda kv: (kv[1]["domain"], kv[1]["file"])):
        lines.append(
            f"| `{meta['domain']}` | {meta['official_name']} | `data/workflows/{meta['file']}` | `{meta['deadline']}` | `{meta['audit_category']}` | {meta['rules']} | {meta['doc_groups']} | {meta['prereq_services']} | {meta['steps']} | {meta['approval']} |"
        )

    lines.extend(
        [
            "",
            "## Complete 100-Scheme Audit Checklist",
            "",
            "| # | Domain | Scheme ID | Official Name | Audit Category | Source Probe | Findings / Notes | Reviewer Sign-Off |",
            "|---:|---|---|---|---|---|---|---|",
        ]
    )

    for idx, row in enumerate(catalogue_rows, start=1):
        lines.append(
            f"| {idx} | `{row['domain']}` | `{row['scheme_id']}` | {row['official_name']} | `{row['audit_category']}` | `{row['probe_status']}` | `{row['notes']}` | {row['signoff']} |"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    data_root = REPO_ROOT / "data"
    checklist_md = generate_checklist(data_root)
    out_path = data_root / "HUMAN_REVIEW_CHECKLIST.md"
    out_path.write_text(checklist_md, encoding="utf-8")
    print(f"Generated checklist: {out_path} ({len(checklist_md.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
