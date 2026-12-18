"""Typed exceptions for Firestore client and repository operations."""


class FirestoreError(Exception):
    """Base error for Firestore client and repository failures."""


class FirestoreNotConfiguredError(FirestoreError):
    """Raised when Firestore environment settings are not configured."""


class FirestoreUnavailableError(FirestoreError):
    """Raised when Firestore cannot be initialized or reached."""


class RepositoryAccessError(FirestoreError):
    """Raised when an operation violates the server-side authorization boundary."""


class RepositoryValidationError(FirestoreError):
    """Raised when collection names, document IDs, or payloads are invalid."""


class DocumentAlreadyExistsError(FirestoreError):
    """Raised when creating a document whose canonical ID already exists."""


class DocumentNotFoundError(FirestoreError):
    """Raised when updating a document that does not exist."""
