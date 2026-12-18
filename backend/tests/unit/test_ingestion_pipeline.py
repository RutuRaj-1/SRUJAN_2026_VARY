"""Unit tests for HTTPX fetching, HTML/PDF extraction, normalization, and source policies."""

from datetime import datetime, timezone
import json
from pathlib import Path

import httpx
import pytest

from app.ingestion.errors import (
    DuplicateSchemeError,
    ExtractionError,
    SourceFetchError,
    SourcePolicyError,
)
from app.ingestion.extractor import extract_html_scheme, extract_pdf_scheme
from app.ingestion.fetcher import SafeHttpFetcher, compute_sha256_hex
from app.ingestion.manifest import SourceManifest, SourceManifestEntry
from app.ingestion.normalizer import DraftCatalogueRecord, normalize_to_draft_record
from app.ingestion.pipeline import IngestionPipeline
from app.schemas.catalogue import JurisdictionSpec


def _make_minimal_pdf(lines: list[str]) -> bytes:
    escaped = " ".join(f"({line}) Tj T*" for line in lines)
    stream = f"BT /F1 12 Tf 50 750 Td 14 TL {escaped} ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1")
            + stream
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)


def _sample_entry(
    *,
    source_id: str = "mh_edu_portal_01",
    url: str = "https://mahadbt.maharashtra.gov.in/scheme/test",
    source_type: str = "html",
) -> SourceManifestEntry:
    return SourceManifestEntry(
        source_id=source_id,
        canonical_url=url,
        issuing_authority="Department of Higher Education, Maharashtra",
        document_title="State Education Support Notice",
        domain="education",
        jurisdiction=JurisdictionSpec(level="state", state_codes=["MH"]),
        beneficiary_type="student",
        application_channel="official_portal",
        source_type=source_type,  # type: ignore[arg-type]
        rate_limit_seconds=0.0,
    )


def test_html_extraction_preserves_missing_fields_and_attaches_evidence() -> None:
    html = b"""
    <html>
      <head><title>Ignored Page Title</title></head>
      <body>
        <script>alert('ignore me')</script>
        <h1>Maharashtra Student Fee Reimbursement Notice</h1>
        <h2>Overview</h2>
        <p>Official fee support programme for eligible students in Maharashtra.</p>
        <h2>Benefits</h2>
        <p>Tuition fee assistance up to Rs. 25,000 per academic year.</p>
        <h2>Eligibility</h2>
        <ul>
          <li>Applicant must be domiciled in Maharashtra.</li>
          <li>Annual family income up to Rs. 8,00,000.</li>
        </ul>
        <h2>Required Documents</h2>
        <ul>
          <li>Income Certificate</li>
          <li>Domicile Certificate</li>
        </ul>
        <h2>How to Apply</h2>
        <ol>
          <li>Register on the official portal.</li>
          <li>Submit college verification details.</li>
        </ol>
        <a href="/apply/step1">Apply on Official Portal</a>
      </body>
    </html>
    """
    checksum = compute_sha256_hex(html)
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
    extracted = extract_html_scheme(
        html,
        source_id="mh_edu_portal_01",
        source_version_id="mh_edu_portal_01__v1",
        source_url="https://mahadbt.maharashtra.gov.in/scheme/test",
        checksum=checksum,
        extracted_at=ts,
    )

    assert extracted.official_name == "Maharashtra Student Fee Reimbursement Notice"
    assert extracted.benefit_amount_inr == 25000.0
    assert len(extracted.eligibility_conditions) == 2
    assert extracted.required_documents == ["Income Certificate", "Domicile Certificate"]
    assert len(extracted.application_steps_text) == 2
    assert extracted.official_application_links == [
        "https://mahadbt.maharashtra.gov.in/apply/step1"
    ]
    # Missing deadline must remain None rather than being fabricated
    assert extracted.deadline_text is None
    assert "official_name" in extracted.evidence
    assert "benefits_text" in extracted.evidence
    assert extracted.evidence["benefits_text"].checksum == checksum


def test_pdf_extraction_and_corrupt_pdf_handling() -> None:
    pdf_bytes = _make_minimal_pdf(
        [
            "National Solar Rooftop Circular",
            "Overview",
            "Residential rooftop solar assistance notice.",
            "Benefits",
            "Subsidy up to INR 30000 for eligible households.",
            "Eligibility",
            "Residential electricity connection holder",
            "Documents",
            "Electricity Bill",
            "Last Date: 2026-12-31",
        ]
    )
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
    extracted = extract_pdf_scheme(
        pdf_bytes,
        source_id="mnre_pdf_01",
        source_version_id="mnre_pdf_01__v1",
        source_url="https://pmsuryaghar.gov.in/circular.pdf",
        checksum=compute_sha256_hex(pdf_bytes),
        extracted_at=ts,
    )
    assert extracted.official_name == "National Solar Rooftop Circular"
    assert extracted.benefit_amount_inr == 30000.0
    assert extracted.deadline_text == "2026-12-31"
    assert "Electricity Bill" in extracted.required_documents
    assert extracted.evidence["official_name"].evidence_locator == "Page 1, Line 1"

    with pytest.raises(ExtractionError):
        extract_pdf_scheme(
            b"not-a-valid-pdf",
            source_id="mnre_pdf_01",
            source_version_id="mnre_pdf_01__v1",
            source_url="https://pmsuryaghar.gov.in/circular.pdf",
            checksum="bad",
            extracted_at=ts,
        )


