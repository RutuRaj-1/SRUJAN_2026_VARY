"""Typed exceptions for the controlled scheme ingestion pipeline."""


class IngestionError(Exception):
    """Base error for scheme data ingestion and normalization."""


class SourcePolicyError(IngestionError):
    """Raised when a URL violates host allowlist, robots.txt, or access controls."""


class SourceFetchError(IngestionError):
    """Raised when fetching a permitted public source fails."""


class ExtractionError(IngestionError):
    """Raised when HTML or PDF text extraction fails."""


class DuplicateSchemeError(IngestionError):
    """Raised when an ingested record conflicts with an existing canonical scheme."""
