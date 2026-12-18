"""Authorized non-bypassing live HTTP source verification for pending draft schemes.

Attempts HTTP GET verification of official URLs across all curated `DRAFT` schemes
marked `live_http_snapshot_pending` using the existing `SafeHttpFetcher` (which enforces
host allowlists, `robots.txt`, per-host rate limits, bounded retries, and strict
401/403/CAPTCHA refusal). Never bypasses restrictions or auto-approves `DRAFT` records.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.errors import SourceFetchError, SourcePolicyError
from app.ingestion.fetcher import SafeHttpFetcher
from app.ingestion.manifest import load_manifest
from app.ingestion.normalizer import DraftCatalogueRecord


def verify_pending_sources(
    data_root: Path,
    *,
    timeout_seconds: float = 4.0,
    rate_limit_seconds: float = 0.2,
) -> dict[str, Any]:
    """Check live HTTP reachability for all pending snapshot drafts without mutating state."""
    manifest = load_manifest(data_root / "sources" / "manifest.json")
    fetcher = SafeHttpFetcher(
        manifest,
        timeout_seconds=timeout_seconds,
        max_retries=0,
    )

    pending_drafts: list[tuple[Path, DraftCatalogueRecord]] = []
    all_drafts_count = 0
    for path in sorted((data_root / "drafts").glob("*/*.json")):
        all_drafts_count += 1
        rec = DraftCatalogueRecord.model_validate_json(path.read_text(encoding="utf-8"))
        if "live_http_snapshot_pending" in rec.source_version.evidence_locator:
            pending_drafts.append((path, rec))

    # Deduplicate fragment anchors (#...) so identical URLs are probed politely once
    url_cache: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    outcome_counts: Counter[str] = Counter()

    try:
        for path, rec in pending_drafts:
            raw_url = str(rec.source_version.url)
            base_url = raw_url.split("#", 1)[0]

            if base_url not in url_cache:
                try:
                    fetched = fetcher.fetch(base_url, rate_limit_seconds=rate_limit_seconds)
                    url_cache[base_url] = {
                        "status": "REACHABLE_HTTP_200",
                        "http_status": fetched.status_code,
                        "final_url": fetched.final_url,
                        "content_type": fetched.content_type,
                        "content_bytes": len(fetched.content),
                        "live_sha256": fetched.checksum,
                        "error": None,
                    }
                except SourcePolicyError as exc:
                    url_cache[base_url] = {
                        "status": "BLOCKED_POLICY_OR_ACCESS",
                        "http_status": None,
                        "final_url": None,
                        "content_type": None,
                        "content_bytes": 0,
                        "live_sha256": None,
                        "error": str(exc),
                    }
                except SourceFetchError as exc:
                    url_cache[base_url] = {
                        "status": "INACCESSIBLE_OR_NETWORK_ERROR",
                        "http_status": None,
                        "final_url": None,
                        "content_type": None,
                        "content_bytes": 0,
                        "live_sha256": None,
                        "error": str(exc),
                    }
                print(
                    f"[{len(url_cache)}] {url_cache[base_url]['status']} :: {base_url}",
                    flush=True,
                )

            probe = url_cache[base_url]
            outcome_counts[probe["status"]] += 1
            results.append(
                {
                    "scheme_id": rec.scheme.id,
                    "domain": rec.scheme.primary_domain_id,
                    "official_name": rec.scheme_version.official_name,
                    "source_id": rec.source_version.source_id,
                    "url": raw_url,
                    "base_url": base_url,
                    "draft_file": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
                    **probe,
                }
            )
    finally:
        fetcher.close()

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "total_draft_schemes": all_drafts_count,
        "pending_snapshot_records_checked": len(pending_drafts),
        "unique_base_urls_probed": len(url_cache),
        "summary_counts": dict(outcome_counts),
        "unique_url_results": url_cache,
        "records": results,
    }


def write_reports(data_root: Path, report: dict[str, Any]) -> None:
    """Persist machine-readable and Markdown verification reports under data/."""
    (data_root / "source_verification_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    counts = report["summary_counts"]
    lines = [
        "# JANSETU AI — Live HTTP Source Verification Report",
        "",
        f"- **Checked At (UTC):** {report['checked_at']}",
        f"- **Draft Schemes Scanned:** {report['total_draft_schemes']}",
        f"- **Pending Snapshot Records Audited (`live_http_snapshot_pending`):** {report['pending_snapshot_records_checked']}",
        f"- **Unique Official Base URLs Probed (Allowlisted + `robots.txt` + Rate-Limited):** {report['unique_base_urls_probed']}",
        f"- **Reachable (HTTP 200 without CAPTCHA/Auth gate):** {counts.get('REACHABLE_HTTP_200', 0)} records",
        f"- **Blocked by Policy / 401 / 403 / CAPTCHA / `robots.txt` (not bypassed):** {counts.get('BLOCKED_POLICY_OR_ACCESS', 0)} records",
        f"- **Inaccessible / Timeout / HTTP Error / Redirect Loop:** {counts.get('INACCESSIBLE_OR_NETWORK_ERROR', 0)} records",
        "",
        "> **Note:** Reachable HTTP 200 snapshots still require explicit human reviewer sign-off before promotion from `data/drafts/` to `data/reviewed/`.",
        "",
        "## Unique Source URL Probe Results",
        "",
        "| Base URL | Status | HTTP | Bytes | Detail / Reason |",
        "|---|---|---:|---:|---|",
    ]
    for url, info in sorted(report["unique_url_results"].items()):
        err = (info.get("error") or "OK (live checksum captured)").replace("|", "\\|")
        if len(err) > 120:
            err = err[:117] + "..."
        http_code = info.get("http_status") or "—"
        lines.append(
            f"| {url} | `{info['status']}` | {http_code} | {info['content_bytes']} | {err} |"
        )

    lines.extend(["", "## Per-Record Summary (All 80 Pending Snapshot Schemes)", ""])
    lines.append("| Scheme ID | Domain | Base URL | Probe Status |")
    lines.append("|---|---|---|---|")
    for row in report["records"]:
        lines.append(
            f"| `{row['scheme_id']}` | `{row['domain']}` | {row['base_url']} | `{row['status']}` |"
        )

    (data_root / "SOURCE_VERIFICATION_REPORT.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    report = verify_pending_sources(REPO_ROOT / "data")
    write_reports(REPO_ROOT / "data", report)
    print(
        json.dumps(
            {
                "checked_at": report["checked_at"],
                "pending_snapshot_records_checked": report["pending_snapshot_records_checked"],
                "unique_base_urls_probed": report["unique_base_urls_probed"],
                "summary_counts": report["summary_counts"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
