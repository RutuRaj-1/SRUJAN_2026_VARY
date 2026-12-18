"""Document readiness assessment engine, group satisfaction logic, and local ephemeral OCR."""

from datetime import date, datetime, timezone
import io
import re
import shutil
from typing import Any

from pypdf import PdfReader

from app.config import Settings
from app.exceptions import DocumentNotFoundError, RepositoryAccessError
from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.repositories.validated_store import ValidatedFirestoreStore
from app.schemas.catalogue import (
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.discovery import SchemeSourceReference
from app.schemas.document_checks import (
    DocumentApplicability,
    DocumentCheckSubmitRequest,
    DocumentGroupReadiness,
    DocumentMemberReadiness,
    DocumentReadinessSummary,
    DocumentRequirementsResponse,
    OcrExtractionPreviewResponse,
)
from app.schemas.documents import DocumentGroupDoc, DocumentGroupMemberDoc, DocumentTypeDoc
from app.schemas.enums import DocumentStatus, SupportedLocale
from app.schemas.rules import ComparisonRuleNode, LogicalRuleNode, RuleExpression
from app.schemas.session import DocumentCheckDoc, EvaluationDoc, SessionDoc
from app.security.boundary import AccessContext
from app.services.eligibility import _build_confirmed_snapshot, evaluate_expression

_READINESS_SEPARATE_NOTE = (
    "Document readiness is tracked separately from scheme eligibility rules and measures "
    "satisfied mandatory/applicable document groups, not individual document counts."
)
_DOCS_DISCLAIMER = (
    "Document checks and optional local OCR extract text in memory only without saving files or "
    "sending identity documents to external AI. Checks never guarantee document authenticity or "
    "government portal acceptance."
)
_OCR_DISCLAIMER = (
    "OCR output is unconfirmed and NEVER proves document authenticity, validity, or government "
    "acceptance. Review, edit, and explicitly confirm extracted fields below."
)

_AADHAAR_RE = re.compile(r"\b(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})\b")
_PAN_RE = re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b")
_ACCOUNT_RE = re.compile(r"\b(\d{6,16})\b")
_INR_RE = re.compile(r"(?:INR|Rs\.?|₹)\s*([0-9][0-9,]*(?:\.\d{1,2})?)", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_DMY_DATE_RE = re.compile(r"\b(\d{2})[/.-](\d{2})[/.-](20\d{2})\b")

ALLOWED_DOC_MIMES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
}


def mask_sensitive_text(raw: str) -> str:
    """Mask Aadhaar (12-digit), PAN, and long bank account identifiers before returning/saving."""
    masked = _AADHAAR_RE.sub(lambda m: f"XXXX-XXXX-{m.group(3)}", raw)
    masked = _PAN_RE.sub(lambda m: f"{m.group(1)[:2]}XXX{m.group(2)[-2:]}{m.group(3)}", masked)

    def _mask_long_num(m: re.Match[str]) -> str:
        val = m.group(1)
        if len(val) >= 9:
            return f"XXXXXX{val[-4:]}"
        return val

    return _ACCOUNT_RE.sub(_mask_long_num, masked)


def _mask_dict_values(fields: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in fields.items():
        if isinstance(v, str):
            out[k] = mask_sensitive_text(v)[:200]
        else:
            out[k] = v
    return out


def _detect_file_kind(data: bytes, content_type: str | None, filename: str | None) -> str | None:
    """Validate actual file magic bytes against permitted PDF/PNG/JPEG/WebP formats."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"

    ct = (content_type or "").split(";")[0].strip().lower()
    if ct in ALLOWED_DOC_MIMES:
        return None  # Magic bytes mismatched claimed MIME!
    ext = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if ext in {"pdf", "png", "jpg", "jpeg", "webp"}:
        return None
    return None


def _has_tesseract() -> bool:
    return shutil.which("tesseract") is not None


def _is_generated_during_application(dtype: DocumentTypeDoc, mem: DocumentGroupMemberDoc) -> bool:
    hay = " ".join(
        [
            dtype.code.lower(),
            dtype.issuer.lower(),
            " ".join(dtype.labels.values()).lower(),
            " ".join(mem.notes.values()).lower(),
        ]
    )
    return any(
        tok in hay
        for tok in (
            "undertaking",
            "self-declaration",
            "self declaration",
            "declaration",
            "generated during application",
            "portal-generated",
            "स्वयंघोषणा",
            "घोषणापत्र",
            "घोषणा",
        )
    )


def _format_rule_summary(expr: RuleExpression) -> str:
    if isinstance(expr, ComparisonRuleNode):
        return f"{expr.field_key} {expr.op} {expr.value}"
    assert isinstance(expr, LogicalRuleNode)
    return f" {expr.op} ".join(_format_rule_summary(ch) for ch in expr.children)


def _localized_voice_summary(
    *,
    locale: SupportedLocale,
    scheme_title: str,
    summary: DocumentReadinessSummary,
    missing_titles: list[str],
) -> str:
    if summary.applicable_groups_total == 0:
        return {
            "mr-IN": f"{scheme_title} साठी सध्या कोणतेही संरचित कागदपत्र गट प्रकाशित नाहीत.",
            "hi-IN": f"{scheme_title} के लिए अभी कोई संरचित दस्तावेज़ समूह प्रकाशित नहीं हैं।",
            "en-IN": f"No structured document groups are currently published for {scheme_title}.",
            "bn-IN": f"{scheme_title}-এর জন্য এখনও কোনো নথিপত্র গ্রুপ প্রকাশিত হয়নি।",
            "te-IN": f"{scheme_title} కోసం ప్రస్తుతానికి డాక్యుమెంట్ గ్రూపులు ప్రచురించబడలేదు.",
            "ta-IN": f"{scheme_title} திட்டத்திற்கு கட்டமைக்கப்பட்ட ஆவணக் குழுக்கள் இன்னும் வெளியிடப்படவில்லை.",
            "gu-IN": f"{scheme_title} માટે હાલમાં કોઈ દસ્તાવેજ જૂથો પ્રકાશિત થયા નથી.",
        }[locale]

    total = summary.applicable_groups_total
    sat = summary.satisfied_groups_count
    pct = f"{summary.readiness_percent:.0f}"
    if summary.overall_ready:
        return {
            "mr-IN": f"{scheme_title} साठी सर्व {total} आवश्यक कागदपत्र गट सज्ज आहेत ({pct}%). ही केवळ पूर्वतयारी तपासणी आहे.",
            "hi-IN": f"{scheme_title} के सभी {total} आवश्यक दस्तावेज़ समूह तैयार हैं ({pct}%)। यह केवल तैयारी जांच है।",
            "en-IN": f"All {total} required document groups for {scheme_title} are satisfied ({pct}%). This checks readiness only, not portal acceptance.",
            "bn-IN": f"{scheme_title}-এর সব {total}টি প্রয়োজনীয় নথি গ্রুপ সম্পূর্ণ ({pct}%)। এটি কেবল প্রস্তুতি যাচাই।",
            "te-IN": f"{scheme_title} కోసం అవసరమైన మొత్తం {total} డాక్యుమెంట్ గ్రూపులు సిద్ధంగా ఉన్నాయి ({pct}%).",
            "ta-IN": f"{scheme_title} திட்டத்திற்கான அனைத்து {total} ஆவணக் குழுக்களும் தயாராக உள்ளன ({pct}%).",
            "gu-IN": f"{scheme_title} માટે બધા {total} જરૂરી દસ્તાવેજ જૂથો તૈયાર છે ({pct}%). આ માત્ર પૂર્વ-તપાસ છે.",
        }[locale]

    listed = ", ".join(missing_titles[:3])
    return {
        "mr-IN": f"{scheme_title}: {total} पैकी {sat} आवश्यक गट पूर्ण ({pct}%). अपूर्ण किंवा बाकी: {listed}.",
        "hi-IN": f"{scheme_title}: {total} में से {sat} आवश्यक दस्तावेज़ समूह पूर्ण ({pct}%)। शेष: {listed}।",
        "en-IN": f"{scheme_title}: {sat} of {total} required document groups satisfied ({pct}%). Missing or incomplete: {listed}.",
        "bn-IN": f"{scheme_title}: {total}টির মধ্যে {sat}টি নথি গ্রুপ সম্পূর্ণ ({pct}%)। বাকি: {listed}।",
        "te-IN": f"{scheme_title}: {total} లో {sat} డాక్యుమెంట్ గ్రూపులు పూర్తయ్యాయి ({pct}%). మిగిలినవి: {listed}.",
        "ta-IN": f"{scheme_title}: {total} இல் {sat} ஆவணக் குழுக்கள் முழுமையடைந்தன ({pct}%). நிலுவை: {listed}.",
        "gu-IN": f"{scheme_title}: {total} માંથી {sat} દસ્તાવેજ જૂથો પૂર્ણ ({pct}%). બાકી: {listed}.",
    }[locale]


def _extract_fields_from_text(text: str) -> tuple[dict[str, Any], date | None]:
    masked = mask_sensitive_text(text)
    extracted: dict[str, Any] = {}
    detected_expiry: date | None = None

    lines = [ln.strip() for ln in masked.splitlines() if ln.strip()]
    if lines:
        extracted["text_excerpt"] = " | ".join(lines[:3])[:180]

    inr_m = _INR_RE.search(masked)
    if inr_m:
        extracted["detected_amount_inr"] = inr_m.group(1).replace(",", "")

    iso_dates = _ISO_DATE_RE.findall(masked)
    parsed_dates: list[date] = []
    for ds in iso_dates:
        try:
            parsed_dates.append(date.fromisoformat(ds))
        except ValueError:
            continue
    for d, m, y in _DMY_DATE_RE.findall(masked):
        try:
            parsed_dates.append(date(int(y), int(m), int(d)))
        except ValueError:
            continue
    if parsed_dates:
        detected_expiry = parsed_dates[-1]
        extracted["detected_date"] = detected_expiry.isoformat()

    if "XXXX-XXXX-" in masked:
        m_uid = re.search(r"XXXX-XXXX-\d{4}", masked)
        if m_uid:
            extracted["masked_identifier"] = m_uid.group(0)

    return extracted, detected_expiry


class DocumentReadinessService:
    """Assesses conditional document requirements & optional local OCR against session state."""

    def __init__(self, repository: DocumentRepository, settings: Settings) -> None:
        self._repo = repository
        self._store = ValidatedFirestoreStore(repository)
        self._settings = settings

    def _resolve_verified_scheme(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str | None,
        today: date,
    ) -> tuple[SchemeDoc, SchemeVersionDoc, dict[str, SchemeSourceReference]]:
        target_scheme_id = scheme_id or session_doc.selected_scheme_id
        if not target_scheme_id:
            raise DocumentNotFoundError(
                "No scheme selected yet. Select a shortlisted scheme on Stage 3 (/schemes) first."
            )

        # Enforce candidate or selected membership on citizen session
        allowed: set[str] = set(session_doc.candidate_scheme_ids)
        if session_doc.selected_scheme_id:
            allowed.add(session_doc.selected_scheme_id)
        for ev_raw in self._repo.query(
            "evaluations",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        ):
            try:
                ev = EvaluationDoc.model_validate(ev_raw)
                if ev.is_valid:
                    allowed.add(ev.scheme_id)
            except Exception:
                continue

        if target_scheme_id not in allowed:
            raise RepositoryAccessError(
                f"Scheme '{target_scheme_id}' is not associated with your active session."
            )

        scheme_raw = self._repo.get("schemes", target_scheme_id, context)
        if scheme_raw is None:
            raise DocumentNotFoundError(f"Scheme '{target_scheme_id}' was not found.")
        scheme = SchemeDoc.model_validate(scheme_raw)
        if scheme.is_synthetic or not scheme.active_version_id:
            raise ValueError(f"Scheme '{target_scheme_id}' is synthetic or lacks an active version.")

        ver_raw = self._repo.get("scheme_versions", scheme.active_version_id, context)
        if ver_raw is None:
            raise DocumentNotFoundError(
                f"Active version '{scheme.active_version_id}' was not found."
            )
        ver = SchemeVersionDoc.model_validate(ver_raw)
        if ver.is_synthetic or ver.coverage_status not in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
            raise ValueError(
                f"Scheme version '{ver.id}' has status '{ver.coverage_status}' and cannot be checked."
            )
        if not ver.is_immutable or ver.published_at is None:
            raise ValueError(f"Scheme version '{ver.id}' is not published.")
        if (ver.effective_to is not None and ver.effective_to < today) or (
            ver.effective_from is not None and ver.effective_from > today
        ):
            raise ValueError(f"Scheme version '{ver.id}' is outside its effective dates.")

        source_lookup: dict[str, SchemeSourceReference] = {}
        for src_id in ver.source_version_ids:
            src_raw = self._repo.get("source_versions", src_id, context)
            if src_raw is None:
                continue
            src = SourceVersionDoc.model_validate(src_raw)
            if (
                not src.is_synthetic
                and src.approval_state == "APPROVED"
                and (src.effective_to is None or src.effective_to >= today)
            ):
                source_lookup[src.id] = SchemeSourceReference(
                    source_version_id=src.id,
                    source_url=src.url,
                    publisher=src.publisher,
                    retrieved_at=src.retrieved_at,
                )
        if not source_lookup:
            raise ValueError("Scheme lacks verified non-expired official source references.")

        return scheme, ver, source_lookup

    def get_requirements(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str | None = None,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> DocumentRequirementsResponse:
        """Load reviewed document groups/members and compute group-level readiness."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale

        scheme, ver, source_lookup = self._resolve_verified_scheme(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme_id,
            today=current_day,
        )

        loc_raw = self._repo.get("scheme_localizations", f"{ver.id}__{active_locale}", context)
        fallback_raw = self._repo.get("scheme_localizations", f"{ver.id}__en-IN", context)
        loc_doc = (
            SchemeLocalizationDoc.model_validate(loc_raw)
            if loc_raw is not None
            else (
                SchemeLocalizationDoc.model_validate(fallback_raw)
                if fallback_raw is not None
                else None
            )
        )
        scheme_title = loc_doc.title if loc_doc else ver.official_name

        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

        # Load session DocumentCheckDocs
        checks_by_dtype: dict[str, DocumentCheckDoc] = {}
        for item in self._repo.query(
            "document_checks",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        ):
            try:
                chk = DocumentCheckDoc.model_validate(item)
            except Exception:
                continue
            checks_by_dtype[chk.document_type_id] = chk

        doc_types: dict[str, DocumentTypeDoc] = {}
        for item in self._repo.query("document_types", context):
            try:
                dt = DocumentTypeDoc.model_validate(item)
                if not dt.is_synthetic:
                    doc_types[dt.id] = dt
            except Exception:
                continue

        members_by_group: dict[str, list[DocumentGroupMemberDoc]] = {}
        for item in self._repo.query("document_group_members", context):
            try:
                mem = DocumentGroupMemberDoc.model_validate(item)
                if not mem.is_synthetic:
                    members_by_group.setdefault(mem.group_id, []).append(mem)
            except Exception:
                continue

        groups_out: list[DocumentGroupReadiness] = []
        applicable_groups_total = 0
        satisfied_groups_count = 0
        conditional_unconfirmed_groups = 0
        not_applicable_groups = 0
        missing_titles: list[str] = []

        for item in self._repo.query("document_groups", context):
            try:
                grp = DocumentGroupDoc.model_validate(item)
            except Exception:
                continue
            if grp.is_synthetic or grp.scheme_version_id != ver.id:
                continue

            cond_desc: str | None = None
            applicability: DocumentApplicability
            if grp.condition_expression is None:
                applicability = "required" if grp.is_mandatory else "conditional_unconfirmed"
            else:
                outcome = evaluate_expression(grp.condition_expression, snapshot, source_lookup)
                cond_desc = _format_rule_summary(grp.condition_expression)
                if outcome.result == "PASS":
                    applicability = "applicable_confirmed"
                elif outcome.result == "FAIL":
                    applicability = "not_applicable"
                else:
                    applicability = "conditional_unconfirmed"

            counts_toward_readiness = applicability in ("required", "applicable_confirmed")

            member_items: list[DocumentMemberReadiness] = []
            satisfied_member_ids: list[str] = []
            has_expired_member = False
            has_mismatch_member = False
            has_uncertain_member = False
            has_reported_member = False

            for mem in members_by_group.get(grp.id, []):
                dtype = doc_types.get(mem.document_type_id)
                if dtype is None:
                    continue
                chk = checks_by_dtype.get(dtype.id)
                if applicability == "not_applicable":
                    eff_status: DocumentStatus = "NOT_APPLICABLE"
                elif chk is None:
                    eff_status = "NOT_PROVIDED"
                else:
                    eff_status = chk.status
                    if chk.expiry_date is not None and chk.expiry_date < current_day:
                        eff_status = "POSSIBLY_EXPIRED"

                is_member_satisfied = eff_status == "CONFIRMED_PRESENT"
                if is_member_satisfied:
                    satisfied_member_ids.append(dtype.id)
                elif eff_status == "POSSIBLY_EXPIRED":
                    has_expired_member = True
                elif eff_status in ("POSSIBLE_MISMATCH", "HUMAN_REVIEW_NEEDED"):
                    has_mismatch_member = True
                elif eff_status == "OCR_UNCERTAIN":
                    has_uncertain_member = True
                elif eff_status == "REPORTED_AVAILABLE":
                    has_reported_member = True

                member_items.append(
                    DocumentMemberReadiness(
                        document_type_id=dtype.id,
                        code=dtype.code,
                        label=dtype.labels.get(active_locale) or dtype.labels["en-IN"],
                        issuer=dtype.issuer,
                        validity_days=dtype.validity_days,
                        is_preferred=mem.is_preferred,
                        generated_during_application=_is_generated_during_application(dtype, mem),
                        note=mem.notes.get(active_locale) or mem.notes.get("en-IN"),
                        status=eff_status,
                        reported_available=chk.reported_available if chk else None,
                        expiry_date=chk.expiry_date if chk else None,
                        confirmed_fields=chk.confirmed_fields if chk else {},
                        ocr_confidence=chk.ocr_confidence if chk else None,
                        mismatch_notes=chk.mismatch_notes if chk else [],
                        is_synthetic_sample=chk.is_synthetic_sample if chk else False,
                        group_satisfied_by_this=is_member_satisfied,
                        updated_at=chk.updated_at if chk else None,
                    )
                )

            member_items.sort(key=lambda m: (0 if m.is_preferred else 1, m.document_type_id))
            grp_title = grp.title.get(active_locale) or grp.title.get("en-IN") or grp.id

            sat_count = len(satisfied_member_ids)
            is_grp_satisfied = False
            if applicability == "not_applicable":
                grp_status: DocumentStatus = "NOT_APPLICABLE"
                is_grp_satisfied = True
                not_applicable_groups += 1
            else:
                if sat_count >= grp.min_required:
                    grp_status = "CONFIRMED_PRESENT"
                    is_grp_satisfied = True
                elif has_mismatch_member:
                    grp_status = "POSSIBLE_MISMATCH"
                elif has_expired_member:
                    grp_status = "POSSIBLY_EXPIRED"
                elif has_uncertain_member:
                    grp_status = "OCR_UNCERTAIN"
                elif has_reported_member:
                    grp_status = "REPORTED_AVAILABLE"
                else:
                    grp_status = "NOT_PROVIDED"

                if counts_toward_readiness:
                    applicable_groups_total += 1
                    if is_grp_satisfied:
                        satisfied_groups_count += 1
                    else:
                        missing_titles.append(grp_title)
                else:
                    conditional_unconfirmed_groups += 1

            groups_out.append(
                DocumentGroupReadiness(
                    group_id=grp.id,
                    title=grp_title,
                    min_required=grp.min_required,
                    is_mandatory=grp.is_mandatory,
                    applicability=applicability,
                    condition_description=cond_desc,
                    group_status=grp_status,
                    satisfied_count=sat_count,
                    is_group_satisfied=is_grp_satisfied,
                    counts_toward_readiness=counts_toward_readiness,
                    selected_alternative_id=satisfied_member_ids[0] if satisfied_member_ids else None,
                    source_version_id=grp.source_version_id,
                    members=member_items,
                )
            )

        groups_out.sort(key=lambda g: (0 if g.counts_toward_readiness else 1, g.group_id))

        missing_or_incomplete = max(0, applicable_groups_total - satisfied_groups_count)
        readiness_pct = (
            round((satisfied_groups_count / applicable_groups_total) * 100.0, 1)
            if applicable_groups_total > 0
            else 100.0
        )

        summary = DocumentReadinessSummary(
            applicable_groups_total=applicable_groups_total,
            satisfied_groups_count=satisfied_groups_count,
            missing_or_incomplete_groups=missing_or_incomplete,
            conditional_unconfirmed_groups=conditional_unconfirmed_groups,
            not_applicable_groups=not_applicable_groups,
            readiness_percent=readiness_pct,
            overall_ready=(applicable_groups_total == 0 or missing_or_incomplete == 0),
            separate_from_eligibility_note=_READINESS_SEPARATE_NOTE,
        )

        return DocumentRequirementsResponse(
            session_id=session_doc.id,
            locale=active_locale,
            scheme_id=scheme.id,
            scheme_version_id=ver.id,
            scheme_title=scheme_title,
            groups=groups_out,
            summary=summary,
            ocr_enabled=self._settings.ocr_enabled,
            image_ocr_available=_has_tesseract(),
            max_upload_bytes=self._settings.max_document_upload_bytes,
            voice_summary_text=_localized_voice_summary(
                locale=active_locale,
                scheme_title=scheme_title,
                summary=summary,
                missing_titles=missing_titles,
            ),
            disclaimer=_DOCS_DISCLAIMER,
        )

    def submit_check(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        payload: DocumentCheckSubmitRequest,
        today: date | None = None,
    ) -> DocumentRequirementsResponse:
        """Persist a verified/updated DocumentCheckDoc for the session and recompute group readiness."""
        now = datetime.now(timezone.utc)
        current_day = today or now.date()

        scheme, ver, _ = self._resolve_verified_scheme(
            session_doc=session_doc,
            context=context,
            scheme_id=payload.scheme_id,
            today=current_day,
        )

        # Ensure document_type_id actually belongs to this verified scheme version
        valid_group_ids = {
            item["id"]
            for item in self._repo.query("document_groups", context)
            if item.get("scheme_version_id") == ver.id and not item.get("is_synthetic")
        }
        linked_to_scheme = any(
            item.get("group_id") in valid_group_ids
            and item.get("document_type_id") == payload.document_type_id
            and not item.get("is_synthetic")
            for item in self._repo.query("document_group_members", context)
        )
        if not linked_to_scheme:
            raise DocumentNotFoundError(
                f"Document type '{payload.document_type_id}' is not part of scheme '{scheme.id}'."
            )

        dtype_raw = self._repo.get("document_types", payload.document_type_id, context)
        if dtype_raw is None:
            raise DocumentNotFoundError(f"Document type '{payload.document_type_id}' not found.")
        dtype = DocumentTypeDoc.model_validate(dtype_raw)
        if dtype.is_synthetic:
            raise DocumentNotFoundError("Synthetic catalogue document types are blocked.")

        check_id = f"doccheck_{session_doc.id}__{payload.document_type_id}"
        if payload.action == "reset":
            self._repo.delete("document_checks", check_id, context)
            return self.get_requirements(
                session_doc=session_doc,
                context=context,
                scheme_id=scheme.id,
                locale=payload.locale or session_doc.locale,
                today=current_day,
            )

        safe_notes = [mask_sensitive_text(n)[:200] for n in payload.mismatch_notes if n.strip()]
        safe_confirmed = _mask_dict_values(payload.confirmed_fields)

        if payload.action == "mark_missing":
            status_val: DocumentStatus = "NOT_PROVIDED"
            reported_avail: bool | None = False
        elif payload.action == "report_incomplete":
            status_val = "HUMAN_REVIEW_NEEDED" if not safe_notes else "POSSIBLE_MISMATCH"
            reported_avail = payload.reported_available
        elif payload.expiry_date is not None and payload.expiry_date < current_day:
            status_val = "POSSIBLY_EXPIRED"
            reported_avail = True if payload.reported_available is None else payload.reported_available
        elif safe_notes:
            status_val = "POSSIBLE_MISMATCH"
            reported_avail = True if payload.reported_available is None else payload.reported_available
        elif payload.action == "confirm_ocr":
            status_val = "CONFIRMED_PRESENT" if payload.explicit_confirmation else "OCR_UNCERTAIN"
            reported_avail = True
        else:
            # confirm_available
            if payload.explicit_confirmation:
                status_val = "CONFIRMED_PRESENT"
                reported_avail = True
            else:
                status_val = "REPORTED_AVAILABLE"
                reported_avail = True if payload.reported_available is None else payload.reported_available

        check_model = DocumentCheckDoc(
            id=check_id,
            session_id=session_doc.id,
            owner_id=session_doc.owner_id,
            document_type_id=payload.document_type_id,
            status=status_val,
            reported_available=reported_avail,
            extracted_fields={},
            confirmed_fields=safe_confirmed,
            ocr_confidence=payload.ocr_confidence,
            expiry_date=payload.expiry_date,
            mismatch_notes=safe_notes,
            is_synthetic_sample=payload.is_synthetic_sample,
            updated_at=now,
        )

        if self._repo.get("document_checks", check_id, context) is not None:
            self._repo.update(
                "document_checks",
                check_id,
                check_model.model_dump(mode="json", exclude={"id", "session_id", "owner_id"}),
                context,
            )
        else:
            self._store.create_scoped_record("document_checks", check_model, context)

        return self.get_requirements(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=payload.locale or session_doc.locale,
            today=current_day,
        )

    def extract_local_ocr_preview(
        self,
        *,
        session_doc: SessionDoc,
        document_type_id: str,
        filename: str,
        content_type: str | None,
        raw_bytes: bytes,
    ) -> OcrExtractionPreviewResponse:
        """Process uploaded synthetic/citizen document in memory only; never transmit or persist."""
        if not self._settings.ocr_enabled:
            raise PermissionError(
                "Optional OCR extraction is disabled on this server (OCR_ENABLED=false). Use manual confirmation below."
            )

        if len(raw_bytes) == 0:
            raise ValueError("Uploaded document file is empty.")
        if len(raw_bytes) > self._settings.max_document_upload_bytes:
            raise OverflowError(
                f"Document exceeds maximum upload limit of {self._settings.max_document_upload_bytes} bytes."
            )

        detected_mime = _detect_file_kind(raw_bytes, content_type, filename)
        if detected_mime is None:
            raise ValueError(
                "Unsupported document format. Upload a valid PDF, PNG, JPEG, or WebP file."
            )

        if detected_mime == "application/pdf":
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
                pages_text = [page.extract_text() or "" for page in reader.pages[:5]]
                combined = "\n".join(pages_text).strip()
            except Exception as exc:
                raise ValueError(f"Unable to parse PDF file cleanly: {exc}") from exc

            if not combined:
                return OcrExtractionPreviewResponse(
                    session_id=session_doc.id,
                    document_type_id=document_type_id,
                    filename=filename,
                    content_type=detected_mime,
                    extraction_engine="pypdf_local",
                    status="ocr_uncertain",
                    confidence=0.2,
                    extracted_fields={},
                    detected_expiry_date=None,
                    warnings=[
                        "No embedded text layer found in PDF (scanned PDF). Please confirm details manually."
                    ],
                    disclaimer=_OCR_DISCLAIMER,
                )

            extracted_fields, detected_expiry = _extract_fields_from_text(combined)
            confidence = 0.85 if extracted_fields else 0.45
            return OcrExtractionPreviewResponse(
                session_id=session_doc.id,
                document_type_id=document_type_id,
                filename=filename,
                content_type=detected_mime,
                extraction_engine="pypdf_local",
                status="extracted_unconfirmed" if confidence >= 0.6 else "ocr_uncertain",
                confidence=confidence,
                extracted_fields=extracted_fields,
                detected_expiry_date=detected_expiry,
                warnings=[],
                disclaimer=_OCR_DISCLAIMER,
            )

        # Image formats: local Tesseract only if installed (NEVER sent to external AI)
        if _has_tesseract():
            try:
                import pytesseract  # type: ignore[import-not-found]
                from PIL import Image  # type: ignore[import-not-found]

                with Image.open(io.BytesIO(raw_bytes)) as img:
                    text = pytesseract.image_to_string(img)
                extracted_fields, detected_expiry = _extract_fields_from_text(text or "")
                conf = 0.72 if extracted_fields else 0.3
                return OcrExtractionPreviewResponse(
                    session_id=session_doc.id,
                    document_type_id=document_type_id,
                    filename=filename,
                    content_type=detected_mime,
                    extraction_engine="tesseract_local",
                    status="extracted_unconfirmed" if conf >= 0.6 else "ocr_uncertain",
                    confidence=conf,
                    extracted_fields=extracted_fields,
                    detected_expiry_date=detected_expiry,
                    warnings=[] if extracted_fields else ["Low text signal in uploaded image."],
                    disclaimer=_OCR_DISCLAIMER,
                )
            except Exception as exc:
                return OcrExtractionPreviewResponse(
                    session_id=session_doc.id,
                    document_type_id=document_type_id,
                    filename=filename,
                    content_type=detected_mime,
                    extraction_engine="tesseract_local",
                    status="ocr_uncertain",
                    confidence=0.0,
                    extracted_fields={},
                    warnings=[f"Local image OCR failed cleanly ({exc}); enter details manually."],
                    disclaimer=_OCR_DISCLAIMER,
                )

        return OcrExtractionPreviewResponse(
            session_id=session_doc.id,
            document_type_id=document_type_id,
            filename=filename,
            content_type=detected_mime,
            extraction_engine="unavailable",
            status="ocr_unavailable",
            confidence=0.0,
            extracted_fields={},
            detected_expiry_date=None,
            warnings=[
                "Local image OCR engine (Tesseract) is not installed on this host. Uploaded image was NOT stored or sent externally; confirm document details manually below."
            ],
            disclaimer=_OCR_DISCLAIMER,
        )