def test_normalization_never_auto_publishes_and_tracks_hashes() -> None:
    html = b"<html><body><h1>Senior Citizen Assistance</h1><p>Overview text here for testing.</p></body></html>"
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
    checksum = compute_sha256_hex(html)
    entry = _sample_entry(
        source_id="social_01",
        url="https://socialjustice.maharashtra.gov.in/notice",
    )
    entry.domain = "social_welfare"
    extracted = extract_html_scheme(
        html,
        source_id=entry.source_id,
        source_version_id="social_01__v1",
        source_url=entry.canonical_url,
        checksum=checksum,
        extracted_at=ts,
    )

    draft = normalize_to_draft_record(
        extracted,
        entry,
        content_checksum=checksum,
        retrieved_at=ts,
    )
    assert draft.record_state == "DRAFT"
    assert draft.is_synthetic is False
    assert draft.source_version.approval_state == "DRAFT"
    assert draft.scheme_version.coverage_status == "DRAFT"
    assert draft.scheme_version.is_immutable is False
    assert draft.scheme.active_version_id is None
    assert draft.scheme_version.application_deadline is None
    assert len(draft.content_hash) == 64


def test_fetcher_enforces_allowlist_robots_captcha_and_network_errors() -> None:
    manifest = SourceManifest()

    # Disallowed host and synthetic host blocked
    fetcher = SafeHttpFetcher(manifest)
    with pytest.raises(SourcePolicyError, match="allowlist"):
        fetcher.fetch("https://untrusted-blog.example.com/scheme")
    with pytest.raises(SourcePolicyError, match="forbidden"):
        fetcher.fetch("https://example.invalid/scheme")
    fetcher.close()

    # robots.txt disallow respected
    def robots_disallow_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        return httpx.Response(200, text="<html><h1>Should Not Fetch</h1></html>")

    client = httpx.Client(transport=httpx.MockTransport(robots_disallow_handler))
    f_robots = SafeHttpFetcher(manifest, client=client, sleep_fn=lambda _: None)
    with pytest.raises(SourcePolicyError, match="robots.txt"):
        f_robots.fetch("https://mahadbt.maharashtra.gov.in/private/secret")

    # CAPTCHA page rejected without bypass
    def captcha_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html"},
            text="<html><body>Please verify you are human (g-recaptcha)</body></html>",
        )

    f_captcha = SafeHttpFetcher(
        manifest,
        client=httpx.Client(transport=httpx.MockTransport(captcha_handler)),
        sleep_fn=lambda _: None,
    )
    with pytest.raises(SourcePolicyError, match="CAPTCHA"):
        f_captcha.fetch("https://mahadbt.maharashtra.gov.in/portal")

    # Network failure raises SourceFetchError
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        raise httpx.ConnectTimeout("timed out", request=request)

    f_net = SafeHttpFetcher(
        manifest,
        client=httpx.Client(transport=httpx.MockTransport(timeout_handler)),
        max_retries=1,
        sleep_fn=lambda _: None,
    )
    with pytest.raises(SourceFetchError, match="Network error"):
        f_net.fetch("https://mahadbt.maharashtra.gov.in/scheme/1")


def test_pipeline_writes_draft_json_and_blocks_duplicates(tmp_path: Path) -> None:
    html = (
        b"<html><body><h1>Women Entrepreneurship Support</h1>"
        b"<h2>Overview</h2><p>Assistance for women micro-enterprises.</p>"
        b"<h2>Benefits</h2><p>Grant up to Rs. 50000.</p></body></html>"
    )

    def ok_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(200, headers={"Content-Type": "text/html"}, content=html)

    entry = _sample_entry(
        source_id="wcd_01",
        url="https://wcd.gov.in/schemes/enterprise",
    )
    entry.domain = "women_empowerment"
    manifest = SourceManifest(sources=[entry])
    fetcher = SafeHttpFetcher(
        manifest,
        client=httpx.Client(transport=httpx.MockTransport(ok_handler)),
        sleep_fn=lambda _: None,
    )
    pipeline = IngestionPipeline(manifest, fetcher, tmp_path)

    outcome = pipeline.ingest_entry(entry)
    assert outcome.output_path.exists()
    assert outcome.output_path.parent == tmp_path / "drafts" / "women_empowerment"

    loaded = DraftCatalogueRecord.model_validate(
        json.loads(outcome.output_path.read_text(encoding="utf-8"))
    )
    assert loaded.record_state == "DRAFT"
    assert loaded.scheme_version.coverage_status == "DRAFT"

    with pytest.raises(DuplicateSchemeError):
        pipeline.ingest_entry(entry)
