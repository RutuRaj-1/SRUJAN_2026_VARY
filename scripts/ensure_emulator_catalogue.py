"""Idempotent local Firestore Emulator catalogue seeder (never touches live Firestore)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.ingestion.publisher import compute_catalogue_stats, import_reviewed_catalogue
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.security.boundary import AccessContext, CATALOGUE_COLLECTIONS, CITIZEN_SCOPED_COLLECTIONS, OPERATIONAL_COLLECTIONS


def _assert_emulator_only() -> tuple[str, str]:
    emulator_host = (os.getenv("FIRESTORE_EMULATOR_HOST") or "").strip()
    project_id = (os.getenv("FIREBASE_PROJECT_ID") or "").strip()
    if not emulator_host:
        raise RuntimeError("REFUSED: FIRESTORE_EMULATOR_HOST must be set. Never run against live Firestore.")
    if project_id != "demo-jansetu-ai":
        raise RuntimeError(
            f"REFUSED: FIREBASE_PROJECT_ID must be 'demo-jansetu-ai' (got '{project_id or '<empty>'}')."
        )
    return project_id, emulator_host


def count_collections(repo: FirestoreRepository, context: AccessContext) -> dict[str, int]:
    all_cols = sorted(CATALOGUE_COLLECTIONS | CITIZEN_SCOPED_COLLECTIONS | OPERATIONAL_COLLECTIONS)
    counts: dict[str, int] = {}
    client = repo._get_client()
    for col in all_cols:
        snaps = client.collection(col).get()
        counts[col] = len(snaps)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Ensure local Firestore emulator has the 100 approved reviewed schemes.")
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--force", action="store_true", help="Run idempotent transactional import even if schemes exist.")
    parser.add_argument("--stats-only", action="store_true", help="Only print current emulator collection counts.")
    args = parser.parse_args()

    project_id, emulator_host = _assert_emulator_only()
    settings = Settings(
        app_env="development",
        demo_mode=True,
        firebase_project_id=project_id,
        firestore_emulator_host=emulator_host,
        google_application_credentials=None,
    )
    manager = FirestoreClientManager(settings)
    repo = FirestoreRepository(manager)
    ctx = AccessContext(actor_role="admin", owner_id="local_emulator_seed")

    try:
        existing_counts = count_collections(repo, ctx)
        existing_schemes = existing_counts.get("schemes", 0)
        imported = None

        if not args.stats_only and (existing_schemes == 0 or args.force):
            result = import_reviewed_catalogue(
                args.data_dir,
                repository=repo,
                context=ctx,
            )
            imported = {
                "records_processed": result.records_processed,
                "published_count": result.published_count,
                "skipped_idempotent_count": result.skipped_idempotent_count,
                "audit_events_count": len(result.audit_event_ids),
            }
            existing_counts = count_collections(repo, ctx)

        stats = compute_catalogue_stats(repo, ctx, data_root=args.data_dir)
        payload = {
            "project_id": project_id,
            "emulator_host": emulator_host,
            "already_populated": existing_schemes > 0 and imported is None,
            "import_result": imported,
            "collection_counts": {k: v for k, v in existing_counts.items() if v > 0},
            "catalogue_stats": {
                "unique_schemes_total": stats.unique_schemes_total,
                "unique_schemes_by_domain": stats.unique_schemes_by_domain,
                "draft_count": stats.draft_count,
                "reviewed_discovery_count": stats.reviewed_discovery_count,
                "workflow_ready_count": stats.workflow_ready_count,
                "stale_count": stats.stale_count,
                "archived_count": stats.archived_count,
                "flagged_for_review_count": stats.flagged_for_review_count,
            },
        }
        print(json.dumps(payload, indent=2))
        return 0
    finally:
        manager.reset()


if __name__ == "__main__":
    raise SystemExit(main())
