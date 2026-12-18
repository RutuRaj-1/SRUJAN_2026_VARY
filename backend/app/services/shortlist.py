"""Personalized shortlist categorization, ranking, comparison metadata, and selection service."""

from datetime import date, datetime, timezone
import re
from typing import Any

from app.exceptions import DocumentNotFoundError
from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.schemas.catalogue import (
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.discovery import SchemeSourceReference
from app.schemas.documents import DocumentGroupDoc, DocumentGroupMemberDoc, DocumentTypeDoc
from app.schemas.eligibility import ConditionEvaluationDetail, MissingFactDetail, SkippedCandidateReason
from app.schemas.enums import SupportedLocale, TriStateResult
from app.schemas.session import EvaluationDoc, SessionDoc
from app.schemas.shortlist import (
    DocumentGroupSummaryItem,
    SchemeShortlistResponse,
    SelectSchemeResponse,
    ShortlistedSchemeItem,
    ShortlistGroupCounts,
)
from app.security.boundary import AccessContext
from app.services.eligibility import EligibilityEvaluationService, _build_confirmed_snapshot

_SHORTLIST_DISCLAIMER = (
    "Preliminary eligibility shortlists reflect only verified rule matches on confirmed facts and "
    "are never an official government approval. Missing information is never treated as rejection."
)
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _tokenize_text(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text) if len(t) >= 2}


def _localized_shortlist_voice_summary(
    *,
    locale: SupportedLocale,
    eligible_count: int,
    potential_count: int,
    unmet_count: int,
) -> str:
    return {
        "mr-IN": (
            f"तुमच्या पडताळलेल्या माहितीवर आधारित {eligible_count} प्राथमिक पात्र योजना, "
            f"{potential_count} अधिक माहिती आवश्यक असलेल्या संभाव्य योजना, आणि "
            f"{unmet_count} अटी पूर्ण न झालेल्या योजना आहेत. ही केवळ प्राथमिक तपासणी आहे."
        ),
        "hi-IN": (
            f"आपकी सत्यापित जानकारी के आधार पर {eligible_count} प्रारंभिक पात्र योजनाएं, "
            f"{potential_count} अतिरिक्त जानकारी वाली संभावित योजनाएं, और "
            f"{unmet_count} अपूर्ण मानदंड वाली योजनाएं मिली हैं। यह केवल प्रारंभिक जांच है।"
        ),
        "en-IN": (
            f"Based on your confirmed details, you have {eligible_count} preliminary eligible scheme(s), "
            f"{potential_count} potentially eligible scheme(s) needing more information, and "
            f"{unmet_count} scheme(s) with unmet criteria. This is a preliminary check, not approval."
        ),
        "bn-IN": (
            f"আপনার নিশ্চিত তথ্যের ভিত্তিতে {eligible_count}টি প্রাথমিক যোগ্য প্রকল্প, "
            f"{potential_count}টি আরও তথ্য প্রয়োজন এমন সম্ভাব্য প্রকল্প এবং "
            f"{unmet_count}টি শর্ত পূরণ না হওয়া প্রকল্প রয়েছে। এটি কেবল প্রাথমিক যাচাই।"
        ),
        "te-IN": (
            f"మీ నిర్ధారిత వివరాల ఆధారంగా {eligible_count} ప్రాథమిక అర్హత పథకాలు, "
            f"మరింత సమాచారం అవసరమైన {potential_count} సంభావ్య పథకాలు మరియు "
            f"నిబంధనలు సరిపోలని {unmet_count} పథకాలు ఉన్నాయి. ఇది ప్రాథమిక పరిశీలన మాత్రమే."
        ),
        "ta-IN": (
            f"உங்கள் உறுதிப்படுத்தப்பட்ட விவரங்களின் அடிப்படையில் {eligible_count} முதற்கட்ட தகுதித் திட்டங்கள், "
            f"கூடுதல் தகவல் தேவைப்படும் {potential_count} சாத்தியமான திட்டங்கள் மற்றும் "
            f"நிபந்தனைகள் பொருந்தாத {unmet_count} திட்டங்கள் உள்ளன. இது முதற்கட்ட சரிபார்ப்பு மட்டுமே."
        ),
        "gu-IN": (
            f"તમારી પુષ્ટિ થયેલી વિગતોના આધારે {eligible_count} પ્રાથમિક પાત્ર યોજનાઓ, "
            f"વધુ માહિતી જરૂરી હોય તેવી {potential_count} સંભવિત યોજનાઓ અને "
            f"શરતો પૂર્ણ ન થતી {unmet_count} યોજનાઓ છે. આ માત્ર પ્રાથમિક તપાસ છે."
        ),
    }[locale]


