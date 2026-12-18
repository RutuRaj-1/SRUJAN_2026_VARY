"""Schema-validated, integrity-checked persistence wrapper over DocumentRepository."""

from typing import Any, TypeVar
from pydantic import BaseModel

from app.repositories.base import BatchOperation, DocumentRepository
from app.repositories.errors import (
    DocumentAlreadyExistsError,
    DocumentNotFoundError,
    RepositoryAccessError,
    RepositoryValidationError,
)
from app.repositories.firestore import MAX_FIRESTORE_BATCH_SIZE
from app.schemas.catalogue import SchemeVersionDoc
from app.schemas.integrity import CatalogueBundle, CatalogueIntegrityError
from app.schemas.session import PlanDoc
from app.security.boundary import CITIZEN_SCOPED_COLLECTIONS, AccessContext

ModelT = TypeVar("ModelT", bound=BaseModel)


class ValidatedFirestoreStore:
    """Enforces Pydantic validation, integrity checks, version immutability, and scoping."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository

    def save_catalogue_bundle(
        self,
        bundle: CatalogueBundle,
        context: AccessContext,
    ) -> int:
        """Validate integrity, block synthetic data, enforce immutability, and persist."""
        bundle.validate_integrity(allow_synthetic=False)

        for sv in bundle.scheme_versions:
            existing = self._repo.get("scheme_versions", sv.id, context)
            if existing is not None:
                existing_model = SchemeVersionDoc.model_validate(existing)
                if existing_model.is_immutable:
                    raise CatalogueIntegrityError(
                        f"Published SchemeVersion '{sv.id}' is immutable and cannot be overwritten."
                    )
                raise DocumentAlreadyExistsError(
                    f"SchemeVersion '{sv.id}' already exists; increment revision instead."
                )

        operations: list[BatchOperation] = []
        collection_pairs: tuple[tuple[str, list[Any]], ...] = (
            ("domains", bundle.domains),
            ("source_versions", bundle.source_versions),
            ("schemes", bundle.schemes),
            ("scheme_versions", bundle.scheme_versions),
            ("scheme_localizations", bundle.scheme_localizations),
            ("fields", bundle.fields),
            ("eligibility_rules", bundle.eligibility_rules),
            ("document_types", bundle.document_types),
            ("document_groups", bundle.document_groups),
            ("document_group_members", bundle.document_group_members),
            ("prerequisite_services", bundle.prerequisite_services),
            ("dependency_edges", bundle.dependency_edges),
            ("application_steps", bundle.application_steps),
        )
        for collection, records in collection_pairs:
            for record in records:
                payload = record.model_dump(mode="json")
                doc_id = payload["id"]
                operations.append(
                    BatchOperation(
                        op="create",
                        collection=collection,
                        doc_id=doc_id,
                        data=payload,
                    )
                )

        written = 0
        for idx in range(0, len(operations), MAX_FIRESTORE_BATCH_SIZE):
            chunk = operations[idx : idx + MAX_FIRESTORE_BATCH_SIZE]
            written += self._repo.batch_write(chunk, context)
        return written

    def create_scoped_record(
        self,
        collection: str,
        model: ModelT,
        context: AccessContext,
    ) -> ModelT:
        """Validate a citizen-scoped Pydantic record and create it via repository boundary."""
        if collection not in CITIZEN_SCOPED_COLLECTIONS:
            raise RepositoryValidationError(
                f"Collection '{collection}' is not a citizen-scoped collection."
            )

        payload = model.model_dump(mode="json")
        doc_id = payload["id"]

        if context.actor_role == "citizen":
            session_id = doc_id if collection == "sessions" else payload.get("session_id")
            if session_id != context.session_id:
                raise RepositoryAccessError("Record session_id does not match caller session.")
            owner_id = payload.get("owner_id")
            if owner_id is not None and owner_id != context.owner_id:
                raise RepositoryAccessError("Record owner_id does not match caller owner.")

        created = self._repo.create(collection, doc_id, payload, context)
        return type(model).model_validate(created)

    def get_scoped_record(
        self,
        collection: str,
        doc_id: str,
        model_cls: type[ModelT],
        context: AccessContext,
    ) -> ModelT | None:
        """Fetch and schema-validate a scoped record."""
        raw = self._repo.get(collection, doc_id, context)
        if raw is None:
            return None
        return model_cls.model_validate(raw)

    def update_plan_with_revision(
        self,
        plan_id: str,
        expected_revision: int,
        updates: dict[str, Any],
        context: AccessContext,
    ) -> PlanDoc:
        """Update a PlanDoc only when expected_revision matches, incrementing revision."""
        if expected_revision < 1:
            raise RepositoryValidationError("expected_revision must be >= 1.")

        current_raw = self._repo.get("plans", plan_id, context)
        if current_raw is None:
            raise DocumentNotFoundError(f"Plan '{plan_id}' was not found.")

        current = PlanDoc.model_validate(current_raw)
        if current.revision != expected_revision:
            raise CatalogueIntegrityError(
                f"Plan revision conflict: expected {expected_revision}, found {current.revision}."
            )

        candidate_payload = {
            **current.model_dump(mode="json"),
            **updates,
            "revision": current.revision + 1,
        }
        validated = PlanDoc.model_validate(candidate_payload)
        diff = {
            k: v
            for k, v in validated.model_dump(mode="json").items()
            if k in updates or k == "revision"
        }
        updated_raw = self._repo.update("plans", plan_id, diff, context)
        return PlanDoc.model_validate(updated_raw)
