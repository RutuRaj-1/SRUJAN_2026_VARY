"""Unit tests for FirestoreRepository CRUD, queries, batches, and access boundary."""

from copy import deepcopy
from typing import Any
from unittest.mock import MagicMock

from google.api_core.exceptions import AlreadyExists, NotFound, ServiceUnavailable
import pytest

from app.config import Settings
from app.repositories.base import BatchOperation, QueryFilter, QueryOptions
from app.repositories.errors import (
    DocumentAlreadyExistsError,
    DocumentNotFoundError,
    FirestoreUnavailableError,
    RepositoryAccessError,
    RepositoryValidationError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.security.boundary import AccessContext


class _FakeSnapshot:
    def __init__(self, doc_id: str, data: dict[str, Any] | None) -> None:
        self.id = doc_id
        self._data = deepcopy(data)
        self.exists = data is not None

    def to_dict(self) -> dict[str, Any] | None:
        return deepcopy(self._data) if self._data is not None else None


class _FakeTransaction:
    def __init__(self, client: "_FakeFirestoreClient") -> None:
        self._client = client
        self._read_only = False
        self._max_attempts = 1
        self._id: bytes | None = b"fake-txn-id"
        self._snapshot_backup: dict[str, dict[str, dict[str, Any]]] | None = None
        self._ops: list[tuple[str, _FakeDocRef, Any, bool]] = []

    def _clean_up(self) -> None:
        self._ops = []

    def _begin(self, retry_id: Any = None) -> None:
        self._snapshot_backup = deepcopy(self._client.collections)
        self._ops = []

    def get(self, ref: _FakeDocRef) -> _FakeSnapshot:
        return ref.get()

    def create(self, ref: _FakeDocRef, data: dict[str, Any]) -> None:
        self._ops.append(("create", ref, data, False))

    def set(self, ref: _FakeDocRef, data: dict[str, Any], merge: bool = False) -> None:
        self._ops.append(("set", ref, data, merge))

    def update(self, ref: _FakeDocRef, data: dict[str, Any]) -> None:
        self._ops.append(("update", ref, data, False))

    def delete(self, ref: _FakeDocRef) -> None:
        self._ops.append(("delete", ref, None, False))

    def _commit(self) -> None:
        for op, ref, data, merge in self._ops:
            if op == "create":
                ref.create(data)
            elif op == "set":
                ref.set(data, merge=merge)
            elif op == "update":
                ref.update(data)
            elif op == "delete":
                ref.delete()
        self._snapshot_backup = None

    def _rollback(self) -> None:
        if self._snapshot_backup is not None:
            self._client.collections = self._snapshot_backup
            self._snapshot_backup = None
        self._ops = []


class _FakeDocRef:
    def __init__(self, store: dict[str, dict[str, Any]], doc_id: str) -> None:
        self._store = store
        self.id = doc_id

    def create(self, data: dict[str, Any]) -> None:
        if self.id in self._store:
            raise AlreadyExists("already exists")
        self._store[self.id] = deepcopy(data)

    def set(self, data: dict[str, Any], merge: bool = False) -> None:
        if merge and self.id in self._store:
            self._store[self.id].update(deepcopy(data))
        else:
            self._store[self.id] = deepcopy(data)

    def update(self, updates: dict[str, Any]) -> None:
        if self.id not in self._store:
            raise NotFound("missing")
        self._store[self.id].update(deepcopy(updates))

    def delete(self) -> None:
        self._store.pop(self.id, None)

    def get(self, transaction: Any = None) -> _FakeSnapshot:
        return _FakeSnapshot(self.id, self._store.get(self.id))


class _FakeQuery:
    def __init__(self, store: dict[str, dict[str, Any]]) -> None:
        self._store = store
        self._filters: list[Any] = []
        self._order_field: str | None = None
        self._descending = False
        self._limit: int | None = None

    def where(self, *, filter: Any) -> "_FakeQuery":
        clone = _FakeQuery(self._store)
        clone._filters = [*self._filters, filter]
        clone._order_field = self._order_field
        clone._descending = self._descending
        clone._limit = self._limit
        return clone

    def order_by(self, field: str, direction: str = "ASCENDING") -> "_FakeQuery":
        clone = _FakeQuery(self._store)
        clone._filters = list(self._filters)
        clone._order_field = field
        clone._descending = direction == "DESCENDING"
        clone._limit = self._limit
        return clone

    def limit(self, count: int) -> "_FakeQuery":
        clone = _FakeQuery(self._store)
        clone._filters = list(self._filters)
        clone._order_field = self._order_field
        clone._descending = self._descending
        clone._limit = count
        return clone

    def get(self) -> list[_FakeSnapshot]:
        items: list[tuple[str, dict[str, Any]]] = []
        for doc_id, data in self._store.items():
            matched = True
            for f in self._filters:
                val = data.get(f.field_path)
                if f.op_string == "==" and val != f.value:
                    matched = False
                elif f.op_string == ">=" and (val is None or val < f.value):
                    matched = False
            if matched:
                items.append((doc_id, data))

        if self._order_field:
            items.sort(
                key=lambda item: item[1].get(self._order_field, ""),
                reverse=self._descending,
            )
        if self._limit is not None:
            items = items[: self._limit]

        return [_FakeSnapshot(doc_id, data) for doc_id, data in items]


class _FakeCollection(_FakeQuery):
    def document(self, doc_id: str) -> _FakeDocRef:
        return _FakeDocRef(self._store, doc_id)


class _FakeBatch:
    def __init__(self) -> None:
        self._ops: list[tuple[str, _FakeDocRef, Any, bool]] = []

    def create(self, ref: _FakeDocRef, data: dict[str, Any]) -> None:
        self._ops.append(("create", ref, data, False))

    def set(self, ref: _FakeDocRef, data: dict[str, Any], merge: bool = False) -> None:
        self._ops.append(("set", ref, data, merge))

    def update(self, ref: _FakeDocRef, data: dict[str, Any]) -> None:
        self._ops.append(("update", ref, data, False))

    def delete(self, ref: _FakeDocRef) -> None:
        self._ops.append(("delete", ref, None, False))

    def commit(self) -> None:
        for op, ref, data, merge in self._ops:
            if op == "create":
                ref.create(data)
            elif op == "set":
                ref.set(data, merge=merge)
            elif op == "update":
                ref.update(data)
            elif op == "delete":
                ref.delete()


class _FakeFirestoreClient:
    def __init__(self) -> None:
        self.collections: dict[str, dict[str, dict[str, Any]]] = {}

    def collection(self, name: str) -> _FakeCollection:
        store = self.collections.setdefault(name, {})
        return _FakeCollection(store)

    def batch(self) -> _FakeBatch:
        return _FakeBatch()

    def transaction(self) -> _FakeTransaction:
        return _FakeTransaction(self)


def _make_repo() -> tuple[FirestoreRepository, FirestoreClientManager, _FakeFirestoreClient]:
    settings = Settings(_env_file=None, firestore_emulator_host="127.0.0.1:8080")
    manager = FirestoreClientManager(settings)
    fake_client = _FakeFirestoreClient()
    manager._client = fake_client  # noqa: SLF001 - unit test injection
    return FirestoreRepository(manager), manager, fake_client


def test_repository_crud_query_and_batch_operations() -> None:
    repo, manager, _ = _make_repo()
    ctx = AccessContext(actor_role="editor")

    created = repo.create("domains", "education", {"slug": "education", "order": 4}, ctx)
    assert created == {"id": "education", "slug": "education", "order": 4}

    with pytest.raises(DocumentAlreadyExistsError):
        repo.create("domains", "education", {"slug": "education"}, ctx)

    fetched = repo.get("domains", "education", ctx)
    assert fetched is not None
    assert fetched["slug"] == "education"

    updated = repo.update("domains", "education", {"order": 1}, ctx)
    assert updated["order"] == 1

    with pytest.raises(DocumentNotFoundError):
        repo.update("domains", "missing", {"order": 2}, ctx)

    count = repo.batch_write(
        [
            BatchOperation(
                op="create",
                collection="domains",
                doc_id="welfare",
                data={"slug": "welfare", "order": 2},
            ),
            BatchOperation(
                op="set",
                collection="domains",
                doc_id="energy",
                data={"slug": "energy", "order": 3},
            ),
        ],
        ctx,
    )
    assert count == 2

    results = repo.query(
        "domains",
        ctx,
        QueryOptions(
            filters=[QueryFilter(field="order", op=">=", value=2)],
            order_by="order",
            limit=5,
        ),
    )
    assert [item["id"] for item in results] == ["welfare", "energy"]

    assert repo.delete("domains", "education", ctx) is True
    assert repo.delete("domains", "education", ctx) is False
    assert repo.get("domains", "education", ctx) is None
    assert manager.get_status().state == "connected"


def test_repository_authorization_boundary_enforced() -> None:
    repo, _, _ = _make_repo()
    citizen_a = AccessContext(actor_role="citizen", session_id="sess-a")
    citizen_b = AccessContext(actor_role="citizen", session_id="sess-b")

    # Citizens cannot write catalogue collections
    with pytest.raises(RepositoryAccessError):
        repo.create("schemes", "scheme-1", {"name": "Blocked"}, citizen_a)

    # Citizens cannot access unallowlisted collections or invalid identifiers
    with pytest.raises(RepositoryAccessError):
        repo.get("private_raw", "doc-1", citizen_a)
    with pytest.raises(RepositoryValidationError):
        repo.get("schemes/../evil", "doc-1", citizen_a)

    # Citizen session scoping prevents cross-session reads/updates/deletes
    repo.create("plans", "plan-1", {"session_id": "sess-a", "stage": "intake"}, citizen_a)
    assert repo.get("plans", "plan-1", citizen_a) is not None

    with pytest.raises(RepositoryAccessError):
        repo.get("plans", "plan-1", citizen_b)
    with pytest.raises(RepositoryAccessError):
        repo.update("plans", "plan-1", {"stage": "tampered"}, citizen_b)
    with pytest.raises(RepositoryAccessError):
        repo.delete("plans", "plan-1", citizen_b)
    with pytest.raises(RepositoryAccessError):
        repo.batch_write(
            [
                BatchOperation(
                    op="delete",
                    collection="plans",
                    doc_id="plan-1",
                )
            ],
            citizen_b,
        )

    # Citizen query automatically restricts to caller's session
    assert repo.query("plans", citizen_b) == []
    assert len(repo.query("plans", citizen_a)) == 1


def test_repository_wraps_firestore_connection_failure() -> None:
    settings = Settings(_env_file=None, firestore_emulator_host="127.0.0.1:8080")
    manager = FirestoreClientManager(settings)
    failing_client = MagicMock()
    failing_client.collection.return_value.document.return_value.get.side_effect = (
        ServiceUnavailable("emulator down")
    )
    manager._client = failing_client  # noqa: SLF001 - unit test injection

    repo = FirestoreRepository(manager)
    with pytest.raises(FirestoreUnavailableError):
        repo.get("domains", "education", AccessContext(actor_role="system"))
    assert manager.get_status().state == "unavailable"
