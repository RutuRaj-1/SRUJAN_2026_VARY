"""Unit tests verifying Firestore indexes and deny-by-default security rules."""

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_firestore_indexes_cover_planned_queries() -> None:
    indexes_path = REPO_ROOT / "firestore.indexes.json"
    data = json.loads(indexes_path.read_text(encoding="utf-8"))
    collections = {entry["collectionGroup"] for entry in data["indexes"]}

    expected = {
        "schemes",
        "scheme_versions",
        "eligibility_rules",
        "document_groups",
        "dependency_edges",
        "application_steps",
        "facts",
        "evaluations",
        "plans",
        "plan_tasks",
        "status_events",
        "conversation_turns",
    }
    assert expected.issubset(collections)
    for entry in data["indexes"]:
        assert entry["queryScope"] == "COLLECTION"
        assert len(entry["fields"]) >= 2


def test_firestore_rules_remain_deny_by_default() -> None:
    rules_text = (REPO_ROOT / "firestore.rules").read_text(encoding="utf-8")
    assert "allow read, write: if false;" in rules_text