def _localized_selection_message(
    *,
    locale: SupportedLocale,
    title: str,
    overall_status: TriStateResult,
) -> str:
    if overall_status == "PASS":
        return {
            "mr-IN": f"'{title}' योजना निवडली आहे. अर्ज मार्गदर्शनासाठी पुढे जाऊ शकता.",
            "hi-IN": f"'{title}' योजना चुनी गई है। आप आवेदन मार्गदर्शन के लिए आगे बढ़ सकते हैं।",
            "en-IN": f"Selected '{title}'. You can proceed to application guidance.",
            "bn-IN": f"'{title}' প্রকল্প নির্বাচিত হয়েছে। আপনি আবেদন নির্দেশনার জন্য এগিয়ে যেতে পারেন।",
            "te-IN": f"'{title}' పథకం ఎంచుకోబడింది. మీరు దరఖాస్తు మార్గదర్శకత్వానికి ముందుకు వెళ్ళవచ్చు.",
            "ta-IN": f"'{title}' திட்டம் தேர்ந்தெடுக்கப்பட்டது. விண்ணப்ப வழிகாட்டுதலுக்குத் தொடரலாம்.",
            "gu-IN": f"'{title}' યોજના પસંદ કરી છે. તમે અરજી માર્ગદર્શન માટે આગળ વધી શકો છો.",
        }[locale]
    if overall_status == "UNKNOWN":
        return {
            "mr-IN": f"'{title}' योजनेसाठी अजून काही पात्रता माहिती बाकी आहे; कृपया टप्पा २ मध्ये प्रश्न पूर्ण करा.",
            "hi-IN": f"'{title}' योजना के लिए कुछ पात्रता जानकारी शेष है; कृपया चरण 2 में प्रश्न पूरे करें।",
            "en-IN": (
                f"Selected '{title}'. Some eligibility rules are still unresolved; "
                "complete the missing questions in Stage 2 before applying."
            ),
            "bn-IN": f"'{title}' প্রকল্পের কিছু যোগ্যতা তথ্য এখনও বাকি আছে; আবেদন করার আগে ধাপ ২ সম্পূর্ণ করুন।",
            "te-IN": f"'{title}' పథకానికి కొన్ని అర్హత వివరాలు మిగిలి ఉన్నాయి; దరఖాస్తు చేసే ముందు దశ 2 ప్రశ్నలు పూర్తి చేయండి.",
            "ta-IN": f"'{title}' திட்டத்திற்கான சில தகுதி விவரங்கள் நிலுவையில் உள்ளன; விண்ணப்பிப்பதற்கு முன் படி 2-ஐ முடிக்கவும்.",
            "gu-IN": f"'{title}' યોજના માટે કેટલીક પાત્રતા માહિતી બાકી છે; અરજી કરતાં પહેલાં તબક્કો 2 પૂર્ણ કરો.",
        }[locale]
    return {
        "mr-IN": f"'{title}' योजनेच्या अटी सध्याच्या माहितीनुसार पूर्ण होत नाहीत. तुम्ही टप्पा २ मध्ये उत्तरे तपासू शकता.",
        "hi-IN": f"'{title}' योजना की शर्तें वर्तमान जानकारी के अनुसार पूरी नहीं होतीं। आप चरण 2 में उत्तर जांच सकते हैं।",
        "en-IN": (
            f"Selected '{title}'. Confirmed facts currently fail mandatory criteria; "
            "review or correct your answers in Stage 2 if needed."
        ),
        "bn-IN": f"'{title}' প্রকল্পের বাধ্যতামূলক শর্ত বর্তমান তথ্যে পূরণ হয়নি; প্রয়োজনে ধাপ ২-এ উত্তর সংশোধন করুন।",
        "te-IN": f"'{title}' పథకం తప్పనిసరి నిబంధనలు ప్రస్తుత వివరాలతో సరిపోలడం లేదు; అవసరమైతే దశ 2లో సవరించండి.",
        "ta-IN": f"'{title}' திட்டத்தின் கட்டாய நிபந்தனைகள் தற்போதைய விவரங்களுடன் பொருந்தவில்லை; தேவைப்பட்டால் படி 2-இல் திருத்தவும்.",
        "gu-IN": f"'{title}' યોજનાની ફરજિયાત શરતો હાલની વિગતો મુજબ પૂર્ણ થતી નથી; જરૂર હોય તો તબક્કો 2માં જવાબ સુધારો.",
    }[locale]


