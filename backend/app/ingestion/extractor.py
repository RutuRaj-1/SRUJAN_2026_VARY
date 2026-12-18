"""HTML (BeautifulSoup) and PDF (pypdf) extraction with field-level evidence."""

from datetime import datetime
import io
import re
from typing import Literal
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader

from app.ingestion.errors import ExtractionError

_WHITESPACE_RE = re.compile(r"\s+")
_DEADLINE_RE = re.compile(
    r"(?:last\s+date|deadline|apply\s+before|closing\s+date)\s*[:\-]?\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}|[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
    re.IGNORECASE,
)
_AMOUNT_INR_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)

_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "description": ("overview", "about", "description", "objective", "summary", "introduction"),
    "benefits": ("benefit", "benefits", "assistance", "subsidy", "scholarship", "amount", "incentive"),
    "eligibility": ("eligibility", "eligible", "who can apply", "criteria", "qualification"),
    "documents": ("document", "documents", "required documents", "certificates", "enclosures"),
    "application_procedure": (
        "how to apply",
        "application process",
        "application procedure",
        "steps to apply",
        "procedure",
    ),
    "deadline": ("deadline", "last date", "important dates", "timeline", "validity"),
}


class FieldEvidence(BaseModel):
    """Source provenance attached to every extracted field."""

    model_config = ConfigDict(extra="forbid")

    field_name: str
    source_id: str
    source_version_id: str
    source_url: str
    evidence_locator: str
    checksum: str
    extracted_at: datetime
    snippet: str = Field(max_length=500)


class ExtractedSchemeRaw(BaseModel):
    """Normalized extraction output before draft schema construction (missing fields stay None)."""

    model_config = ConfigDict(extra="forbid")

    official_name: str | None = None
    description: str | None = None
    benefits_text: str | None = None
    benefit_amount_inr: float | None = None
    eligibility_conditions: list[str] = Field(default_factory=list)
    required_documents: list[str] = Field(default_factory=list)
    application_steps_text: list[str] = Field(default_factory=list)
    deadline_text: str | None = None
    official_application_links: list[str] = Field(default_factory=list)
    source_type: Literal["html", "pdf"]
    evidence: dict[str, FieldEvidence] = Field(default_factory=dict)


def _clean_text(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text).strip()


def _classify_heading(heading_text: str) -> str | None:
    lower = heading_text.lower()
    for canonical, aliases in _SECTION_ALIASES.items():
        if any(alias in lower for alias in aliases):
            return canonical
    return None


def _classify_pdf_heading(line: str) -> str | None:
    """Detect section headers in PDF text without misclassifying full prose sentences."""
    stripped = line.strip()
    if not stripped or stripped.endswith(".") or ":" in stripped:
        return None
    normalized = re.sub(r"^(?:\d+[.)]\s*|[•\-*]\s*)", "", stripped).strip()
    words = normalized.split()
    if len(words) > 4:
        return None
    return _classify_heading(normalized)


def _split_list_items(text: str) -> list[str]:
    parts = [p.strip(" •-\t\n\r") for p in re.split(r"[\n;•]+", text) if p.strip(" •-\t\n\r")]
    return [part for part in parts if len(part) >= 3]


def _make_evidence(
    *,
    field_name: str,
    source_id: str,
    source_version_id: str,
    source_url: str,
    locator: str,
    checksum: str,
    extracted_at: datetime,
    text: str,
) -> FieldEvidence:
    return FieldEvidence(
        field_name=field_name,
        source_id=source_id,
        source_version_id=source_version_id,
        source_url=source_url,
        evidence_locator=locator,
        checksum=checksum,
        extracted_at=extracted_at,
        snippet=_clean_text(text)[:500],
    )


def _parse_amount_inr(text: str | None) -> float | None:
    if not text:
        return None
    match = _AMOUNT_INR_RE.search(text)
    if not match:
        return None
    numeric_str = match.group(1).replace(",", "")
    try:
        return float(numeric_str)
    except ValueError:
        return None


