"""Controlled scheme data ingestion, normalization, and validation package."""

from app.ingestion.errors import (
    DuplicateSchemeError,
    ExtractionError,
    IngestionError,
    SourceFetchError,
    SourcePolicyError,
)
from app.ingestion.extractor import (
    ExtractedSchemeRaw,
    FieldEvidence,
    extract_html_scheme,
    extract_pdf_scheme,
)
from app.ingestion.fetcher import FetchedSource, SafeHttpFetcher, compute_sha256_hex
from app.ingestion.manifest import (
    SourceManifest,
    SourceManifestEntry,
    load_manifest,
    save_manifest,
)
from app.ingestion.normalizer import (
    DraftCatalogueRecord,
    ExtractedSectionNotes,
    compute_record_hash,
    make_canonical_scheme_id,
    make_canonical_slug,
    normalize_to_draft_record,
    write_draft_record,
)
from app.ingestion.pipeline import IngestionOutcome, IngestionPipeline, run_manifest_ingestion
from app.ingestion.validator import (
    CatalogueValidationReport,
    DryRunImportSummary,
    ValidationIssue,
    validate_catalogue_directory,
)

__all__ = [
    "CatalogueValidationReport",
    "DraftCatalogueRecord",
    "DryRunImportSummary",
    "DuplicateSchemeError",
    "ExtractedSchemeRaw",
    "ExtractedSectionNotes",
    "ExtractionError",
    "FetchedSource",
    "FieldEvidence",
    "IngestionError",
    "IngestionOutcome",
    "IngestionPipeline",
    "SafeHttpFetcher",
    "SourceFetchError",
    "SourceManifest",
    "SourceManifestEntry",
    "SourcePolicyError",
    "ValidationIssue",
    "compute_record_hash",
    "compute_sha256_hex",
    "extract_html_scheme",
    "extract_pdf_scheme",
    "load_manifest",
    "make_canonical_scheme_id",
    "make_canonical_slug",
    "normalize_to_draft_record",
    "run_manifest_ingestion",
    "save_manifest",
    "validate_catalogue_directory",
    "write_draft_record",
]
