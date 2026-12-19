"""Reusable Cloud Firestore repository implementation with authorization checks."""

from collections import OrderedDict
import copy
import threading
import time
from typing import Any, Callable, TypeVar

from google.api_core.exceptions import AlreadyExists, GoogleAPICallError, NotFound
from google.cloud.firestore_v1 import Query, transaction as fs_transaction
from google.cloud.firestore_v1.base_query import FieldFilter

from app.repositories.base import (
    BatchOperation,
    DocumentRepository,
    QueryFilter,
    QueryOptions,
    TransactionSession,
)
from app.repositories.errors import (
    DocumentAlreadyExistsError,
    DocumentNotFoundError,
    FirestoreError,
    FirestoreUnavailableError,
    RepositoryValidationError,
)
from app.repositories.firebase_client import FirestoreClientManager
from app.security.boundary import (
    CATALOGUE_COLLECTIONS,
    CITIZEN_SCOPED_COLLECTIONS,
    AccessContext,
    authorize_collection_access,
    validate_identifier,
)

MAX_FIRESTORE_BATCH_SIZE = 500
CATALOGUE_CACHE_TTL_SECONDS = 300.0
CATALOGUE_CACHE_MAX_ENTRIES = 128
ResultT = TypeVar("ResultT")


class FirestoreUsageMetrics:
    """Thread-safe counters for Firestore document reads, queries, writes, and cache activity."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.doc_reads = 0
            self.query_calls = 0
            self.query_docs_returned = 0
            self.writes = 0
            self.cache_hits = 0
            self.cache_misses = 0
            self.cache_invalidations = 0
            self.reads_by_collection: dict[str, int] = {}
            self.queries_by_collection: dict[str, int] = {}
            self.writes_by_collection: dict[str, int] = {}

    def record_read(self, collection: str, count: int = 1) -> None:
        with self._lock:
            self.doc_reads += count
            self.reads_by_collection[collection] = self.reads_by_collection.get(collection, 0) + count

    def record_query(self, collection: str, docs_returned: int) -> None:
        with self._lock:
            self.query_calls += 1
            self.query_docs_returned += docs_returned
            self.queries_by_collection[collection] = self.queries_by_collection.get(collection, 0) + 1
            self.reads_by_collection[collection] = self.reads_by_collection.get(collection, 0) + docs_returned

    def record_write(self, collection: str, count: int = 1) -> None:
        with self._lock:
            self.writes += count
            self.writes_by_collection[collection] = self.writes_by_collection.get(collection, 0) + count

    def record_cache_hit(self) -> None:
        with self._lock:
            self.cache_hits += 1

    def record_cache_miss(self) -> None:
        with self._lock:
            self.cache_misses += 1

    def record_cache_invalidation(self) -> None:
        with self._lock:
            self.cache_invalidations += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "doc_reads": self.doc_reads,
                "query_calls": self.query_calls,
                "query_docs_returned": self.query_docs_returned,
                "writes": self.writes,
                "cache_hits": self.cache_hits,
                "cache_misses": self.cache_misses,
                "cache_invalidations": self.cache_invalidations,
                "reads_by_collection": dict(self.reads_by_collection),
                "queries_by_collection": dict(self.queries_by_collection),
                "writes_by_collection": dict(self.writes_by_collection),
            }


class _PublicCatalogueCache:
    """Bounded LRU+TTL cache strictly for immutable public catalogue collections."""

    def __init__(
        self,
        *,
        ttl_seconds: float = CATALOGUE_CACHE_TTL_SECONDS,
        max_entries: int = CATALOGUE_CACHE_MAX_ENTRIES,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple[Any, ...], tuple[str, float, Any]] = OrderedDict()

    def get(self, key: tuple[Any, ...]) -> tuple[bool, Any]:
        if self._ttl_seconds <= 0:
            return False, None
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            _col, expires_at, payload = entry
            if now >= expires_at:
                del self._entries[key]
                return False, None
            self._entries.move_to_end(key)
            return True, copy.deepcopy(payload)

    def set(self, collection: str, key: tuple[Any, ...], payload: Any) -> None:
        if self._ttl_seconds <= 0 or collection not in CATALOGUE_COLLECTIONS:
            return
        expires_at = time.monotonic() + self._ttl_seconds
        with self._lock:
            self._entries[key] = (collection, expires_at, copy.deepcopy(payload))
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def invalidate(self, collection: str | None = None) -> int:
        with self._lock:
            if collection is None:
                count = len(self._entries)
                self._entries.clear()
                return count
            keys_to_drop = [k for k, (col, _, _) in self._entries.items() if col == collection]
            for k in keys_to_drop:
                del self._entries[k]
            return len(keys_to_drop)


class FirestoreRepository(DocumentRepository):
    """Server-side Firestore repository routing all DB access through Admin SDK."""

    def __init__(
        self,
        client_manager: FirestoreClientManager,
        *,
        catalogue_cache_ttl_seconds: float | None = None,
        catalogue_cache_max_entries: int = CATALOGUE_CACHE_MAX_ENTRIES,
    ) -> None:
        self._client_manager = client_manager
        if not hasattr(client_manager, "_shared_metrics"):
            client_manager._shared_metrics = FirestoreUsageMetrics()  # type: ignore[attr-defined]
        if not hasattr(client_manager, "_shared_catalogue_cache"):
            client_manager._shared_catalogue_cache = _PublicCatalogueCache(  # type: ignore[attr-defined]
                ttl_seconds=(
                    CATALOGUE_CACHE_TTL_SECONDS
                    if catalogue_cache_ttl_seconds is None
                    else catalogue_cache_ttl_seconds
                ),
                max_entries=catalogue_cache_max_entries,
            )
        elif catalogue_cache_ttl_seconds is not None:
            client_manager._shared_catalogue_cache._ttl_seconds = catalogue_cache_ttl_seconds  # type: ignore[attr-defined]
        self.metrics: FirestoreUsageMetrics = client_manager._shared_metrics  # type: ignore[attr-defined]
        self._catalogue_cache: _PublicCatalogueCache = client_manager._shared_catalogue_cache  # type: ignore[attr-defined]

    def invalidate_catalogue_cache(self, collection: str | None = None) -> int:
        """Invalidate cached public catalogue entries (never affects citizen-scoped records)."""
        dropped = self._catalogue_cache.invalidate(collection)
        if dropped > 0:
            self.metrics.record_cache_invalidation()
        return dropped

    @staticmethod
    def _query_cache_key(collection: str, options: QueryOptions) -> tuple[Any, ...]:
        filters_key = tuple((f.field, f.op, repr(f.value)) for f in options.filters)
        return ("query", collection, filters_key, options.order_by, options.descending, options.limit)

    def _get_client(self) -> Any:
        return self._client_manager.get_client()

    @staticmethod
    def _extract_record_session_id(
        collection: str,
        doc_id: str,
        data: dict[str, Any] | None,
    ) -> str | None:
        if collection == "sessions":
            return doc_id
        if data and isinstance(data.get("session_id"), str):
            return data["session_id"]
        return None

    @staticmethod
    def _extract_record_owner_id(data: dict[str, Any] | None) -> str | None:
        if data and isinstance(data.get("owner_id"), str):
            return data["owner_id"]
        return None

    def _enforce_citizen_record_scope(
        self,
        collection: str,
        doc_id: str,
        data: dict[str, Any] | None,
        context: AccessContext,
        operation: str,
    ) -> None:
        if collection not in CITIZEN_SCOPED_COLLECTIONS or context.actor_role != "citizen":
            return
        record_session_id = self._extract_record_session_id(collection, doc_id, data)
        if record_session_id is None and collection != "sessions":
            # Citizen writes must carry matching session_id; reads on records missing session_id are denied.
            record_session_id = "__missing_session_scope__"
        record_owner_id = self._extract_record_owner_id(data)
        authorize_collection_access(
            context=context,
            collection=collection,
            operation="read" if operation == "read" else "write",
            record_session_id=record_session_id,
            record_owner_id=record_owner_id,
        )

    def create(
        self,
        collection: str,
        doc_id: str,
        data: dict[str, Any],
        context: AccessContext,
    ) -> dict[str, Any]:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        if not isinstance(data, dict):
            raise RepositoryValidationError("Document payload must be a dictionary.")

        record_session_id = self._extract_record_session_id(collection, doc_id, data)
        authorize_collection_access(
            context=context,
            collection=collection,
            operation="write",
            record_session_id=record_session_id,
        )
        self._enforce_citizen_record_scope(collection, doc_id, data, context, "write")

        client = self._get_client()
        payload = dict(data)
        doc_ref = client.collection(collection).document(doc_id)
        try:
            doc_ref.create(payload)
        except AlreadyExists as exc:
            raise DocumentAlreadyExistsError(
                f"Document '{doc_id}' already exists in '{collection}'."
            ) from exc
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore create operation failed.") from exc

        self._client_manager.mark_connected()
        self.metrics.record_write(collection)
        if collection in CATALOGUE_COLLECTIONS:
            self.invalidate_catalogue_cache(collection)
        return {"id": doc_id, **payload}

    def get(
        self,
        collection: str,
        doc_id: str,
        context: AccessContext,
    ) -> dict[str, Any] | None:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        authorize_collection_access(context=context, collection=collection, operation="read")

        cache_key = ("doc", collection, doc_id)
        if collection in CATALOGUE_COLLECTIONS:
            hit, cached_val = self._catalogue_cache.get(cache_key)
            if hit:
                self.metrics.record_cache_hit()
                return cached_val
            self.metrics.record_cache_miss()

        client = self._get_client()
        try:
            snapshot = client.collection(collection).document(doc_id).get()
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore read operation failed.") from exc

        self._client_manager.mark_connected()
        self.metrics.record_read(collection)
        if not snapshot.exists:
            if collection in CATALOGUE_COLLECTIONS:
                self._catalogue_cache.set(collection, cache_key, None)
            return None

        data = snapshot.to_dict() or {}
        self._enforce_citizen_record_scope(collection, doc_id, data, context, "read")
        record = {"id": snapshot.id, **data}
        if collection in CATALOGUE_COLLECTIONS:
            self._catalogue_cache.set(collection, cache_key, record)
        return record

    def update(
        self,
        collection: str,
        doc_id: str,
        updates: dict[str, Any],
        context: AccessContext,
    ) -> dict[str, Any]:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        if not isinstance(updates, dict) or not updates:
            raise RepositoryValidationError("Updates payload must be a non-empty dictionary.")

        authorize_collection_access(context=context, collection=collection, operation="write")

        client = self._get_client()
        doc_ref = client.collection(collection).document(doc_id)

        if collection in CITIZEN_SCOPED_COLLECTIONS and context.actor_role == "citizen":
            try:
                existing = doc_ref.get()
            except GoogleAPICallError as exc:
                self._client_manager.mark_unavailable()
                raise FirestoreUnavailableError("Firestore read-before-update failed.") from exc
            if not existing.exists:
                raise DocumentNotFoundError(
                    f"Document '{doc_id}' was not found in '{collection}'."
                )
            self._enforce_citizen_record_scope(
                collection, doc_id, existing.to_dict() or {}, context, "write"
            )

        try:
            doc_ref.update(dict(updates))
            updated_snapshot = doc_ref.get()
        except NotFound as exc:
            raise DocumentNotFoundError(
                f"Document '{doc_id}' was not found in '{collection}'."
            ) from exc
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore update operation failed.") from exc

        self._client_manager.mark_connected()
        self.metrics.record_write(collection)
        self.metrics.record_read(collection)
        if collection in CATALOGUE_COLLECTIONS:
            self.invalidate_catalogue_cache(collection)
        updated_data = updated_snapshot.to_dict() or {}
        return {"id": updated_snapshot.id, **updated_data}

    def delete(
        self,
        collection: str,
        doc_id: str,
        context: AccessContext,
    ) -> bool:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        authorize_collection_access(context=context, collection=collection, operation="write")

        client = self._get_client()
        doc_ref = client.collection(collection).document(doc_id)
        try:
            existing = doc_ref.get()
            self.metrics.record_read(collection)
            if not existing.exists:
                self._client_manager.mark_connected()
                return False
            self._enforce_citizen_record_scope(
                collection, doc_id, existing.to_dict() or {}, context, "write"
            )
            doc_ref.delete()
            self.metrics.record_write(collection)
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore delete operation failed.") from exc

        self._client_manager.mark_connected()
        if collection in CATALOGUE_COLLECTIONS:
            self.invalidate_catalogue_cache(collection)
        return True

    def query(
        self,
        collection: str,
        context: AccessContext,
        options: QueryOptions | None = None,
    ) -> list[dict[str, Any]]:
        validate_identifier(collection, "collection")
        authorize_collection_access(context=context, collection=collection, operation="read")

        resolved = options or QueryOptions()
        filters = list(resolved.filters)

        is_cacheable_catalogue_query = collection in CATALOGUE_COLLECTIONS
        cache_key = self._query_cache_key(collection, resolved)
        if is_cacheable_catalogue_query:
            hit, cached_rows = self._catalogue_cache.get(cache_key)
            if hit:
                self.metrics.record_cache_hit()
                return cached_rows
            self.metrics.record_cache_miss()

        if collection in CITIZEN_SCOPED_COLLECTIONS and context.actor_role == "citizen":
            # Enforce session scoping in citizen queries so cross-session documents are never returned.
            has_session_filter = any(
                f.field == "session_id" and f.op == "==" and f.value == context.session_id
                for f in filters
            )
            if not has_session_filter and collection != "sessions":
                filters.append(QueryFilter(field="session_id", op="==", value=context.session_id))

        client = self._get_client()
        ref: Any = client.collection(collection)
        for item in filters:
            ref = ref.where(filter=FieldFilter(item.field, item.op, item.value))

        if resolved.order_by:
            direction = Query.DESCENDING if resolved.descending else Query.ASCENDING
            ref = ref.order_by(resolved.order_by, direction=direction)

        if resolved.limit is not None:
            ref = ref.limit(resolved.limit)

        try:
            snapshots = ref.get()
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore query operation failed.") from exc

        self._client_manager.mark_connected()
        self.metrics.record_query(collection, len(snapshots))
        results: list[dict[str, Any]] = []
        for snap in snapshots:
            data = snap.to_dict() or {}
            if collection == "sessions" and context.actor_role == "citizen":
                if snap.id != context.session_id:
                    continue
            if (
                collection in CITIZEN_SCOPED_COLLECTIONS
                and context.actor_role == "citizen"
                and isinstance(data.get("owner_id"), str)
                and data["owner_id"] != context.owner_id
            ):
                continue
            results.append({"id": snap.id, **data})
        if is_cacheable_catalogue_query:
            self._catalogue_cache.set(collection, cache_key, results)
        return results

    def batch_write(
        self,
        operations: list[BatchOperation],
        context: AccessContext,
    ) -> int:
        if not operations:
            return 0
        if len(operations) > MAX_FIRESTORE_BATCH_SIZE:
            raise RepositoryValidationError(
                f"Batch write exceeds Firestore limit of {MAX_FIRESTORE_BATCH_SIZE} operations."
            )

        for op in operations:
            validate_identifier(op.collection, "collection")
            validate_identifier(op.doc_id, "document")
            authorize_collection_access(
                context=context,
                collection=op.collection,
                operation="write",
                record_session_id=self._extract_record_session_id(
                    op.collection, op.doc_id, op.data
                ),
            )
            if op.op in ("create", "set", "update") and not isinstance(op.data, dict):
                raise RepositoryValidationError(
                    f"Batch operation '{op.op}' requires a dictionary payload."
                )
            if op.op in ("create", "set") and op.collection in CITIZEN_SCOPED_COLLECTIONS:
                self._enforce_citizen_record_scope(
                    op.collection, op.doc_id, op.data, context, "write"
                )

        client = self._get_client()
        for op in operations:
            if (
                op.op in ("update", "delete")
                and op.collection in CITIZEN_SCOPED_COLLECTIONS
                and context.actor_role == "citizen"
            ):
                existing = client.collection(op.collection).document(op.doc_id).get()
                if not existing.exists:
                    if op.op == "update":
                        raise DocumentNotFoundError(
                            f"Document '{op.doc_id}' was not found in '{op.collection}'."
                        )
                    continue
                self._enforce_citizen_record_scope(
                    op.collection, op.doc_id, existing.to_dict() or {}, context, "write"
                )

        batch = client.batch()
        for op in operations:
            doc_ref = client.collection(op.collection).document(op.doc_id)
            if op.op == "create":
                batch.create(doc_ref, dict(op.data or {}))
            elif op.op == "set":
                batch.set(doc_ref, dict(op.data or {}), merge=op.merge)
            elif op.op == "update":
                batch.update(doc_ref, dict(op.data or {}))
            elif op.op == "delete":
                batch.delete(doc_ref)

        try:
            batch.commit()
        except AlreadyExists as exc:
            raise DocumentAlreadyExistsError("Batch create conflicted with existing document.") from exc
        except NotFound as exc:
            raise DocumentNotFoundError("Batch update targeted a missing document.") from exc
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore batch write failed.") from exc

        self._client_manager.mark_connected()
        for op in operations:
            self.metrics.record_write(op.collection)
            if op.collection in CATALOGUE_COLLECTIONS:
                self.invalidate_catalogue_cache(op.collection)
        return len(operations)

    def run_transaction(
        self,
        fn: Callable[[TransactionSession], ResultT],
        context: AccessContext,
    ) -> ResultT:
        client = self._get_client()
        txn = client.transaction()

        @fs_transaction.transactional
        def _execute(active_txn: Any) -> ResultT:
            session = _FirestoreTransactionSession(
                repo=self,
                client=client,
                txn=active_txn,
                context=context,
            )
            return fn(session)

        try:
            result = _execute(txn)
        except (
            FirestoreError,
            DocumentAlreadyExistsError,
            DocumentNotFoundError,
            RepositoryValidationError,
        ):
            raise
        except AlreadyExists as exc:
            raise DocumentAlreadyExistsError("Transaction create conflicted with existing document.") from exc
        except NotFound as exc:
            raise DocumentNotFoundError("Transaction update targeted a missing document.") from exc
        except GoogleAPICallError as exc:
            self._client_manager.mark_unavailable()
            raise FirestoreUnavailableError("Firestore transaction failed.") from exc

        self._client_manager.mark_connected()
        # Conservatively invalidate any catalogue cache entries after a transaction commits
        if context.actor_role in ("editor", "reviewer", "admin", "system"):
            self.invalidate_catalogue_cache()
        return result


class _FirestoreTransactionSession(TransactionSession):
    """Transaction-scoped document wrapper enforcing authorization and validation."""

    def __init__(
        self,
        *,
        repo: FirestoreRepository,
        client: Any,
        txn: Any,
        context: AccessContext,
    ) -> None:
        self._repo = repo
        self._client = client
        self._txn = txn
        self._context = context
        self._verified_reads: dict[tuple[str, str], dict[str, Any] | None] = {}

    def get(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        authorize_collection_access(
            context=self._context,
            collection=collection,
            operation="read",
        )
        doc_ref = self._client.collection(collection).document(doc_id)
        snapshot = doc_ref.get(transaction=self._txn)
        if not snapshot.exists:
            self._verified_reads[(collection, doc_id)] = None
            return None
        data = snapshot.to_dict() or {}
        self._repo._enforce_citizen_record_scope(
            collection, doc_id, data, self._context, "read"
        )
        record = {"id": snapshot.id, **data}
        self._verified_reads[(collection, doc_id)] = record
        return record

    def create(self, collection: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        if not isinstance(data, dict):
            raise RepositoryValidationError("Document payload must be a dictionary.")
        record_session_id = self._repo._extract_record_session_id(collection, doc_id, data)
        record_owner_id = self._repo._extract_record_owner_id(data)
        authorize_collection_access(
            context=self._context,
            collection=collection,
            operation="write",
            record_session_id=record_session_id,
            record_owner_id=record_owner_id,
        )
        self._repo._enforce_citizen_record_scope(
            collection, doc_id, data, self._context, "write"
        )
        payload = dict(data)
        doc_ref = self._client.collection(collection).document(doc_id)
        self._txn.create(doc_ref, payload)
        return {"id": doc_id, **payload}

    def set(
        self,
        collection: str,
        doc_id: str,
        data: dict[str, Any],
        *,
        merge: bool = False,
    ) -> dict[str, Any]:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        if not isinstance(data, dict):
            raise RepositoryValidationError("Document payload must be a dictionary.")
        record_session_id = self._repo._extract_record_session_id(collection, doc_id, data)
        record_owner_id = self._repo._extract_record_owner_id(data)
        authorize_collection_access(
            context=self._context,
            collection=collection,
            operation="write",
            record_session_id=record_session_id,
            record_owner_id=record_owner_id,
        )
        self._repo._enforce_citizen_record_scope(
            collection, doc_id, data, self._context, "write"
        )
        payload = dict(data)
        doc_ref = self._client.collection(collection).document(doc_id)
        self._txn.set(doc_ref, payload, merge=merge)
        return {"id": doc_id, **payload}

    def update(self, collection: str, doc_id: str, updates: dict[str, Any]) -> None:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        if not isinstance(updates, dict) or not updates:
            raise RepositoryValidationError("Updates payload must be a non-empty dictionary.")
        authorize_collection_access(
            context=self._context,
            collection=collection,
            operation="write",
        )
        doc_ref = self._client.collection(collection).document(doc_id)
        if collection in CITIZEN_SCOPED_COLLECTIONS and self._context.actor_role == "citizen":
            key = (collection, doc_id)
            if key in self._verified_reads:
                cached = self._verified_reads[key]
                if cached is None:
                    raise DocumentNotFoundError(
                        f"Document '{doc_id}' was not found in '{collection}'."
                    )
            else:
                existing = doc_ref.get(transaction=self._txn)
                if not existing.exists:
                    raise DocumentNotFoundError(
                        f"Document '{doc_id}' was not found in '{collection}'."
                    )
                data = existing.to_dict() or {}
                self._repo._enforce_citizen_record_scope(
                    collection, doc_id, data, self._context, "write"
                )
                self._verified_reads[key] = {"id": doc_id, **data}
        self._txn.update(doc_ref, dict(updates))

    def delete(self, collection: str, doc_id: str) -> None:
        validate_identifier(collection, "collection")
        validate_identifier(doc_id, "document")
        authorize_collection_access(
            context=self._context,
            collection=collection,
            operation="write",
        )
        doc_ref = self._client.collection(collection).document(doc_id)
        if collection in CITIZEN_SCOPED_COLLECTIONS and self._context.actor_role == "citizen":
            key = (collection, doc_id)
            if key not in self._verified_reads:
                existing = doc_ref.get(transaction=self._txn)
                if existing.exists:
                    self._repo._enforce_citizen_record_scope(
                        collection, doc_id, existing.to_dict() or {}, self._context, "write"
                    )
        self._txn.delete(doc_ref)