def extract_html_scheme(
    html_bytes: bytes,
    *,
    source_id: str,
    source_version_id: str,
    source_url: str,
    checksum: str,
    extracted_at: datetime,
) -> ExtractedSchemeRaw:
    """Extract scheme sections and links from public HTML using BeautifulSoup."""
    if not html_bytes.strip():
        raise ExtractionError("HTML content is empty.")

    soup = BeautifulSoup(html_bytes.decode("utf-8", errors="replace"), "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title_el = soup.find("h1") or soup.find("title")
    official_name = _clean_text(title_el.get_text(" ")) if title_el else None
    if official_name == "":
        official_name = None

    evidence: dict[str, FieldEvidence] = {}
    if official_name:
        evidence["official_name"] = _make_evidence(
            field_name="official_name",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="h1/title",
            checksum=checksum,
            extracted_at=extracted_at,
            text=official_name,
        )

    section_texts: dict[str, list[str]] = {}
    section_lists: dict[str, list[str]] = {}
    section_locators: dict[str, str] = {}

    for heading in soup.find_all(["h1", "h2", "h3", "h4"]):
        heading_text = _clean_text(heading.get_text(" "))
        section_key = _classify_heading(heading_text)
        if not section_key:
            continue

        collected_text: list[str] = []
        collected_items: list[str] = []
        for sibling in heading.find_next_siblings():
            if sibling.name in ("h1", "h2", "h3", "h4"):
                break
            if sibling.name in ("ul", "ol"):
                for li in sibling.find_all("li"):
                    item_txt = _clean_text(li.get_text(" "))
                    if item_txt:
                        collected_items.append(item_txt)
            else:
                para = _clean_text(sibling.get_text(" "))
                if para:
                    collected_text.append(para)

        if collected_text:
            section_texts.setdefault(section_key, []).extend(collected_text)
        if collected_items:
            section_lists.setdefault(section_key, []).extend(collected_items)
        section_locators.setdefault(section_key, f"{heading.name}:{heading_text[:80]}")

    description = _clean_text(" ".join(section_texts.get("description", []))) or None
    if description is None:
        first_p = soup.find("p")
        if first_p:
            candidate_p = _clean_text(first_p.get_text(" "))
            if len(candidate_p) >= 20:
                description = candidate_p
                section_locators.setdefault("description", "p:first")

    if description:
        evidence["description"] = _make_evidence(
            field_name="description",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator=section_locators.get("description", "description"),
            checksum=checksum,
            extracted_at=extracted_at,
            text=description,
        )

    benefits_combined = _clean_text(
        " ".join(section_texts.get("benefits", []) + section_lists.get("benefits", []))
    ) or None
    benefit_amount = _parse_amount_inr(benefits_combined)
    if benefits_combined:
        evidence["benefits_text"] = _make_evidence(
            field_name="benefits_text",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator=section_locators.get("benefits", "benefits"),
            checksum=checksum,
            extracted_at=extracted_at,
            text=benefits_combined,
        )

    eligibility_conditions = section_lists.get("eligibility") or _split_list_items(
        "\n".join(section_texts.get("eligibility", []))
    )
    if eligibility_conditions:
        evidence["eligibility_conditions"] = _make_evidence(
            field_name="eligibility_conditions",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator=section_locators.get("eligibility", "eligibility"),
            checksum=checksum,
            extracted_at=extracted_at,
            text="; ".join(eligibility_conditions),
        )

    required_documents = section_lists.get("documents") or _split_list_items(
        "\n".join(section_texts.get("documents", []))
    )
    if required_documents:
        evidence["required_documents"] = _make_evidence(
            field_name="required_documents",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator=section_locators.get("documents", "documents"),
            checksum=checksum,
            extracted_at=extracted_at,
            text="; ".join(required_documents),
        )

    application_steps_text = section_lists.get("application_procedure") or _split_list_items(
        "\n".join(section_texts.get("application_procedure", []))
    )
    if application_steps_text:
        evidence["application_steps_text"] = _make_evidence(
            field_name="application_steps_text",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator=section_locators.get("application_procedure", "application_procedure"),
            checksum=checksum,
            extracted_at=extracted_at,
            text="; ".join(application_steps_text),
        )

    full_text = _clean_text(soup.get_text(" "))
    deadline_section = _clean_text(" ".join(section_texts.get("deadline", [])))
    deadline_match = _DEADLINE_RE.search(deadline_section or full_text)
    deadline_text = deadline_match.group(1) if deadline_match else (deadline_section or None)
    if deadline_text:
        evidence["deadline_text"] = _make_evidence(
            field_name="deadline_text",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator=section_locators.get("deadline", "text:deadline"),
            checksum=checksum,
            extracted_at=extracted_at,
            text=deadline_text,
        )

    links: list[str] = []
    for anchor in soup.find_all("a", href=True):
        label = _clean_text(anchor.get_text(" ")).lower()
        href = str(anchor["href"]).strip()
        if not href or href.startswith("#") or href.startswith("javascript:"):
            continue
        if any(k in label for k in ("apply", "portal", "registration", "official", "submit")):
            resolved = urljoin(source_url, href)
            if resolved not in links:
                links.append(resolved)
    if links:
        evidence["official_application_links"] = _make_evidence(
            field_name="official_application_links",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="a[href]",
            checksum=checksum,
            extracted_at=extracted_at,
            text=", ".join(links),
        )

    return ExtractedSchemeRaw(
        official_name=official_name,
        description=description,
        benefits_text=benefits_combined,
        benefit_amount_inr=benefit_amount,
        eligibility_conditions=eligibility_conditions,
        required_documents=required_documents,
        application_steps_text=application_steps_text,
        deadline_text=deadline_text,
        official_application_links=links,
        source_type="html",
        evidence=evidence,
    )


def extract_pdf_scheme(
    pdf_bytes: bytes,
    *,
    source_id: str,
    source_version_id: str,
    source_url: str,
    checksum: str,
    extracted_at: datetime,
) -> ExtractedSchemeRaw:
    """Extract scheme sections from a public PDF circular using pypdf."""
    if not pdf_bytes:
        raise ExtractionError("PDF content is empty.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ExtractionError(f"Failed to parse PDF document: {exc}") from exc

    pages_text: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise ExtractionError(f"Failed reading PDF page {idx}: {exc}") from exc
        if text.strip():
            pages_text.append(text)

    if not pages_text:
        raise ExtractionError("PDF contains no extractable text.")

    combined = "\n".join(pages_text)
    lines = [line.strip() for line in combined.splitlines() if line.strip()]
    official_name = lines[0] if lines else None

    evidence: dict[str, FieldEvidence] = {}
    if official_name:
        evidence["official_name"] = _make_evidence(
            field_name="official_name",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="Page 1, Line 1",
            checksum=checksum,
            extracted_at=extracted_at,
            text=official_name,
        )

    section_buckets: dict[str, list[str]] = {}
    current_section = "description"
    for line in lines[1:]:
        matched_section = _classify_pdf_heading(line)
        if matched_section:
            current_section = matched_section
            continue
        section_buckets.setdefault(current_section, []).append(line)

    description = _clean_text(" ".join(section_buckets.get("description", []))) or None
    if description:
        evidence["description"] = _make_evidence(
            field_name="description",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF section: description",
            checksum=checksum,
            extracted_at=extracted_at,
            text=description,
        )

    benefits_text = _clean_text(" ".join(section_buckets.get("benefits", []))) or None
    benefit_amount = _parse_amount_inr(benefits_text)
    if benefits_text:
        evidence["benefits_text"] = _make_evidence(
            field_name="benefits_text",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF section: benefits",
            checksum=checksum,
            extracted_at=extracted_at,
            text=benefits_text,
        )

    eligibility_conditions = _split_list_items("\n".join(section_buckets.get("eligibility", [])))
    if eligibility_conditions:
        evidence["eligibility_conditions"] = _make_evidence(
            field_name="eligibility_conditions",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF section: eligibility",
            checksum=checksum,
            extracted_at=extracted_at,
            text="; ".join(eligibility_conditions),
        )

    required_documents = _split_list_items("\n".join(section_buckets.get("documents", [])))
    if required_documents:
        evidence["required_documents"] = _make_evidence(
            field_name="required_documents",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF section: documents",
            checksum=checksum,
            extracted_at=extracted_at,
            text="; ".join(required_documents),
        )

    application_steps_text = _split_list_items(
        "\n".join(section_buckets.get("application_procedure", []))
    )
    if application_steps_text:
        evidence["application_steps_text"] = _make_evidence(
            field_name="application_steps_text",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF section: application_procedure",
            checksum=checksum,
            extracted_at=extracted_at,
            text="; ".join(application_steps_text),
        )

    deadline_match = _DEADLINE_RE.search(combined)
    deadline_text = deadline_match.group(1) if deadline_match else None
    if deadline_text:
        evidence["deadline_text"] = _make_evidence(
            field_name="deadline_text",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF text: deadline",
            checksum=checksum,
            extracted_at=extracted_at,
            text=deadline_text,
        )

    links = list(dict.fromkeys(re.findall(r"https?://[^\s)\]>]+", combined)))
    if links:
        evidence["official_application_links"] = _make_evidence(
            field_name="official_application_links",
            source_id=source_id,
            source_version_id=source_version_id,
            source_url=source_url,
            locator="PDF URL match",
            checksum=checksum,
            extracted_at=extracted_at,
            text=", ".join(links),
        )

    return ExtractedSchemeRaw(
        official_name=official_name,
        description=description,
        benefits_text=benefits_text,
        benefit_amount_inr=benefit_amount,
        eligibility_conditions=eligibility_conditions,
        required_documents=required_documents,
        application_steps_text=application_steps_text,
        deadline_text=deadline_text,
        official_application_links=links,
        source_type="pdf",
        evidence=evidence,
    )
