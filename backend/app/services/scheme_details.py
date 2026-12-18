"""Verified comprehensive scheme details retrieval without inventing missing data."""

from datetime import date, datetime, timedelta, timezone
from typing import Literal

from app.exceptions import DocumentNotFoundError, RepositoryAccessError
from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.schemas.catalogue import (
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.discovery import SchemeSourceReference
from app.schemas.documents import (
    ApplicationStepDoc,
    DocumentGroupDoc,
    DocumentGroupMemberDoc,
    DocumentTypeDoc,
)
from app.schemas.enums import SupportedLocale
from app.schemas.rules import ComparisonRuleNode, EligibilityRuleDoc, LogicalRuleNode, RuleExpression
from app.schemas.scheme_details import (
    ConditionalDocumentGroupDetail,
    DocumentAlternativeMemberDetail,
    EligibilityCriterionSummary,
    PersonalizedAssessmentSnapshot,
    SchemeDetailsResponse,
    SchemeFieldAvailability,
    SourceEvidenceDetail,
)
from app.schemas.session import EvaluationDoc, SessionDoc
from app.security.boundary import AccessContext
from app.services.eligibility import (
    EligibilityEvaluationService,
    _build_confirmed_snapshot,
    evaluate_expression,
)

_DETAILS_DISCLAIMER = (
    "Information below reflects verified reviewed scheme records only. Unavailable deadlines, "
    "timelines, or contacts are marked explicitly rather than estimated, and preliminary eligibility "
    "never guarantees government sanction."
)


def _format_comparison(node: ComparisonRuleNode) -> str:
    if node.op == "BETWEEN":
        unit = f" {node.units}" if node.units else ""
        return f"{node.field_key} BETWEEN {node.value}..{node.max_value}{unit}"
    unit = f" {node.units}" if node.units else ""
    return f"{node.field_key} {node.op} {node.value}{unit}"


def _extract_criteria_and_exclusions(
    expr: RuleExpression,
    *,
    under_not: bool = False,
) -> tuple[list[EligibilityCriterionSummary], list[EligibilityCriterionSummary]]:
    criteria: list[EligibilityCriterionSummary] = []
    exclusions: list[EligibilityCriterionSummary] = []

    if isinstance(expr, ComparisonRuleNode):
        is_excl = under_not or expr.op == "NOT_IN"
        summary = EligibilityCriterionSummary(
            rule_id=expr.rule_id,
            field_key=expr.field_key,
            operator=f"NOT({expr.op})" if under_not else expr.op,
            expected_summary=_format_comparison(expr),
            reason_code=expr.reason_code,
            source_version_id=expr.source_version_id,
            is_exclusion=is_excl,
        )
        if is_excl:
            exclusions.append(summary)
        else:
            criteria.append(summary)
        return criteria, exclusions

    assert isinstance(expr, LogicalRuleNode)
    next_not = not under_not if expr.op == "NOT" else under_not
    for child in expr.children:
        c_sub, e_sub = _extract_criteria_and_exclusions(child, under_not=next_not)
        criteria.extend(c_sub)
        exclusions.extend(e_sub)
    return criteria, exclusions


def _compute_freshness(
    effective_to: date | None,
    current_day: date,
) -> Literal["fresh", "expiring_soon", "unverified_date"]:
    if effective_to is None:
        return "unverified_date"
    if effective_to <= current_day + timedelta(days=30):
        return "expiring_soon"
    return "fresh"


def _localized_spoken_summary(
    *,
    locale: SupportedLocale,
    title: str,
    summary: str,
    status: str | None,
    deadline: date | None,
) -> str:
    deadline_str = deadline.isoformat() if deadline else None
    status_lines: dict[str, dict[SupportedLocale, str]] = {
        "PASS": {
            "mr-IN": "सध्याच्या माहितीनुसार तुम्ही प्राथमिक पात्र आहात.",
            "hi-IN": "पुष्ट जानकारी के अनुसार आप प्रारंभिक रूप से पात्र हैं।",
            "en-IN": "You currently match preliminary eligibility criteria.",
            "bn-IN": "নিশ্চিত তথ্যের ভিত্তিতে আপনি প্রাথমিক যোগ্যতার শর্ত পূরণ করছেন।",
            "te-IN": "నిర్ధారిత సమాచారం ప్రకారం మీరు ప్రాథమిక అర్హత కలిగి ఉన్నారు.",
            "ta-IN": "உறுதிப்படுத்தப்பட்ட தகவலின்படி நீங்கள் முதற்கட்ட தகுதி பெறுகிறீர்கள்.",
            "gu-IN": "પુષ્ટ માહિતી મુજબ તમે પ્રાથમિક પાત્રતા ધરાવો છો.",
        },
        "UNKNOWN": {
            "mr-IN": "अधिक पात्रता माहिती आवश्यक आहे.",
            "hi-IN": "कुछ पात्रता जानकारी अभी शेष है।",
            "en-IN": "Additional confirmed information is needed for complete eligibility.",
            "bn-IN": "সম্পূর্ণ যোগ্যতা যাচাইয়ের জন্য আরও কিছু তথ্য প্রয়োজন।",
            "te-IN": "పూర్తి అర్హత నిర్ధారణకు మరికొంత సమాచారం అవసరం.",
            "ta-IN": "முழுத் தகுதியைச் சரிபார்க்க கூடுதல் விவரங்கள் தேவை.",
            "gu-IN": "સંપૂર્ણ પાત્રતા ચકાસવા માટે વધુ માહિતી જરૂરી છે.",
        },
        "FAIL": {
            "mr-IN": "काही अनिवार्य अटी सध्या पूर्ण होत नाहीत.",
            "hi-IN": "वर्तमान में कुछ अनिवार्य शर्तें पूरी नहीं होतीं।",
            "en-IN": "Mandatory criteria are currently unmet based on confirmed details.",
            "bn-IN": "বর্তমান নিশ্চিত তথ্য অনুযায়ী কিছু বাধ্যতামূলক শর্ত পূরণ হয়নি।",
            "te-IN": "ప్రస్తుత వివరాల ప్రకారం కొన్ని తప్పనిసరి నిబంధనలు సరిపోలడం లేదు.",
            "ta-IN": "தற்போதைய விவரங்களின்படி சில கட்டாய நிபந்தனைகள் பூர்த்தியாகவில்லை.",
            "gu-IN": "હાલની પુષ્ટ વિગતો મુજબ કેટલીક ફરજિયાત શરતો પૂર્ણ થતી નથી.",
        },
    }
    deadline_labels: dict[SupportedLocale, str] = {
        "mr-IN": "अर्ज अंतिम दिनांक",
        "hi-IN": "आवेदन की अंतिम तिथि",
        "en-IN": "Official application deadline",
        "bn-IN": "আবেদনের শেষ তারিখ",
        "te-IN": "దరఖాస్తు చివరి తేదీ",
        "ta-IN": "விண்ணப்ப கடைசி தேதி",
        "gu-IN": "અરજીની અંતિમ તારીખ",
    }
    parts = [f"{title}.", summary]
    if status in status_lines:
        parts.append(status_lines[status][locale])
    if deadline_str:
        parts.append(f"{deadline_labels[locale]}: {deadline_str}.")
    return " ".join(parts)


class SchemeDetailsService:
    """Retrieves verified scheme information, provenance, and conditional documents."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository
        self._evaluator = EligibilityEvaluationService(repository)

    def get_scheme_details(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> SchemeDetailsResponse:
        """Validate session membership, publication, and freshness before assembling details."""
        now = datetime.now(timezone.utc)
        current_day = today or now.date()
        active_locale: SupportedLocale = locale or session_doc.locale

        # Enforce candidate membership in active citizen session
        eval_rows = self._repo.query(
            "evaluations",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        allowed_scheme_ids: set[str] = set(session_doc.candidate_scheme_ids)
        if session_doc.selected_scheme_id:
            allowed_scheme_ids.add(session_doc.selected_scheme_id)
        for ev_raw in eval_rows:
            try:
                ev_doc = EvaluationDoc.model_validate(ev_raw)
                if ev_doc.is_valid:
                    allowed_scheme_ids.add(ev_doc.scheme_id)
            except Exception:
                continue

        if scheme_id not in allowed_scheme_ids:
            raise RepositoryAccessError(
                f"Scheme '{scheme_id}' is not part of this session's candidate schemes."
            )

        scheme_raw = self._repo.get("schemes", scheme_id, context)
        if scheme_raw is None:
            raise DocumentNotFoundError(f"Scheme '{scheme_id}' was not found.")
        scheme = SchemeDoc.model_validate(scheme_raw)
        if scheme.is_synthetic:
            raise ValueError("Synthetic test schemes cannot be exposed.")
        if not scheme.active_version_id:
            raise ValueError(f"Scheme '{scheme_id}' has no active published version.")

        ver_raw = self._repo.get("scheme_versions", scheme.active_version_id, context)
        if ver_raw is None:
            raise DocumentNotFoundError(
                f"Active version '{scheme.active_version_id}' was not found."
            )
        ver = SchemeVersionDoc.model_validate(ver_raw)
        if ver.is_synthetic or ver.coverage_status not in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
            raise ValueError(
                f"Scheme version '{ver.id}' has status '{ver.coverage_status}' and cannot be displayed."
            )
        if not ver.is_immutable or ver.published_at is None:
            raise ValueError(f"Scheme version '{ver.id}' is not published.")
        if (ver.effective_to is not None and ver.effective_to < current_day) or (
            ver.effective_from is not None and ver.effective_from > current_day
        ):
            raise ValueError(f"Scheme version '{ver.id}' is outside its verified effective dates.")

        # Validate & gather source references
        source_details: list[SourceEvidenceDetail] = []
        source_lookup: dict[str, SchemeSourceReference] = {}
        latest_review: datetime | None = None

        for src_id in ver.source_version_ids:
            src_raw = self._repo.get("source_versions", src_id, context)
            if src_raw is None:
                continue
            src = SourceVersionDoc.model_validate(src_raw)
            if src.is_synthetic or src.approval_state != "APPROVED":
                continue
            if src.effective_to is not None and src.effective_to < current_day:
                continue
            if src.reviewed_at is not None and (
                latest_review is None or src.reviewed_at > latest_review
            ):
                latest_review = src.reviewed_at
            source_details.append(
                SourceEvidenceDetail(
                    source_version_id=src.id,
                    source_id=src.source_id,
                    version=src.version,
                    url=src.url,
                    publisher=src.publisher,
                    document_title=src.document_title,
                    evidence_locator=src.evidence_locator,
                    retrieved_at=src.retrieved_at,
                    reviewed_at=src.reviewed_at,
                    effective_from=src.effective_from,
                    effective_to=src.effective_to,
                    approval_state=src.approval_state,
                    freshness_state=_compute_freshness(src.effective_to, current_day),
                )
            )
            source_lookup[src.id] = SchemeSourceReference(
                source_version_id=src.id,
                source_url=src.url,
                publisher=src.publisher,
                retrieved_at=src.retrieved_at,
            )

        if not source_details:
            raise ValueError("Scheme lacks verified non-expired official sources.")

        # Localized copy
        loc_raw = self._repo.get("scheme_localizations", f"{ver.id}__{active_locale}", context)
        fallback_loc_raw = self._repo.get("scheme_localizations", f"{ver.id}__en-IN", context)
        loc_doc = (
            SchemeLocalizationDoc.model_validate(loc_raw)
            if loc_raw is not None
            else (
                SchemeLocalizationDoc.model_validate(fallback_loc_raw)
                if fallback_loc_raw is not None
                else None
            )
        )
        if loc_doc is not None and loc_doc.reviewed_at is not None and (
            latest_review is None or loc_doc.reviewed_at > latest_review
        ):
            latest_review = loc_doc.reviewed_at

        localized_title = loc_doc.title if loc_doc else ver.official_name
        overview_summary = (
            loc_doc.summary
            if loc_doc
            else (
                ver.benefit.amount_description.get(active_locale)
                or ver.benefit.amount_description.get("en-IN")
                or ver.official_name
            )
        )
        eligibility_overview = loc_doc.eligibility_overview if loc_doc else ""
        important_notes = list(loc_doc.important_notes) if loc_doc else []

        # Criteria & Exclusions from typed rules
        criteria: list[EligibilityCriterionSummary] = []
        exclusions: list[EligibilityCriterionSummary] = []
        for r_raw in self._repo.query("eligibility_rules", context):
            try:
                rdoc = EligibilityRuleDoc.model_validate(r_raw)
            except Exception:
                continue
            if rdoc.is_synthetic or rdoc.scheme_version_id != ver.id:
                continue
            c_sub, e_sub = _extract_criteria_and_exclusions(rdoc.expression)
            criteria.extend(c_sub)
            exclusions.extend(e_sub)

        # Personalized assessment snapshot (only for WORKFLOW_READY)
        personalized: PersonalizedAssessmentSnapshot | None = None
        if ver.coverage_status == "WORKFLOW_READY":
            eval_res = self._evaluator.evaluate_session(
                session_doc=session_doc,
                context=context,
                scheme_ids=[scheme.id],
                today=current_day,
            )
            if eval_res.assessments:
                ass = eval_res.assessments[0]
                personalized = PersonalizedAssessmentSnapshot(
                    overall_status=ass.overall_status,
                    evaluation_id=ass.evaluation_id,
                    satisfied_conditions=ass.satisfied_conditions,
                    failed_conditions=ass.failed_conditions,
                    missing_facts=ass.missing_facts,
                    contradictory_fields=ass.contradictory_fields,
                    evaluated_at=ass.evaluated_at,
                )

        # Conditional Document Groups evaluated against confirmed facts only
        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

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

        doc_groups: list[ConditionalDocumentGroupDetail] = []
        for item in self._repo.query("document_groups", context):
            try:
                grp = DocumentGroupDoc.model_validate(item)
            except Exception:
                continue
            if grp.is_synthetic or grp.scheme_version_id != ver.id:
                continue

            cond_desc: str | None = None
            if grp.condition_expression is None:
                applicability = "required" if grp.is_mandatory else "conditional_unconfirmed"
            else:
                outcome = evaluate_expression(grp.condition_expression, snapshot, source_lookup)
                cond_c, _ = _extract_criteria_and_exclusions(grp.condition_expression)
                cond_desc = "; ".join(c.expected_summary for c in cond_c) or None
                if outcome.result == "PASS":
                    applicability = "applicable_confirmed"
                elif outcome.result == "FAIL":
                    applicability = "not_applicable"
                else:
                    applicability = "conditional_unconfirmed"

            members_detail: list[DocumentAlternativeMemberDetail] = []
            for mem in members_by_group.get(grp.id, []):
                dtype = doc_types.get(mem.document_type_id)
                members_detail.append(
                    DocumentAlternativeMemberDetail(
                        document_type_id=mem.document_type_id,
                        code=dtype.code if dtype else mem.document_type_id,
                        label=(
                            (dtype.labels.get(active_locale) or dtype.labels.get("en-IN"))
                            if dtype
                            else mem.document_type_id
                        ),
                        issuer=dtype.issuer if dtype else None,
                        validity_days=dtype.validity_days if dtype else None,
                        is_preferred=mem.is_preferred,
                        note=mem.notes.get(active_locale) or mem.notes.get("en-IN"),
                    )
                )
            members_detail.sort(key=lambda m: (0 if m.is_preferred else 1, m.document_type_id))

            doc_groups.append(
                ConditionalDocumentGroupDetail(
                    group_id=grp.id,
                    title=grp.title.get(active_locale) or grp.title.get("en-IN") or grp.id,
                    min_required=grp.min_required,
                    is_mandatory=grp.is_mandatory,
                    applicability=applicability,
                    condition_description=cond_desc,
                    source_version_id=grp.source_version_id,
                    availability_assumed=False,
                    members=members_detail,
                )
            )
        doc_groups.sort(key=lambda g: (0 if g.is_mandatory else 1, g.group_id))

        # Collect verified portal deep links from application_steps (read-only)
        portal_links: list[str] = []
        if ver.official_url:
            portal_links.append(ver.official_url)
        for item in self._repo.query("application_steps", context):
            try:
                step = ApplicationStepDoc.model_validate(item)
            except Exception:
                continue
            if (
                not step.is_synthetic
                and step.parent_type == "scheme_version"
                and step.parent_id == ver.id
                and step.official_deep_link
                and step.official_deep_link not in portal_links
            ):
                portal_links.append(step.official_deep_link)

        processing_timeline = (
            ver.processing_time_text.get(active_locale)
            or ver.processing_time_text.get("en-IN")
            or None
        )
        # Never fabricate official contact info when not present on verified schema
        official_contact_info: str | None = None

        freshness_status = _compute_freshness(ver.effective_to, current_day)
        aliases = list(
            ver.aliases.get(active_locale)
            or ver.aliases.get("en-IN")
            or []
        )

        return SchemeDetailsResponse(
            session_id=session_doc.id,
            locale=active_locale,
            scheme_id=scheme.id,
            scheme_version_id=ver.id,
            revision=ver.revision,
            primary_domain_id=scheme.primary_domain_id,
            official_name=ver.official_name,
            localized_title=localized_title,
            aliases=aliases,
            overview_summary=overview_summary,
            eligibility_overview=eligibility_overview,
            important_notes=important_notes,
            benefit_summary=ver.benefit,
            beneficiary_type=ver.beneficiary_type,
            jurisdiction=ver.jurisdiction,
            coverage_status=ver.coverage_status,  # type: ignore[arg-type]
            coverage_level=ver.coverage_level,
            criteria=criteria,
            exclusions=exclusions,
            personalized_assessment=personalized,
            document_groups=doc_groups,
            application_channel=ver.application_channel,
            official_url=ver.official_url,
            portal_deep_links=portal_links,
            effective_from=ver.effective_from,
            effective_to=ver.effective_to,
            application_deadline=ver.application_deadline,
            processing_timeline=processing_timeline,
            official_contact_info=official_contact_info,
            issuing_authority=ver.issuing_authority,
            published_at=ver.published_at,
            last_reviewed_at=latest_review,
            freshness_status=freshness_status,
            source_references=source_details,
            availability=SchemeFieldAvailability(
                has_amount_inr=ver.benefit.amount_inr is not None,
                has_application_deadline=ver.application_deadline is not None,
                has_processing_timeline=processing_timeline is not None,
                has_official_contact=official_contact_info is not None,
                has_document_requirements=len(doc_groups) > 0,
                has_important_notes=len(important_notes) > 0,
            ),
            spoken_explanation=_localized_spoken_summary(
                locale=active_locale,
                title=localized_title,
                summary=overview_summary,
                status=personalized.overall_status if personalized else None,
                deadline=ver.application_deadline,
            ),
            disclaimer=_DETAILS_DISCLAIMER,
        )
