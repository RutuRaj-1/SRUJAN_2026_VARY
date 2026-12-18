"""Server-side authorization boundary for Firestore repository operations."""

import re
from typing import Literal
from pydantic import BaseModel

from app.exceptions import RepositoryAccessError, RepositoryValidationError

ActorRole = Literal["system", "citizen", "editor", "reviewer", "admin"]
OperationType = Literal["read", "write"]

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

CATALOGUE_COLLECTIONS = frozenset(
    {
        "domains",
        "schemes",
        "source_versions",
        "scheme_versions",
        "scheme_localizations",
        "fields",
        "eligibility_rules",
        "document_types",
        "document_groups",
        "document_group_members",
        "prerequisite_services",
        "dependency_edges",
        "application_steps",
    }
)

CITIZEN_SCOPED_COLLECTIONS = frozenset(
    {
        "sessions",
        "facts",
        "document_checks",
        "evaluations",
        "plans",
        "plan_tasks",
        "status_events",
        "conversation_turns",
    }
)

OPERATIONAL_COLLECTIONS = frozenset({"feedback", "audit", "aggregate_events"})
EDITORIAL_ROLES = frozenset({"editor", "reviewer", "admin", "system"})
PRIVILEGED_ROLES = frozenset({"admin", "system"})


class AccessContext(BaseModel):
    """Explicit authorization context required by repository operations."""

    actor_role: ActorRole
    session_id: str | None = None
    owner_id: str | None = None


def validate_identifier(value: str, label: str) -> str:
    """Validate collection name or document ID to prevent path traversal."""
    if not isinstance(value, str) or not _SAFE_SEGMENT_RE.fullmatch(value):
        raise RepositoryValidationError(f"Invalid {label} identifier.")
    return value


def authorize_collection_access(
    context: AccessContext,
    collection: str,
    operation: OperationType,
    record_session_id: str | None = None,
    record_owner_id: str | None = None,
) -> None:
    """Enforce server-side access rules since Firebase Admin SDK bypasses client rules."""
    validate_identifier(collection, "collection")

    if collection.startswith("_smoke_"):
        if context.actor_role not in PRIVILEGED_ROLES:
            raise RepositoryAccessError("Smoke collections require system or admin access.")
        return

    if collection in CATALOGUE_COLLECTIONS:
        if operation == "write" and context.actor_role not in EDITORIAL_ROLES:
            raise RepositoryAccessError("Catalogue writes require an editorial or system role.")
        return

    if collection in CITIZEN_SCOPED_COLLECTIONS:
        if context.actor_role in PRIVILEGED_ROLES:
            return
        if context.actor_role == "citizen":
            if not context.session_id:
                raise RepositoryAccessError("Citizen operations require an active session scope.")
            if record_session_id is not None and record_session_id != context.session_id:
                raise RepositoryAccessError("Cross-session access is forbidden.")
            if record_owner_id is not None and record_owner_id != context.owner_id:
                raise RepositoryAccessError("Cross-owner access is forbidden.")
            return
        raise RepositoryAccessError("Role is not permitted on citizen-scoped collections.")

    if collection in OPERATIONAL_COLLECTIONS:
        if operation == "read" and context.actor_role not in PRIVILEGED_ROLES:
            raise RepositoryAccessError("Operational log reads require admin or system access.")
        if context.actor_role == "citizen" and collection != "feedback":
            raise RepositoryAccessError("Citizens cannot write directly to audit/aggregate logs.")
        return

    raise RepositoryAccessError(f"Collection '{collection}' is not in the authorized allowlist.")
