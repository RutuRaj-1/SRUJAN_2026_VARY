"""Firestore client manager and repository exports."""

from app.repositories.base import (
    BatchOperation,
    DocumentRepository,
    FilterOp,
    QueryFilter,
    QueryOptions,
    TransactionSession,
)
from app.repositories.errors import (
    DocumentAlreadyExistsError,
    DocumentNotFoundError,
    FirestoreError,
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
    RepositoryAccessError,
    RepositoryValidationError,
)
from app.repositories.firebase_client import (
    FirestoreAuthMode,
    FirestoreClientManager,
    FirestoreConnectionState,
    FirestoreHealthStatus,
)
from app.repositories.firestore import FirestoreRepository
from app.repositories.validated_store import ValidatedFirestoreStore

__all__ = [
    "BatchOperation",
    "DocumentAlreadyExistsError",
    "DocumentNotFoundError",
    "DocumentRepository",
    "FilterOp",
    "FirestoreAuthMode",
    "FirestoreClientManager",
    "FirestoreConnectionState",
    "FirestoreError",
    "FirestoreHealthStatus",
    "FirestoreNotConfiguredError",
    "FirestoreRepository",
    "FirestoreUnavailableError",
    "QueryFilter",
    "QueryOptions",
    "RepositoryAccessError",
    "RepositoryValidationError",
    "TransactionSession",
    "ValidatedFirestoreStore",
]
