"""Generate consolidated human-reviewer checklist for the 100 DRAFT schemes and 10 workflows."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.normalizer import DraftCatalogueRecord
from app.schemas.integrity import CatalogueBundle


def generate_checklist(data_root: Path) -> str:
    """Assemble human review checklist across all 100 drafts and 10 workflows."""
    source_probe: dict[str, Any] = {}
    probe_path = data_root / "source_verification_report.json"
    if probe_path.exists():
        raw_probe = json.loads(probe_path.read_text(encoding="utf-8"))
        for rec in raw_probe.get("records", []):
            source_probe[rec["scheme_id"]] = rec

    workflow_schemes: dict[str, dict[str, Any]] = {}
    for wf_path in sorted((data_root / "workflows").glob("*.json")):
        raw = json.loads(wf_path.read_text(encoding="utf-8"))
        bundle = CatalogueBundle.model_validate(raw["bundle"])
        sid = bundle.schemes[0].id
        workflow_schemes[sid] = {
            "file": wf_path.name,
            "rules": len(bundle.eligibility_rules),
            "doc_groups": len(bundle.document_groups),
            "prereq_services": len(bundle.prerequisite_services),
            "steps": len(bundle.application_steps),
        }

    lines = [
        "# JANSETU AI — Consolidated Human Review Checklist & Publishing Guide",
        "",
        "Every curated `DRAFT` scheme and detailed workflow bundle remains unpublished (`REVIEWED_DISCOVERY=0`, `WORKFLOW_READY=0`) until an authorized human reviewer (`reviewer` or `admin` role) verifies official policy evidence and promotes approved JSON bundles into `data/reviewed/<domain>/`.",
        "",
        "## Priority End-to-End Demonstration Journeys",
        "",
        "1. **Journey 1 — Senior Citizen Pension (`social_welfare`):** `shravan-bal-seva-rajya-nivruttivetan-yojana` ([workflow](workflows/social_welfare_shravan_bal.json)) — 65+ Maharashtra pension with Tahsildar Income Certificate prerequisite resolution via Aaple Sarkar.",
        "2. **Journey 2 — Student Scholarship (`education`):** `mahadbt-rajarshi-chhatrapati-shahu-maharaj-shikshan-shulkh-shishyavrutti` ([workflow](workflows/education_mahadbt_rcsm.json)) — Maharashtra technical tuition fee reimbursement with adaptive income/stream rules and conditional/alternative document resolution.",
        "",
        "> **Emulator Isolation Notice:** Until human reviewer sign-off promotes reviewed records into `data/reviewed/`, interactive UI & Playwright E2E demos use explicitly prefixed `e2e_*` fixtures seeded exclusively into the local **Firestore Emulator** via [scripts/seed_e2e_emulator.py](../scripts/seed_e2e_emulator.py). `e2e_*` and synthetic records are strictly rejected from production catalogues.",
        "",
        "## Mandatory Sign-Off Criteria Per Record",
        "",
        "- [ ] **Official Source Reachable & Current:** Confirm latest government portal circular / GO PDF checksum matches extracted summary.",
        "- [ ] **Jurisdiction & Beneficiary Scope:** Confirm Central vs. State (`MH`), individual vs. household vs. business/SHG, and exclusions.",
        "- [ ] **Amounts, Deadlines & Fresh vs. Renewal:** Confirm exact INR caps, academic year / scheme validity dates, or explicit `null` when unpublished.",
        "- [ ] **Workflow Integrity (for the 10 Workflow Bundles):** Verify typed AST rules, conditional `document_groups`, `prerequisite_services`, and ordered `application_steps`.",
        "- [ ] **Independent Reviewer Metadata:** Populate `reviewer_id` (non-null, role `reviewer`/`admin`), `reviewed_at` UTC timestamp, `approval_state=APPROVED`, and verified live `checksum`.",
        "",
        "## Controlled Promotion & Transactional Import Commands",
        "",
        "```powershell",
        "# 1. Place genuinely approved ReviewedCatalogueRecord files under data/reviewed/<domain>/",
        "# 2. Validate cross-domain uniqueness, allowlists, schemas, and zero synthetic violations:",
        "backend\\.venv\\Scripts\\python.exe scripts\\validate_catalogue.py",
        "",
        "# 3. Dry-run import plan (zero Firestore writes):",
        "backend\\.venv\\Scripts\\python.exe scripts\\import_catalogue.py --dry-run",
        "",
        "# 4. Transactional idempotent import as authorized reviewer/admin (Firestore Emulator first):",
        "firebase emulators:exec --only firestore --project demo-jansetu-ai \"backend\\.venv\\Scripts\\python.exe scripts\\import_catalogue.py --execute --stats --check-freshness --role reviewer --operator-id reviewer_lead\"",
        "```",
        "",
        "## Detailed 10 Workflows Review Queue",
        "",
        "| Scheme ID | Domain | Workflow File | Rules | Doc Groups | Prereq Services | Steps | Approval State |",
        "|---|---|---|---:|---:|---:|---:|---|",
    ]
    for sid, meta in sorted(workflow_schemes.items()):
        lines.append(
            f"| `{sid}` | `{meta['file'].split('_')[0]}` | `data/workflows/{meta['file']}` | {meta['rules']} | {meta['doc_groups']} | {meta['prereq_services']} | {meta['steps']} | `[ ] PENDING HUMAN REVIEW` |"
        )

    lines.extend(
        [
            "",
            "## All 100 Draft Schemes Checklist",
            "",
            "| # | Domain | Scheme ID | Official Name | Source Probe | Reviewer Sign-Off |",
            "|---:|---|---|---|---|---|",
        ]
    )

    draft_files = sorted((data_root / "drafts").glob("*/*.json"))
    for idx, path in enumerate(draft_files, start=1):
        rec = DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        probe = source_probe.get(rec.scheme.id)
        if probe:
            probe_label = f"`{probe['status']}`"
        elif "live_http_snapshot_pending" in rec.source_version.evidence_locator:
            probe_label = "`LIVE_SNAPSHOT_PENDING`"
        else:
            probe_label = "`PUBLIC_HTTP_CAPTURED`"
        lines.append(
            f"| {idx} | `{rec.scheme.primary_domain_id}` | `{rec.scheme.id}` | {rec.scheme_version.official_name} | {probe_label} | `[ ]` |"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    data_root = REPO_ROOT / "data"
    content = generate_checklist(data_root)
    (data_root / "HUMAN_REVIEW_CHECKLIST.md").write_text(content, encoding="utf-8")
    print(f"Wrote {data_root / 'HUMAN_REVIEW_CHECKLIST.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
