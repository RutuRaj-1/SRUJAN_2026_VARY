"""Source manifest schema, allowlist verification, and manifest persistence."""

from datetime import datetime
import json
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.ingestion.errors import SourcePolicyError
from app.schemas.catalogue import JurisdictionSpec
from app.schemas.enums import (
    ApplicationChannel,
    BeneficiaryType,
    DomainSlug,
    SupportedLocale,
)
from app.security.boundary import validate_identifier

SourceType = Literal["html", "pdf", "json"]
AcquisitionMethod = Literal["public_http", "open_api", "manual_capture"]


class SourceManifestEntry(BaseModel):
    """Single verified public source entry in `data/sources/manifest.json`."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1, max_length=128)
    canonical_url: str = Field(min_length=8, max_length=2048)
    issuing_authority: str = Field(min_length=1, max_length=256)
    document_title: str = Field(min_length=1, max_length=512)
    domain: DomainSlug
    jurisdiction: JurisdictionSpec
    beneficiary_type: BeneficiaryType = "individual"
    application_channel: ApplicationChannel = "official_portal"
    source_type: SourceType = "html"
    acquisition_method: AcquisitionMethod = "public_http"
    source_version: int = Field(default=1, ge=1)
    last_retrieved_at: datetime | None = None
    content_checksum: str | None = Field(default=None, max_length=128)
    reviewer_id: str | None = Field(default=None, max_length=128)
    language: SupportedLocale = "en-IN"
    license_terms: str = Field(default="Public government portal", max_length=256)
    expected_sections: list[str] = Field(
        default_factory=lambda: [
            "description",
            "benefits",
            "eligibility",
            "documents",
            "application_procedure",
        ]
    )
    robots_checked: bool = False
    rate_limit_seconds: float = Field(default=1.0, ge=0.0, le=60.0)
    is_active: bool = True

    @field_validator("canonical_url")
    @classmethod
    def _validate_url(cls, value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("canonical_url must be a valid http(s) URL.")
        return value.strip()

    @model_validator(mode="after")
    def _validate_ids(self) -> "SourceManifestEntry":
        validate_identifier(self.source_id, "source_id")
        if self.reviewer_id is not None:
            validate_identifier(self.reviewer_id, "reviewer_id")
        return self


class SourceManifest(BaseModel):
    """Canonical manifest listing permitted public government sources."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.1"
    project: str = "jansetu-ai"
    description: str = ""
    allowed_host_suffixes: list[str] = Field(default_factory=lambda: [".gov.in", ".nic.in"])
    allowed_hosts: list[str] = Field(default_factory=list)
    sources: list[SourceManifestEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_unique_sources(self) -> "SourceManifest":
        seen_ids: set[str] = set()
        seen_urls: set[str] = set()
        for entry in self.sources:
            if entry.source_id in seen_ids:
                raise ValueError(f"Duplicate source_id '{entry.source_id}' in manifest.")
            seen_ids.add(entry.source_id)
            normalized_url = entry.canonical_url.rstrip("/").lower()
            if normalized_url in seen_urls:
                raise ValueError(f"Duplicate canonical_url '{entry.canonical_url}' in manifest.")
            seen_urls.add(normalized_url)
        return self

    def assert_url_allowed(self, url: str) -> None:
        """Reject URLs whose scheme or host is not explicitly permitted."""
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise SourcePolicyError(f"Invalid or unsupported URL scheme: {url}")

        host = parsed.hostname.lower()
        if "example.invalid" in host or host in ("localhost", "127.0.0.1"):
            raise SourcePolicyError(f"Synthetic or local host '{host}' is forbidden in manifest.")

        allowed_exact = {h.lower() for h in self.allowed_hosts}
        if host in allowed_exact:
            return
        for suffix in self.allowed_host_suffixes:
            normalized_suffix = suffix.lower()
            if not normalized_suffix.startswith("."):
                normalized_suffix = f".{normalized_suffix}"
            bare = normalized_suffix.lstrip(".")
            if host == bare or host.endswith(normalized_suffix):
                return

        raise SourcePolicyError(f"Host '{host}' is not on the official government allowlist.")


def load_manifest(path: Path) -> SourceManifest:
    """Load and schema-validate `data/sources/manifest.json`."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return SourceManifest.model_validate(raw)


def save_manifest(manifest: SourceManifest, path: Path) -> None:
    """Persist validated manifest JSON deterministically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
