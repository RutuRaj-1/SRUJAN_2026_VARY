"""Orchestration for controlled public source ingestion into DRAFT domain JSON files."""

from dataclasses import dataclass
from pathlib import Path

from app.ingestion.errors import DuplicateSchemeError, ExtractionError
from app.ingestion.extractor import extract_html_scheme, extract_pdf_scheme
from app.ingestion.fetcher import SafeHttpFetcher
from app.ingestion.manifest import SourceManifest, SourceManifestEntry, load_manifest, save_manifest
from app.ingestion.normalizer import (
    DraftCatalogueRecord,
    normalize_to_draft_record,
    write_draft_record,
)
from app.schemas.integrity import build_source_version_id


@dataclass(frozen=True)
class IngestionOutcome:
    """Summary of ingesting a single manifest entry."""

    source_id: str
    scheme_id: str
    output_path: Path
    content_hash: str
    source_checksum: str


class IngestionPipeline:
    """End-to-end controlled ingestion: manifest -> fetch -> extract -> normalize -> draft JSON."""

    def __init__(
        self,
        manifest: SourceManifest,
        fetcher: SafeHttpFetcher,
        data_root: Path,
    ) -> None:
        self._manifest = manifest
        self._fetcher = fetcher
        self._data_root = data_root

    def _existing_draft_identifiers(self) -> tuple[set[str], set[str], set[str]]:
        ids: set[str] = set()
        slugs: set[str] = set()
        hashes: set[str] = set()
        drafts_root = self._data_root / "drafts"
        if not drafts_root.exists():
            return ids, slugs, hashes

        for json_file in drafts_root.rglob("*.json"):
            try:
                record = DraftCatalogueRecord.model_validate_json(
                    json_file.read_text(encoding="utf-8")
                )
            except Exception:
                continue
            ids.add(record.scheme.id)
            slugs.add(record.scheme.canonical_slug)
            hashes.add(record.content_hash)
        return ids, slugs, hashes

    def ingest_entry(self, entry: SourceManifestEntry) -> IngestionOutcome:
        """Fetch, extract, normalize, deduplicate, and write a single DRAFT scheme file."""
        fetched = self._fetcher.fetch(
            entry.canonical_url,
            rate_limit_seconds=entry.rate_limit_seconds,
        )
        source_version_id = build_source_version_id(entry.source_id, entry.source_version)

        is_pdf = entry.source_type == "pdf" or "pdf" in fetched.content_type
        if is_pdf:
            extracted = extract_pdf_scheme(
                fetched.content,
                source_id=entry.source_id,
                source_version_id=source_version_id,
                source_url=fetched.final_url,
                checksum=fetched.checksum,
                extracted_at=fetched.retrieved_at,
            )
        elif entry.source_type == "html" or "html" in fetched.content_type:
            extracted = extract_html_scheme(
                fetched.content,
                source_id=entry.source_id,
                source_version_id=source_version_id,
                source_url=fetched.final_url,
                checksum=fetched.checksum,
                extracted_at=fetched.retrieved_at,
            )
        else:
            raise ExtractionError(f"Unsupported source_type '{entry.source_type}'.")

        draft = normalize_to_draft_record(
            extracted,
            entry,
            content_checksum=fetched.checksum,
            retrieved_at=fetched.retrieved_at,
            official_url_validator=self._manifest.assert_url_allowed,
        )

        existing_ids, existing_slugs, existing_hashes = self._existing_draft_identifiers()
        if (
            draft.scheme.id in existing_ids
            or draft.scheme.canonical_slug in existing_slugs
            or draft.content_hash in existing_hashes
        ):
            raise DuplicateSchemeError(
                f"Duplicate scheme detected for '{draft.scheme.id}' (slug={draft.scheme.canonical_slug})."
            )

        out_path = write_draft_record(draft, self._data_root)
        entry.last_retrieved_at = fetched.retrieved_at
        entry.content_checksum = fetched.checksum
        return IngestionOutcome(
            source_id=entry.source_id,
            scheme_id=draft.scheme.id,
            output_path=out_path,
            content_hash=draft.content_hash,
            source_checksum=fetched.checksum,
        )


def run_manifest_ingestion(
    *,
    manifest_path: Path,
    data_root: Path,
    fetcher: SafeHttpFetcher | None = None,
) -> list[IngestionOutcome]:
    """Load manifest and ingest all active public_http entries into DRAFT files."""
    manifest = load_manifest(manifest_path)
    active_fetcher = fetcher or SafeHttpFetcher(manifest)
    owns_fetcher = fetcher is None
    outcomes: list[IngestionOutcome] = []
    try:
        pipeline = IngestionPipeline(manifest, active_fetcher, data_root)
        for entry in manifest.sources:
            if not entry.is_active or entry.acquisition_method != "public_http":
                continue
            outcomes.append(pipeline.ingest_entry(entry))
        if outcomes:
            save_manifest(manifest, manifest_path)
        return outcomes
    finally:
        if owns_fetcher:
            active_fetcher.close()
