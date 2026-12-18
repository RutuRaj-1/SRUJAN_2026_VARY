"""Abstract repository contracts for Firestore document and transaction operations."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Literal, TypeVar
from pydantic import BaseModel, Field

from app.security.boundary import AccessContext

ResultT = TypeVar("ResultT")

FilterOp = Literal[
    "==",
    "!=",
    "<",
    "<=",
    ">",
    ">=",
    "in",
    "not-in",
    "array_contains",
    "array_contains_any",
]


class QueryFilter(BaseModel):
    """Typed filter predicate for repository queries."""

    field: str
    op: FilterOp
    value: Any


class BatchOperation(BaseModel):
    """Single mutation inside an atomic Firestore batch write."""

    op: Literal["create", "set", "update", "delete"]
    collection: str
    doc_id: str
    data: dict[str, Any] | None = None
    merge: bool = False


class QueryOptions(BaseModel):
    """Pagination and ordering options for repository queries."""

    filters: list[QueryFilter] = Field(default_factory=list)
    order_by: str | None = None
    descending: bool = False
    limit: int | None = Field(default=None, ge=1, le=500)


class TransactionSession(ABC):
    """Authorized read/write operations executed atomically inside a transaction."""

    @abstractmethod
    def get(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        """Read a document inside the transaction (must precede writes in Firestore)."""

    @abstractmethod
    def create(self, collection: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """Stage a document creation inside the transaction."""

    @abstractmethod
    def set(
        self,
        collection: str,
        doc_id: str,
        data: dict[str, Any],
        *,
        merge: bool = False,
    ) -> dict[str, Any]:
        """Stage a document set inside the transaction."""

    @abstractmethod
    def update(self, collection: str, doc_id: str, updates: dict[str, Any]) -> None:
        """Stage a document update inside the transaction."""

    @abstractmethod
    def delete(self, collection: str, doc_id: str) -> None:
        """Stage a document deletion inside the transaction."""


class DocumentRepository(ABC):
    """Repository interface isolating persistence from domain services."""

    @abstractmethod
    def create(
        self,
        collection: str,
        doc_id: str,
        data: dict[str, Any],
        context: AccessContext,
    ) -> dict[str, Any]:
        """Create a new document with a canonical ID."""

    @abstractmethod
    def get(
        self,
        collection: str,
        doc_id: str,
        context: AccessContext,
    ) -> dict[str, Any] | None:
        """Retrieve a document by ID, or None if absent."""

    @abstractmethod
    def update(
        self,
        collection: str,
        doc_id: str,
        updates: dict[str, Any],
        context: AccessContext,
    ) -> dict[str, Any]:
        """Update fields on an existing document and return the updated payload."""

    @abstractmethod
    def delete(
        self,
        collection: str,
        doc_id: str,
        context: AccessContext,
    ) -> bool:
        """Delete a document by ID, returning True if it existed."""

    @abstractmethod
    def query(
        self,
        collection: str,
        context: AccessContext,
        options: QueryOptions | None = None,
    ) -> list[dict[str, Any]]:
        """Query documents matching filters within the caller's authorization scope."""

    @abstractmethod
    def batch_write(
        self,
        operations: list[BatchOperation],
        context: AccessContext,
    ) -> int:
        """Atomically execute up to 500 write operations and return operation count."""

    @abstractmethod
    def run_transaction(
        self,
        fn: Callable[[TransactionSession], ResultT],
        context: AccessContext,
    ) -> ResultT:
        """Execute a unit of work atomically inside a Firestore transaction."""
