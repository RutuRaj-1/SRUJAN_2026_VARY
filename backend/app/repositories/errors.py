"""Typed exceptions for Firestore client and repository operations."""

from app.exceptions import (
    DocumentAlreadyExistsError,
    DocumentNotFoundError,
    FirestoreError,
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
    RepositoryAccessError,
    RepositoryValidationError,
)

__all__ = [
    "DocumentAlreadyExistsError",
    "DocumentNotFoundError",
    "FirestoreError",
    "FirestoreNotConfiguredError",
    "FirestoreUnavailableError",
    "RepositoryAccessError",
    "RepositoryValidationError",
]