class SchemeShortlistService:
    """Builds categorized, ranked, and verified shortlists from Firestore evaluations."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository
        self._evaluator = EligibilityEvaluationService(repository)

    def _load_catalogue_maps(
        self, context: AccessContext
    ) -> tuple[
        dict[str, SourceVersionDoc],
        dict[str, SchemeDoc],
        dict[str, SchemeVersionDoc],
        dict[str, dict[SupportedLocale, SchemeLocalizationDoc]],
        dict[str, list[DocumentGroupDoc]],
        dict[str, list[DocumentGroupMemberDoc]],
        dict[str, DocumentTypeDoc],
    ]:
        approved_sources: dict[str, SourceVersionDoc] = {}
        for item in self._repo.query("source_versions", context):
            try:
                src = SourceVersionDoc.model_validate(item)
            except Exception:
                continue
            if not src.is_synthetic and src.approval_state == "APPROVED":
                approved_sources[src.id] = src

        schemes_by_id: dict[str, SchemeDoc] = {}
        for item in self._repo.query("schemes", context):
            try:
                sch = SchemeDoc.model_validate(item)
            except Exception:
                continue
            schemes_by_id[sch.id] = sch

        versions_by_id: dict[str, SchemeVersionDoc] = {}
        for item in self._repo.query("scheme_versions", context):
            try:
                ver = SchemeVersionDoc.model_validate(item)
            except Exception:
                continue
            versions_by_id[ver.id] = ver

        locs_by_sv: dict[str, dict[SupportedLocale, SchemeLocalizationDoc]] = {}
        for item in self._repo.query("scheme_localizations", context):
            try:
                loc = SchemeLocalizationDoc.model_validate(item)
            except Exception:
                continue
            if not loc.is_synthetic:
                locs_by_sv.setdefault(loc.scheme_version_id, {})[loc.locale] = loc

        groups_by_sv: dict[str, list[DocumentGroupDoc]] = {}
        for item in self._repo.query("document_groups", context):
            try:
                grp = DocumentGroupDoc.model_validate(item)
            except Exception:
                continue
            if not grp.is_synthetic:
                groups_by_sv.setdefault(grp.scheme_version_id, []).append(grp)

        members_by_group: dict[str, list[DocumentGroupMemberDoc]] = {}
        for item in self._repo.query("document_group_members", context):
            try:
                mem = DocumentGroupMemberDoc.model_validate(item)
            except Exception:
                continue
            if not mem.is_synthetic:
                members_by_group.setdefault(mem.group_id, []).append(mem)

        doc_types: dict[str, DocumentTypeDoc] = {}
        for item in self._repo.query("document_types", context):
            try:
                dtype = DocumentTypeDoc.model_validate(item)
            except Exception:
                continue
            if not dtype.is_synthetic:
                doc_types[dtype.id] = dtype

        return (
            approved_sources,
            schemes_by_id,
            versions_by_id,
            locs_by_sv,
            groups_by_sv,
            members_by_group,
            doc_types,
        )

    def _compute_relevance_score(
        self,
        *,
        session_doc: SessionDoc,
        scheme: SchemeDoc,
        ver: SchemeVersionDoc,
        loc_map: dict[SupportedLocale, SchemeLocalizationDoc],
        satisfied_count: int,
        missing_count: int,
        overall_status: TriStateResult,
    ) -> float:
        score = 1.0
        if session_doc.confirmed_domain_id and scheme.primary_domain_id == session_doc.confirmed_domain_id:
            score += 4.0

        if session_doc.confirmed_state_code:
            if ver.jurisdiction.level == "state" and session_doc.confirmed_state_code in ver.jurisdiction.state_codes:
                score += 3.0
            elif ver.jurisdiction.level == "central":
                score += 1.5
        elif ver.jurisdiction.level == "central":
            score += 1.5
        else:
            score += 0.5

        if session_doc.confirmed_need_query:
            query_tokens = _tokenize_text(session_doc.confirmed_need_query)
            searchable = " ".join(
                [ver.official_name, scheme.canonical_slug.replace("_", " "), *scheme.secondary_tags]
                + [loc.title for loc in loc_map.values()]
                + [loc.summary for loc in loc_map.values()]
            )
            hits = len(query_tokens & _tokenize_text(searchable))
            score += min(4.0, hits * 1.0)

        if overall_status == "PASS":
            score += 2.0 + min(2.0, satisfied_count * 0.25)
        elif overall_status == "UNKNOWN":
            score += max(0.0, 1.5 - missing_count * 0.2) + min(1.5, satisfied_count * 0.2)

        if ver.coverage_status == "WORKFLOW_READY":
            score += 0.5
        if ver.benefit.amount_inr is not None:
            score += 0.25

        return round(score, 2)

    def get_shortlist(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> SchemeShortlistResponse:
        """Retrieve valid evaluations (refreshing if outdated), categorize, and rank schemes."""
        now = datetime.now(timezone.utc)
        current_day = today or now.date()
        active_locale: SupportedLocale = locale or session_doc.locale

        (
            approved_sources,
            schemes_by_id,
            versions_by_id,
            locs_by_sv,
            groups_by_sv,
            members_by_group,
            doc_types,
        ) = self._load_catalogue_maps(context)

        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

        existing_evals_raw = self._repo.query(
            "evaluations",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )

        valid_evals_by_scheme: dict[str, EvaluationDoc] = {}
        invalidated_ids: list[str] = []
        refreshed_due_to_stale = False

        for raw_ev in existing_evals_raw:
            try:
                ev = EvaluationDoc.model_validate(raw_ev)
            except Exception:
                continue
            if not ev.is_valid:
                continue

            scheme = schemes_by_id.get(ev.scheme_id)
            active_ver = (
                versions_by_id.get(scheme.active_version_id)
                if scheme and scheme.active_version_id
                else None
            )
            inv_reason: str | None = None
            if ev.facts_fingerprint != snapshot.facts_fingerprint:
                inv_reason = "facts_changed"
            elif scheme is None or scheme.is_synthetic or scheme.active_version_id != ev.scheme_version_id:
                inv_reason = "scheme_version_changed"
            elif (
                active_ver is None
                or active_ver.is_synthetic
                or active_ver.coverage_status != "WORKFLOW_READY"
                or not active_ver.is_immutable
                or active_ver.published_at is None
                or (active_ver.effective_to is not None and active_ver.effective_to < current_day)
            ):
                inv_reason = "scheme_stale_or_unpublished"

            if inv_reason is not None:
                self._repo.update(
                    "evaluations",
                    ev.id,
                    {
                        "is_valid": False,
                        "invalidated_reason": inv_reason,
                        "invalidated_at": now.isoformat(),
                    },
                    context,
                )
                invalidated_ids.append(ev.id)
                refreshed_due_to_stale = True
            else:
                prev = valid_evals_by_scheme.get(ev.scheme_id)
                if prev is None or ev.evaluated_at > prev.evaluated_at:
                    valid_evals_by_scheme[ev.scheme_id] = ev

        # Ensure all candidate schemes either have a valid up-to-date evaluation OR are freshly checked/skipped
        candidate_ids = list(session_doc.candidate_scheme_ids)
        if not candidate_ids and session_doc.selected_scheme_id:
            candidate_ids = [session_doc.selected_scheme_id]

        target_ids = list(dict.fromkeys([*candidate_ids, *valid_evals_by_scheme.keys()]))
        skipped_candidates: list[SkippedCandidateReason] = []
        eval_details_by_scheme: dict[
            str,
            tuple[
                list[ConditionEvaluationDetail],
                list[ConditionEvaluationDetail],
                list[MissingFactDetail],
            ],
        ] = {}

        if target_ids:
            eval_res = self._evaluator.evaluate_session(
                session_doc=session_doc,
                context=context,
                scheme_ids=target_ids,
                today=current_day,
            )
            skipped_candidates = list(eval_res.skipped_candidates)
            valid_evals_by_scheme.clear()
            for item_a in eval_res.assessments:
                eval_details_by_scheme[item_a.scheme_id] = (
                    item_a.satisfied_conditions,
                    item_a.failed_conditions,
                    item_a.missing_facts,
                )
                ev_raw = self._repo.get("evaluations", item_a.evaluation_id, context)
                if ev_raw is not None:
                    valid_evals_by_scheme[item_a.scheme_id] = EvaluationDoc.model_validate(ev_raw)

        eligible: list[ShortlistedSchemeItem] = []
        potentially_eligible: list[ShortlistedSchemeItem] = []
        unmet: list[ShortlistedSchemeItem] = []

        for sid, ev in valid_evals_by_scheme.items():
            scheme = schemes_by_id.get(sid)
            if scheme is None or scheme.is_synthetic:
                continue
            ver = versions_by_id.get(ev.scheme_version_id)
            if ver is None or ver.is_synthetic or ver.coverage_status not in (
                "WORKFLOW_READY",
                "REVIEWED_DISCOVERY",
            ):
                continue

            source_refs: list[SchemeSourceReference] = []
            for src_id in ver.source_version_ids:
                src = approved_sources.get(src_id)
                if src is not None and (src.effective_to is None or src.effective_to >= current_day):
                    source_refs.append(
                        SchemeSourceReference(
                            source_version_id=src.id,
                            source_url=src.url,
                            publisher=src.publisher,
                            retrieved_at=src.retrieved_at,
                        )
                    )
            if not source_refs:
                continue

            loc_map = locs_by_sv.get(ver.id, {})
            selected_loc = loc_map.get(active_locale) or loc_map.get("en-IN")
            localized_title = selected_loc.title if selected_loc else ver.official_name
            localized_summary = (
                selected_loc.summary
                if selected_loc
                else (
                    ver.benefit.amount_description.get(active_locale)
                    or ver.benefit.amount_description.get("en-IN")
                    or ver.official_name
                )
            )
            eligibility_overview = (
                selected_loc.eligibility_overview if selected_loc else ""
            )

            doc_summaries: list[DocumentGroupSummaryItem] = []
            for grp in groups_by_sv.get(ver.id, []):
                grp_title = grp.title.get(active_locale) or grp.title.get("en-IN") or grp.id
                doc_labels: list[str] = []
                for mem in members_by_group.get(grp.id, []):
                    dtype = doc_types.get(mem.document_type_id)
                    if dtype is not None:
                        doc_labels.append(
                            dtype.labels.get(active_locale)
                            or dtype.labels.get("en-IN")
                            or dtype.code
                        )
                    else:
                        doc_labels.append(mem.document_type_id)
                doc_summaries.append(
                    DocumentGroupSummaryItem(
                        group_id=grp.id,
                        title=grp_title,
                        min_required=grp.min_required,
                        is_mandatory=grp.is_mandatory,
                        document_labels=doc_labels,
                    )
                )

            sat, fail, miss = eval_details_by_scheme.get(sid, ([], [], []))
            rel_score = self._compute_relevance_score(
                session_doc=session_doc,
                scheme=scheme,
                ver=ver,
                loc_map=loc_map,
                satisfied_count=len(sat),
                missing_count=len(miss),
                overall_status=ev.overall_result,
            )

            item = ShortlistedSchemeItem(
                evaluation_id=ev.id,
                scheme_id=scheme.id,
                scheme_version_id=ver.id,
                revision=ver.revision,
                primary_domain_id=scheme.primary_domain_id,
                official_name=ver.official_name,
                localized_title=localized_title,
                localized_summary=localized_summary,
                eligibility_overview=eligibility_overview,
                beneficiary_type=ver.beneficiary_type,
                jurisdiction=ver.jurisdiction,
                application_channel=ver.application_channel,
                coverage_status=ver.coverage_status,  # type: ignore[arg-type]
                coverage_level=ver.coverage_level,
                official_url=ver.official_url,
                benefit_summary=ver.benefit,
                overall_status=ev.overall_result,
                relevance_score=rel_score,
                satisfied_conditions=sat,
                failed_conditions=fail,
                missing_facts=miss,
                contradictory_fields=ev.contradictory_fields,
                reason_codes=[rd.reason_code for rd in ev.rule_details],
                source_references=source_refs,
                document_requirements=doc_summaries,
                evaluated_at=ev.evaluated_at,
            )

            if ev.overall_result == "PASS":
                eligible.append(item)
            elif ev.overall_result == "UNKNOWN":
                potentially_eligible.append(item)
            else:
                unmet.append(item)

        rank_key = lambda x: (
            -x.relevance_score,
            len(x.missing_facts),
            len(x.failed_conditions),
            x.scheme_id,
        )
        eligible.sort(key=rank_key)
        potentially_eligible.sort(key=rank_key)
        unmet.sort(key=rank_key)

        total_count = len(eligible) + len(potentially_eligible) + len(unmet)
        return SchemeShortlistResponse(
            session_id=session_doc.id,
            locale=active_locale,
            eligible=eligible,
            potentially_eligible=potentially_eligible,
            unmet=unmet,
            skipped_candidates=skipped_candidates,
            counts=ShortlistGroupCounts(
                eligible=len(eligible),
                potentially_eligible=len(potentially_eligible),
                unmet=len(unmet),
                total=total_count,
            ),
            selected_scheme_id=session_doc.selected_scheme_id,
            selected_scheme_version_id=session_doc.selected_scheme_version_id,
            invalidated_evaluation_ids=invalidated_ids,
            refreshed_due_to_stale=refreshed_due_to_stale,
            voice_summary_text=_localized_shortlist_voice_summary(
                locale=active_locale,
                eligible_count=len(eligible),
                potential_count=len(potentially_eligible),
                unmet_count=len(unmet),
            ),
            disclaimer=_SHORTLIST_DISCLAIMER,
        )

    def select_scheme(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str,
        scheme_version_id: str | None = None,
        today: date | None = None,
    ) -> SelectSchemeResponse:
        """Validate publication/version gates, persist selection in Firestore, and compute route."""
        now = datetime.now(timezone.utc)
        current_day = today or now.date()

        scheme_raw = self._repo.get("schemes", scheme_id, context)
        if scheme_raw is None:
            raise DocumentNotFoundError(f"Scheme '{scheme_id}' was not found.")
        scheme = SchemeDoc.model_validate(scheme_raw)
        if scheme.is_synthetic:
            raise ValueError("Synthetic schemes cannot be selected.")
        if not scheme.active_version_id:
            raise ValueError(f"Scheme '{scheme_id}' has no active published version.")
        if scheme_version_id is not None and scheme_version_id != scheme.active_version_id:
            raise ValueError(
                f"Version '{scheme_version_id}' is outdated; active version is '{scheme.active_version_id}'."
            )

        ver_raw = self._repo.get("scheme_versions", scheme.active_version_id, context)
        if ver_raw is None:
            raise DocumentNotFoundError(
                f"Active scheme version '{scheme.active_version_id}' was not found."
            )
        ver = SchemeVersionDoc.model_validate(ver_raw)
        if ver.is_synthetic or ver.coverage_status not in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
            raise ValueError(
                f"Scheme version '{ver.id}' has status '{ver.coverage_status}' and cannot be selected."
            )
        if not ver.is_immutable or ver.published_at is None:
            raise ValueError(f"Scheme version '{ver.id}' is not officially published.")
        if (ver.effective_to is not None and ver.effective_to < current_day) or (
            ver.effective_from is not None and ver.effective_from > current_day
        ):
            raise ValueError(f"Scheme version '{ver.id}' is outside its verified effective dates.")

        # Re-check approved non-expired source
        approved_found = False
        for src_id in ver.source_version_ids:
            src_raw = self._repo.get("source_versions", src_id, context)
            if src_raw is None:
                continue
            src = SourceVersionDoc.model_validate(src_raw)
            if (
                not src.is_synthetic
                and src.approval_state == "APPROVED"
                and (src.effective_to is None or src.effective_to >= current_day)
            ):
                approved_found = True
                break
        if not approved_found:
            raise ValueError("Scheme lacks a verified non-expired official source.")

        # Verify current deterministic evaluation on this session & active version
        overall_status: TriStateResult = "UNKNOWN"
        if ver.coverage_status == "WORKFLOW_READY":
            eval_res = self._evaluator.evaluate_session(
                session_doc=session_doc,
                context=context,
                scheme_ids=[scheme.id],
                today=current_day,
            )
            if eval_res.assessments:
                overall_status = eval_res.assessments[0].overall_status

        # Persist selection + updated candidate list cleanly on SessionDoc
        updated_candidates = list(session_doc.candidate_scheme_ids)
        if scheme.id not in updated_candidates and len(updated_candidates) < 10:
            updated_candidates.append(scheme.id)
        updated_versions = list(session_doc.candidate_scheme_version_ids)
        if ver.id not in updated_versions and len(updated_versions) < 10:
            updated_versions.append(ver.id)

        self._repo.update(
            "sessions",
            session_doc.id,
            {
                "selected_scheme_id": scheme.id,
                "selected_scheme_version_id": ver.id,
                "candidate_scheme_ids": updated_candidates,
                "candidate_scheme_version_ids": updated_versions,
                "updated_at": now.isoformat(),
            },
            context,
        )

        can_apply = overall_status == "PASS" and ver.coverage_status == "WORKFLOW_READY"
        needs_clarification = overall_status == "UNKNOWN"
        next_route: Any = (
            "/apply"
            if can_apply
            else ("/eligibility" if needs_clarification else "/schemes")
        )

        loc_raw = self._repo.get(
            "scheme_localizations", f"{ver.id}__{session_doc.locale}", context
        )
        title = (
            SchemeLocalizationDoc.model_validate(loc_raw).title
            if loc_raw is not None
            else ver.official_name
        )

        return SelectSchemeResponse(
            session_id=session_doc.id,
            selected_scheme_id=scheme.id,
            selected_scheme_version_id=ver.id,
            overall_status=overall_status,
            can_proceed_to_apply=can_apply,
            requires_eligibility_clarification=needs_clarification,
            next_recommended_route=next_route,
            message=_localized_selection_message(
                locale=session_doc.locale,
                title=title,
                overall_status=overall_status,
            ),
            disclaimer=_SHORTLIST_DISCLAIMER,
        )
