"""Pre-submission readiness engine, self-reported submission confirmation, and follow-up timeline."""

from datetime import date, datetime, timedelta, timezone
import re
import secrets
from typing import Any

from app.config import Settings
from app.exceptions import DocumentNotFoundError, RepositoryAccessError
from app.repositories.base import (
    DocumentRepository,
    QueryFilter,
    QueryOptions,
    TransactionSession,
)
from app.schemas.application import (
    ApplicationReadinessResponse,
    ApplicationStatusResponse,
    FreshnessCheckStatus,
    ReadinessCategory,
    ReadinessIssue,
    StatusEventView,
    SubmissionChannelInstructions,
)
from app.schemas.catalogue import (
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.discovery import SchemeSourceReference
from app.schemas.enums import (
    ApplicationChannel,
    PlanStatus,
    StatusProvenance,
    SupportedLocale,
    TriStateResult,
)
from app.schemas.session import EvaluationDoc, PlanDoc, SessionDoc, StatusEventDoc
from app.security.boundary import AccessContext
from app.services.dependency_graph import DependencyResolutionService
from app.services.document_checks import DocumentReadinessService, mask_sensitive_text
from app.services.eligibility import EligibilityEvaluationService
from app.services.planner import ApplicationPlannerService, PlanRevisionConflictError

_READINESS_DISCLAIMER = (
    "JANSETU AI provides pre-submission readiness verification only. It never automatically submits "
    "applications, collects bank PINs/OTPs, guarantees government sanction, or fabricates tracking updates."
)
_FOLLOWUP_DISCLAIMER = (
    "Status entries marked CITIZEN-REPORTED reflect your own confirmation and have NOT been verified "
    "by an official government portal API. Government status verification requires an authorized integration."
)

_PAN_OR_LONG_NUM_RE = re.compile(r"\b\d{6,16}\b")


def mask_reference_number(raw: str | None) -> str | None:
    """Mask personal/application identifiers while retaining only non-sensitive suffix digits."""
    if raw is None:
        return None
    cleaned = mask_sensitive_text(raw.strip())
    if not cleaned:
        return None
    # Mask long digits inside reference codes while preserving last 4 characters safely
    def _mask_digits(match: re.Match[str]) -> str:
        val = match.group(0)
        return f"XXXX{val[-4:]}"

    cleaned = _PAN_OR_LONG_NUM_RE.sub(_mask_digits, cleaned)
    if len(cleaned) > 8 and not cleaned.startswith("XXXX"):
        cleaned = f"{cleaned[:3]}***{cleaned[-4:]}"
    return cleaned[:64]


def _provenance_label(provenance: StatusProvenance, locale: SupportedLocale) -> str:
    if provenance == "official_verified":
        return {
            "mr-IN": "अधिकृत पडताळलेले",
            "hi-IN": "आधिकारिक रूप से सत्यापित",
            "en-IN": "OFFICIAL VERIFIED",
            "bn-IN": "সরকারি যাচাইকৃত",
            "te-IN": "అధికారికంగా ధృవీకరించబడింది",
            "ta-IN": "அதிகாரப்பூர்வமாக சரிபார்க்கப்பட்டது",
            "gu-IN": "અધિકૃત રીતે ચકાસાયેલ",
        }[locale]
    if provenance == "system_derived":
        return {
            "mr-IN": "प्रणाली आधारित",
            "hi-IN": "सिस्टम व्युत्पन्न",
            "en-IN": "SYSTEM DERIVED",
            "bn-IN": "সিস্টেম নির্ধারিত",
            "te-IN": "సిస్టమ్ ఆధారిత",
            "ta-IN": "அமைப்பு அடிப்படையிலானது",
            "gu-IN": "સિસ્ટમ આધારિત",
        }[locale]
    return {
        "mr-IN": "नागरिकाने नोंदवलेले (स्वयं-घोषित)",
        "hi-IN": "नागरिक द्वारा रिपोर्ट किया गया (स्व-घोषित)",
        "en-IN": "CITIZEN-REPORTED (SELF-DECLARED)",
        "bn-IN": "নাগরিক-ঘোষিত (স্ব-প্রতিবেদিত)",
        "te-IN": "పౌరుడు నమోదు చేసినది (స్వీయ-ప్రకటిత)",
        "ta-IN": "குடிமகன் அறிவித்தது (சுய-அறிக்கை)",
        "gu-IN": "નાગરિક દ્વારા નોંધાયેલ (સ્વ-ઘોષિત)",
    }[locale]


def _localized_readiness_voice(
    *,
    locale: SupportedLocale,
    scheme_title: str | None,
    category: ReadinessCategory,
    issue_count: int,
) -> str:
    title = scheme_title or "Selected scheme"
    if category == "ready":
        return {
            "mr-IN": f"{title}: तुम्ही अर्ज सादर करण्यासाठी सज्ज आहात. पात्रता, कागदपत्रे व सर्व अनिवार्य कामे पूर्ण आहेत. कृपया अधिकृत पोर्टलवर अर्ज करून येथे नोंदवा.",
            "hi-IN": f"{title}: आप आवेदन जमा करने के लिए तैयार हैं। पात्रता, दस्तावेज़ और सभी अनिवार्य कार्य पूरे हैं। आधिकारिक पोर्टल पर आवेदन कर यहां पुष्टि करें।",
            "en-IN": f"{title}: You are ready to submit your application. Eligibility, document groups, and mandatory tasks are complete. Submit on the official portal and confirm below.",
            "bn-IN": f"{title}: আপনি আবেদন জমা দেওয়ার জন্য প্রস্তুত। যোগ্যতা, নথি ও সব বাধ্যতামূলক কাজ সম্পূর্ণ। সরকারি পোর্টালে জমা দিয়ে এখানে নিশ্চিত করুন।",
            "te-IN": f"{title}: మీరు దరఖాస్తు సమర్పించడానికి సిద్ధంగా ఉన్నారు. అర్హత, పత్రాలు మరియు తప్పనిసరి పనులు పూర్తయ్యాయి.",
            "ta-IN": f"{title}: விண்ணப்பத்தைச் சமர்ப்பிக்க நீங்கள் தயாராக உள்ளீர்கள். தகுதி, ஆவணங்கள் மற்றும் கட்டாயப் பணிகள் முடிந்தன.",
            "gu-IN": f"{title}: તમે અરજી સબમિટ કરવા માટે તૈયાર છો. પાત્રતા, દસ્તાવેજો અને ફરજિયાત કાર્યો પૂર્ણ છે.",
        }[locale]
    if category == "unable_to_assess":
        return {
            "mr-IN": f"{title}: सध्या सज्जता तपासणी पूर्ण होऊ शकत नाही ({issue_count} कारणे). कृपया योजना निवड किंवा स्रोत अद्ययावतपणा तपासा.",
            "hi-IN": f"{title}: अभी तैयारी की पूर्ण जांच नहीं की जा सकती ({issue_count} कारण)। कृपया योजना चयन या स्रोत वैधता जांचें।",
            "en-IN": f"{title}: Unable to complete readiness assessment ({issue_count} issue(s)). Check scheme selection, WORKFLOW_READY rules, or source freshness.",
            "bn-IN": f"{title}: এই মুহূর্তে প্রস্তুতি যাচাই সম্পন্ন করা যাচ্ছে না ({issue_count}টি কারণ)। প্রকল্প নির্বাচন বা সোর্স বৈধতা পরীক্ষা করুন।",
            "te-IN": f"{title}: ప్రస్తుతానికి సిద్ధత సమీక్ష పూర్తి చేయలేము ({issue_count} కారణాలు). పథకం ఎంపిక లేదా మూలం తాజాదనం తనిఖీ చేయండి.",
            "ta-IN": f"{title}: தற்போது தயார்நிலை மதிப்பாய்வை முடிக்க முடியவில்லை ({issue_count} காரணங்கள்). திட்டத் தேர்வு அல்லது ஆதாரப் புதுப்பிப்பைச் சரிபார்க்கவும்.",
            "gu-IN": f"{title}: હાલમાં તૈયારી સમીક્ષા પૂર્ણ થઈ શકતી નથી ({issue_count} કારણો). યોજના પસંદગી અથવા સ્ત્રોતની માન્યતા તપાસો.",
        }[locale]
    return {
        "mr-IN": f"{title}: अर्ज सादर करण्यापूर्वी {issue_count} सुधारणा आवश्यक आहेत. तुमची प्रगती न गमावता त्या पूर्ण करा.",
        "hi-IN": f"{title}: आवेदन से पहले {issue_count} सुधार आवश्यक हैं। अपनी प्रगति खोए बिना इन्हें पूरा करें।",
        "en-IN": f"{title}: Action is required on {issue_count} item(s) before submission. Fix them directly without losing progress.",
        "bn-IN": f"{title}: জমা দেওয়ার আগে {issue_count}টি বিষয়ে সংশোধন প্রয়োজন। আপনার অগ্রগতি না হারিয়েই সম্পূর্ণ করুন।",
        "te-IN": f"{title}: సమర్పణకు ముందు {issue_count} అంశాలలో చర్య అవసరం. మీ పురోగతి కోల్పోకుండా పూర్తి చేయండి.",
        "ta-IN": f"{title}: சமர்ப்பிக்கும் முன் {issue_count} விஷயங்களில் நடவடிக்கை தேவை. உங்கள் முன்னேற்றத்தை இழக்காமல் சரிசெய்யவும்.",
        "gu-IN": f"{title}: સબમિટ કરતાં પહેલાં {issue_count} બાબતોમાં સુધારો જરૂરી છે. તમારી પ્રગતિ ગુમાવ્યા વિના પૂર્ણ કરો.",
    }[locale]


def _localized_followup_voice(
    *,
    locale: SupportedLocale,
    scheme_title: str,
    status: PlanStatus,
    masked_ref: str | None,
    timeline: str | None,
) -> str:
    ref_labels: dict[SupportedLocale, str] = {
        "mr-IN": "संदर्भ क्रमांक",
        "hi-IN": "संदर्भ संख्या",
        "en-IN": "Reference",
        "bn-IN": "রেফারেন্স নম্বর",
        "te-IN": "రిఫరెన్స్ సంఖ్య",
        "ta-IN": "குறிப்பு எண்",
        "gu-IN": "સંદર્ભ નંબર",
    }
    ref_part = f" {ref_labels[locale]}: {masked_ref}." if masked_ref else ""
    time_part = f" {timeline}" if timeline else ""
    return {
        "mr-IN": f"{scheme_title}: सध्याची नोंदवलेली स्थिती {status}.{ref_part}{time_part} अधिकृत पोर्टलवर नियमित तपासा.",
        "hi-IN": f"{scheme_title}: वर्तमान रिपोर्ट की गई स्थिति {status}।{ref_part}{time_part} आधिकारिक पोर्टल पर नियमित जांच करें।",
        "en-IN": f"{scheme_title}: Recorded status is {status}.{ref_part}{time_part} Track updates directly on the official portal.",
        "bn-IN": f"{scheme_title}: নথিভুক্ত বর্তমান অবস্থা {status}।{ref_part}{time_part} সরকারি পোর্টালে নিয়মিত অবস্থা দেখুন।",
        "te-IN": f"{scheme_title}: నమోదైన ప్రస్తుత స్థితి {status}.{ref_part}{time_part} అధికారిక పోర్టల్‌లో తరచూ తనిఖీ చేయండి.",
        "ta-IN": f"{scheme_title}: பதிவுசெய்யப்பட்ட தற்போதைய நிலை {status}.{ref_part}{time_part} அதிகாரப்பூர்வ இணையதளத்தில் நிலைமையைச் சரிபார்க்கவும்.",
        "gu-IN": f"{scheme_title}: નોંધાયેલ વર્તમાન સ્થિતિ {status}.{ref_part}{time_part} અધિકૃત પોર્ટલ પર નિયમિત તપાસો.",
    }[locale]


class ApplicationReadinessService:
    """Computes pre-submission readiness, records confirmed submissions, and manages follow-up timelines."""

    def __init__(self, repository: DocumentRepository, settings: Settings | None = None) -> None:
        self._repo = repository
        self._settings = settings or Settings()
        self._doc_service = DocumentReadinessService(repository, self._settings)
        self._dep_service = DependencyResolutionService(repository, self._settings)
        self._elig_service = EligibilityEvaluationService(repository)
        self._planner_service = ApplicationPlannerService(repository, self._settings)

    def _get_localized_copy(
        self, *, ver: SchemeVersionDoc, locale: SupportedLocale, context: AccessContext
    ) -> tuple[str, list[str]]:
        loc_raw = self._repo.get("scheme_localizations", f"{ver.id}__{locale}", context)
        if loc_raw is None:
            loc_raw = self._repo.get("scheme_localizations", f"{ver.id}__en-IN", context)
        if loc_raw is not None:
            try:
                loc = SchemeLocalizationDoc.model_validate(loc_raw)
                return loc.title, list(loc.important_notes)
            except Exception:
                pass
        return ver.official_name, []

    def _extract_freshness_and_sources(
        self, *, ver: SchemeVersionDoc, current_day: date, context: AccessContext
    ) -> tuple[FreshnessCheckStatus, list[SchemeSourceReference]]:
        if ver.coverage_status in ("STALE", "ARCHIVED", "DRAFT") or not ver.is_immutable or ver.published_at is None:
            return "stale", []
        if (ver.effective_to and ver.effective_to < current_day) or (
            ver.effective_from and ver.effective_from > current_day
        ):
            return "expired", []

        refs: list[SchemeSourceReference] = []
        any_expiring_soon = False
        has_valid_expiry = False
        for sid in ver.source_version_ids:
            sraw = self._repo.get("source_versions", sid, context)
            if not sraw:
                continue
            src = SourceVersionDoc.model_validate(sraw)
            if src.is_synthetic or src.approval_state != "APPROVED":
                continue
            if src.effective_to is not None and src.effective_to < current_day:
                return "expired", []
            if src.effective_to is not None:
                has_valid_expiry = True
                if src.effective_to <= current_day + timedelta(days=30):
                    any_expiring_soon = True
            refs.append(
                SchemeSourceReference(
                    source_version_id=src.id,
                    source_url=src.url,
                    publisher=src.publisher,
                    retrieved_at=src.retrieved_at,
                )
            )
        if not refs:
            return "expired", []
        if any_expiring_soon or (
            ver.effective_to is not None and ver.effective_to <= current_day + timedelta(days=30)
        ):
            return "expiring_soon", refs
        if has_valid_expiry or ver.effective_to is not None:
            return "fresh", refs
        return "unverified_date", refs

    def _build_submission_instructions(
        self,
        *,
        ver: SchemeVersionDoc,
        notes: list[str],
        locale: SupportedLocale,
    ) -> SubmissionChannelInstructions:
        timeline = ver.processing_time_text.get(locale) or ver.processing_time_text.get("en-IN")
        deadline = ver.application_deadline.isoformat() if ver.application_deadline else None
        tracking_links = [ver.official_url] if ver.official_url else []
        grievance = [
            n
            for n in notes
            if any(
                kw in n.lower()
                for kw in ("helpline", "grievance", "support", "toll", "complaint", "तक्रार", "शिकायत", "हेल्पलाइन")
            )
        ]
        if not grievance and ver.official_url:
            grievance = [
                {
                    "mr-IN": f"अधिकृत तक्रार व मदत कक्ष: {ver.issuing_authority} ({ver.official_url})",
                    "hi-IN": f"आधिकारिक शिकायत एवं सहायता डेस्क: {ver.issuing_authority} ({ver.official_url})",
                    "en-IN": f"Official grievance & helpdesk via {ver.issuing_authority} ({ver.official_url})",
                    "bn-IN": f"সরকারি অভিযোগ ও সহায়তা কেন্দ্র: {ver.issuing_authority} ({ver.official_url})",
                    "te-IN": f"అధికారిక ఫిర్యాదు & సహాయ కేంద్రం: {ver.issuing_authority} ({ver.official_url})",
                    "ta-IN": f"அதிகாரப்பூர்வ குறைதீர்ப்பு மற்றும் உதவி மையம்: {ver.issuing_authority} ({ver.official_url})",
                    "gu-IN": f"અધિકૃત ફરિયાદ અને સહાય કેન્દ્ર: {ver.issuing_authority} ({ver.official_url})",
                }[locale]
            ]

        return SubmissionChannelInstructions(
            channel=ver.application_channel,
            issuing_authority=ver.issuing_authority,
            official_url=ver.official_url,
            application_deadline=deadline,
            processing_timeline_text=timeline,
            grievance_channels=grievance,
            official_tracking_links=tracking_links,
            submission_notes=notes[:4],
        )

    def get_readiness(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str | None = None,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> ApplicationReadinessResponse:
        """Compute consolidated pre-submission readiness category & corrective actions."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale
        issues: list[ReadinessIssue] = []

        target_scheme_id = scheme_id or session_doc.selected_scheme_id
        if not target_scheme_id and session_doc.active_plan_id:
            active_raw = self._repo.get("plans", session_doc.active_plan_id, context)
            if active_raw is not None:
                pdoc = PlanDoc.model_validate(active_raw)
                if pdoc.session_id == session_doc.id:
                    target_scheme_id = pdoc.scheme_id

        if not target_scheme_id:
            issues.append(
                ReadinessIssue(
                    issue_id="no_selected_scheme",
                    category="selection",
                    severity="blocker",
                    message={
                        "mr-IN": "अर्ज तपासणीसाठी प्रथम योजना निवडा.",
                        "hi-IN": "तैयारी समीक्षा के लिए पहले एक योजना चुनें।",
                        "en-IN": "Select a shortlisted scheme on Stage 3 (/schemes) to assess readiness.",
                        "bn-IN": "প্রস্তুতি পর্যালোচনার জন্য প্রথমে ধাপ ৩ (/schemes) থেকে একটি প্রকল্প বেছে নিন।",
                        "te-IN": "సిద్ధత సమీక్ష కోసం ముందుగా దశ 3 (/schemes) లో ఒక పథకాన్ని ఎంచుకోండి.",
                        "ta-IN": "தயார்நிலை மதிப்பாய்விற்கு முதலில் படி 3 (/schemes)-இல் ஒரு திட்டத்தைத் தேர்ந்தெடுக்கவும்.",
                        "gu-IN": "તૈયારી સમીક્ષા માટે પહેલાં તબક્કો 3 (/schemes) માંથી યોજના પસંદ કરો.",
                    }[active_locale],
                    recommended_route="/schemes",
                    recommended_action_label="Open Stage 3 (/schemes)",
                )
            )
            return ApplicationReadinessResponse(
                session_id=session_doc.id,
                locale=active_locale,
                readiness_category="unable_to_assess",
                reasons=[i.message for i in issues],
                issues=issues,
                can_record_submission=False,
                voice_summary_text=_localized_readiness_voice(
                    locale=active_locale,
                    scheme_title=None,
                    category="unable_to_assess",
                    issue_count=len(issues),
                ),
                disclaimer=_READINESS_DISCLAIMER,
            )

        # Verify session membership cleanly
        allowed = set(session_doc.candidate_scheme_ids)
        if session_doc.selected_scheme_id:
            allowed.add(session_doc.selected_scheme_id)
        if target_scheme_id not in allowed and not session_doc.active_plan_id:
            raise RepositoryAccessError(
                f"Scheme '{target_scheme_id}' is not associated with your active session."
            )

        sraw = self._repo.get("schemes", target_scheme_id, context)
        if not sraw:
            raise DocumentNotFoundError(f"Scheme '{target_scheme_id}' was not found.")
        scheme = SchemeDoc.model_validate(sraw)

        if scheme.is_synthetic or not scheme.active_version_id:
            issues.append(
                ReadinessIssue(
                    issue_id="invalid_scheme",
                    category="freshness",
                    severity="blocker",
                    message="Scheme lacks an active reviewed version or is synthetic.",
                    recommended_route="/schemes",
                    recommended_action_label="Open Stage 3 (/schemes)",
                )
            )
            return ApplicationReadinessResponse(
                session_id=session_doc.id,
                locale=active_locale,
                readiness_category="unable_to_assess",
                reasons=[i.message for i in issues],
                issues=issues,
                scheme_id=scheme.id,
                can_record_submission=False,
                voice_summary_text=_localized_readiness_voice(
                    locale=active_locale,
                    scheme_title=scheme.canonical_slug,
                    category="unable_to_assess",
                    issue_count=1,
                ),
                disclaimer=_READINESS_DISCLAIMER,
            )

        vraw = self._repo.get("scheme_versions", scheme.active_version_id, context)
        if not vraw:
            raise DocumentNotFoundError(f"SchemeVersion '{scheme.active_version_id}' not found.")
        ver = SchemeVersionDoc.model_validate(vraw)
        if ver.is_synthetic:
            raise ValueError("Synthetic scheme records cannot enter readiness review.")

        scheme_title, notes = self._get_localized_copy(
            ver=ver, locale=active_locale, context=context
        )
        freshness, source_refs = self._extract_freshness_and_sources(
            ver=ver, current_day=current_day, context=context
        )
        instructions = self._build_submission_instructions(
            ver=ver, notes=notes, locale=active_locale
        )

        # Check stale / expired / discovery-only version gates -> unable_to_assess
        if freshness in ("stale", "expired") or ver.coverage_status != "WORKFLOW_READY":
            reason_msg = (
                {
                    "mr-IN": f"योजना आवृत्ती '{ver.id}' सध्या '{freshness}' / '{ver.coverage_status}' स्थितीत आहे; अंतिम सज्जता तपासता येत नाही.",
                    "hi-IN": f"योजना संस्करण '{ver.id}' अभी '{freshness}' / '{ver.coverage_status}' स्थिति में है; पूर्ण जांच संभव नहीं है।",
                    "en-IN": f"Scheme version '{ver.id}' has freshness '{freshness}' and coverage '{ver.coverage_status}', so submission readiness cannot be assessed.",
                    "bn-IN": f"প্রকল্প সংস্করণ '{ver.id}' বর্তমানে '{freshness}' / '{ver.coverage_status}' অবস্থায় আছে; চূড়ান্ত যাচাই সম্ভব নয়।",
                    "te-IN": f"పథకం వెర్షన్ '{ver.id}' '{freshness}' / '{ver.coverage_status}' స్థితిలో ఉంది; సిద్ధత తనిఖీ సాధ్యం కాదు.",
                    "ta-IN": f"திட்டப் பதிப்பு '{ver.id}' '{freshness}' / '{ver.coverage_status}' நிலையில் உள்ளது; தயார்நிலையை மதிப்பிட முடியாது.",
                    "gu-IN": f"યોજના આવૃત્તિ '{ver.id}' હાલ '{freshness}' / '{ver.coverage_status}' સ્થિતિમાં છે; પૂર્ણ તપાસ શક્ય નથી.",
                }[active_locale]
            )
            issues.append(
                ReadinessIssue(
                    issue_id="stale_or_unverified_version",
                    category="freshness",
                    severity="blocker",
                    message=reason_msg,
                    recommended_route="/schemes",
                    recommended_action_label="Open Stage 3 (/schemes)",
                )
            )
            return ApplicationReadinessResponse(
                session_id=session_doc.id,
                locale=active_locale,
                readiness_category="unable_to_assess",
                reasons=[reason_msg],
                issues=issues,
                scheme_id=scheme.id,
                scheme_version_id=ver.id,
                scheme_title=scheme_title,
                source_freshness=freshness,
                source_references=source_refs,
                submission_instructions=instructions,
                can_record_submission=False,
                voice_summary_text=_localized_readiness_voice(
                    locale=active_locale,
                    scheme_title=scheme_title,
                    category="unable_to_assess",
                    issue_count=1,
                ),
                disclaimer=_READINESS_DISCLAIMER,
            )

        # 1. Eligibility check (refresh deterministically)
        latest_eval, _ = self._planner_service._resolve_latest_evaluation(
            session_doc=session_doc,
            scheme_id=scheme.id,
            scheme_version_id=ver.id,
            coverage_status=ver.coverage_status,
            context=context,
            current_day=current_day,
        )
        elig_status: TriStateResult | None = latest_eval.overall_result if latest_eval else None
        missing_fields = list(latest_eval.missing_fields) if latest_eval else []
        unmet_codes = (
            [d.reason_code for d in latest_eval.rule_details if d.result == "FAIL"]
            if latest_eval
            else []
        )

        if elig_status is None:
            issues.append(
                ReadinessIssue(
                    issue_id="missing_evaluation",
                    category="eligibility",
                    severity="blocker",
                    message={
                        "mr-IN": "पात्रता मूल्यांकन अद्याप पूर्ण झालेले नाही.",
                        "hi-IN": "पात्रता मूल्यांकन अभी पूर्ण नहीं हुआ है।",
                        "en-IN": "Eligibility rules have not been evaluated for this session yet.",
                        "bn-IN": "এই সেশনের যোগ্যতা মূল্যায়ন এখনও সম্পন্ন হয়নি।",
                        "te-IN": "ఈ సెషన్ కోసం అర్హత మూల్యాంకనం ఇంకా పూర్తి కాలేదు.",
                        "ta-IN": "இந்த அமர்விற்கான தகுதி மதிப்பீடு இன்னும் முடியவில்லை.",
                        "gu-IN": "આ સત્ર માટે પાત્રતા મૂલ્યાંકન હજી પૂર્ણ થયું નથી.",
                    }[active_locale],
                    recommended_route="/eligibility",
                    recommended_action_label="Open Stage 2 (/eligibility)",
                )
            )
        elif elig_status == "FAIL":
            unmet_txt = ", ".join(unmet_codes[:3])
            issues.append(
                ReadinessIssue(
                    issue_id="eligibility_fail",
                    category="eligibility",
                    severity="blocker",
                    message={
                        "mr-IN": f"पात्रता अटी अपूर्ण आहेत ({unmet_txt}).",
                        "hi-IN": f"पात्रता शर्तें अपूर्ण हैं ({unmet_txt})।",
                        "en-IN": f"Mandatory eligibility conditions are unmet ({unmet_txt}).",
                        "bn-IN": f"বাধ্যতামূলক যোগ্যতার শর্ত পূরণ হয়নি ({unmet_txt})।",
                        "te-IN": f"తప్పనిసరి అర్హత నిబంధనలు సరిపోలలేదు ({unmet_txt}).",
                        "ta-IN": f"கட்டாயத் தகுதி விதிகள் பொருந்தவில்லை ({unmet_txt}).",
                        "gu-IN": f"ફરજિયાત પાત્રતા શરતો પૂર્ણ નથી ({unmet_txt}).",
                    }[active_locale],
                    recommended_route="/eligibility",
                    recommended_action_label="Review Answers (/eligibility)",
                )
            )
        elif elig_status == "UNKNOWN":
            miss_txt = ", ".join(missing_fields[:3])
            issues.append(
                ReadinessIssue(
                    issue_id="eligibility_unknown",
                    category="eligibility",
                    severity="blocker",
                    message={
                        "mr-IN": f"पात्रता अद्याप अस्पष्ट आहे — प्रलंबित माहिती: {miss_txt}.",
                        "hi-IN": f"पात्रता अभी अधूरी है — शेष जानकारी: {miss_txt}।",
                        "en-IN": f"Eligibility clarification needed for: {miss_txt}.",
                        "bn-IN": f"যোগ্যতা নিশ্চিত করতে বাকি তথ্য দিন: {miss_txt}।",
                        "te-IN": f"అర్హత స్పష్టత కోసం మిగిలిన వివరాలు అవసరం: {miss_txt}.",
                        "ta-IN": f"தகுதித் தெளிவிற்குத் தேவையான தகவல்: {miss_txt}.",
                        "gu-IN": f"પાત્રતા સ્પષ્ટતા માટે બાકી વિગતો: {miss_txt}.",
                    }[active_locale],
                    recommended_route="/eligibility",
                    recommended_action_label="Answer Questions (/eligibility)",
                )
            )

        # 2. Document readiness & unresolved prerequisite graph
        doc_reqs = self._doc_service.get_requirements(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=active_locale,
            today=current_day,
        )
        dep_res = self._dep_service.resolve_dependencies(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=active_locale,
            today=current_day,
        )
        unres_prereqs = len([t for t in dep_res.tasks if not t.generated_during_application])

        if not doc_reqs.summary.overall_ready or doc_reqs.summary.missing_or_incomplete_groups > 0:
            issues.append(
                ReadinessIssue(
                    issue_id="documents_incomplete",
                    category="documents",
                    severity="blocker",
                    message={
                        "mr-IN": f"{doc_reqs.summary.missing_or_incomplete_groups} आवश्यक कागदपत्र गट अपूर्ण किंवा प्रलंबित आहेत.",
                        "hi-IN": f"{doc_reqs.summary.missing_or_incomplete_groups} आवश्यक दस्तावेज़ समूह अपूर्ण हैं।",
                        "en-IN": f"{doc_reqs.summary.missing_or_incomplete_groups} applicable document group(s) are missing, expired, or incomplete.",
                        "bn-IN": f"{doc_reqs.summary.missing_or_incomplete_groups}টি প্রযোজ্য নথিপত্র গ্রুপ অসম্পূর্ণ বা মেয়াদোত্তীর্ণ।",
                        "te-IN": f"{doc_reqs.summary.missing_or_incomplete_groups} అవసరమైన డాక్యుమెంట్ గ్రూపులు అసంపూర్ణంగా ఉన్నాయి.",
                        "ta-IN": f"{doc_reqs.summary.missing_or_incomplete_groups} தேவையான ஆவணக் குழுக்கள் நிலுவையில் உள்ளன.",
                        "gu-IN": f"{doc_reqs.summary.missing_or_incomplete_groups} જરૂરી દસ્તાવેજ જૂથો અપૂર્ણ અથવા બાકી છે.",
                    }[active_locale],
                    recommended_route="/documents",
                    recommended_action_label="Resolve Documents (/documents)",
                )
            )

        if unres_prereqs > 0:
            issues.append(
                ReadinessIssue(
                    issue_id="unresolved_prerequisites",
                    category="prerequisites",
                    severity="blocker",
                    message={
                        "mr-IN": f"अर्जापूर्वी {unres_prereqs} पूर्व-अट प्रमाणपत्र कामे बाकी आहेत.",
                        "hi-IN": f"आवेदन से पहले {unres_prereqs} पूर्व-आवश्यकता कार्य शेष हैं।",
                        "en-IN": f"{unres_prereqs} prerequisite document resolution step(s) must be completed before submission.",
                        "bn-IN": f"জমা দেওয়ার আগে {unres_prereqs}টি পূর্ব-শর্ত নথির ধাপ সম্পন্ন করতে হবে।",
                        "te-IN": f"సమర్పణకు ముందు {unres_prereqs} ముందస్తు పత్రాల దశలు పూర్తి చేయాలి.",
                        "ta-IN": f"சமர்ப்பிக்கும் முன் {unres_prereqs} முன்கூட்டிய ஆவணப் படிகள் முடிக்கப்பட வேண்டும்.",
                        "gu-IN": f"સબમિટ કરતાં પહેલાં {unres_prereqs} પૂર્વ-દસ્તાવેજ પગલાં પૂર્ણ કરવા જરૂરી છે.",
                    }[active_locale],
                    recommended_route="/documents",
                    recommended_action_label="Open Prerequisites (/documents)",
                )
            )

        # 3. Application preparation plan & mandatory tasks
        plan_res = self._planner_service.generate_plan(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=active_locale,
            today=current_day,
        )
        completed_titles = [
            t.localized_title
            for t in plan_res.tasks
            if t.status in ("COMPLETED_BY_USER", "SKIPPED")
        ]
        pending_titles = [
            t.localized_title
            for t in plan_res.tasks
            if t.is_mandatory and t.status not in ("COMPLETED_BY_USER", "SKIPPED")
        ]

        if plan_res.mandatory_completed < plan_res.mandatory_total:
            issues.append(
                ReadinessIssue(
                    issue_id="incomplete_mandatory_tasks",
                    category="tasks",
                    severity="blocker",
                    message={
                        "mr-IN": f"अर्ज मार्गदर्शनातील {plan_res.mandatory_total - plan_res.mandatory_completed} अनिवार्य कामे बाकी आहेत.",
                        "hi-IN": f"आवेदन रोडमैप के {plan_res.mandatory_total - plan_res.mandatory_completed} अनिवार्य कार्य शेष हैं।",
                        "en-IN": f"{plan_res.mandatory_total - plan_res.mandatory_completed} mandatory application task(s) remain unconfirmed.",
                        "bn-IN": f"আবেদন নির্দেশিকার {plan_res.mandatory_total - plan_res.mandatory_completed}টি বাধ্যতামূলক কাজ এখনও নিশ্চিত হয়নি।",
                        "te-IN": f"దరఖాస్తు మార్గదర్శకంలో {plan_res.mandatory_total - plan_res.mandatory_completed} తప్పనిసరి పనులు ఇంకా నిర్ధారించబడలేదు.",
                        "ta-IN": f"விண்ணப்ப வழிகாட்டியில் {plan_res.mandatory_total - plan_res.mandatory_completed} கட்டாயப் பணிகள் இன்னும் உறுதிப்படுத்தப்படவில்லை.",
                        "gu-IN": f"અરજી માર્ગદર્શિકાના {plan_res.mandatory_total - plan_res.mandatory_completed} ફરજિયાત કાર્યો હજી બાકી છે.",
                    }[active_locale],
                    recommended_route="/apply",
                    recommended_action_label="Complete Tasks (/apply)",
                )
            )

        if elig_status is None:
            category: ReadinessCategory = "unable_to_assess"
        elif issues:
            category = "action_required"
        else:
            category = "ready"

        reasons = [i.message for i in issues]
        if not reasons:
            reasons.append(
                {
                    "mr-IN": "पात्रता, कागदपत्रे, पूर्व-अटी आणि सर्व अनिवार्य कामे पूर्ण आहेत.",
                    "hi-IN": "पात्रता, दस्तावेज़, पूर्व-शर्तें और सभी अनिवार्य कार्य पूर्ण हैं।",
                    "en-IN": "Eligibility PASS, 100% applicable document groups ready, 0 unresolved prerequisites, and all mandatory preparation tasks confirmed.",
                    "bn-IN": "যোগ্যতা PASS, ১০০% প্রযোজ্য নথি প্রস্তুত, কোনো পূর্ব-শর্ত বাকি নেই এবং সব বাধ্যতামূলক কাজ নিশ্চিত হয়েছে।",
                    "te-IN": "అర్హత PASS, 100% అవసరమైన పత్రాలు సిద్ధం మరియు అన్ని తప్పనిసరి పనులు నిర్ధారించబడ్డాయి.",
                    "ta-IN": "தகுதி PASS, 100% தேவையான ஆவணங்கள் தயார் மற்றும் அனைத்து கட்டாயப் பணிகளும் உறுதிசெய்யப்பட்டன.",
                    "gu-IN": "પાત્રતા PASS, 100% જરૂરી દસ્તાવેજો તૈયાર અને બધા ફરજિયાત કાર્યોની પુષ્ટિ થઈ ગઈ છે.",
                }[active_locale]
            )

        return ApplicationReadinessResponse(
            session_id=session_doc.id,
            locale=active_locale,
            readiness_category=category,
            reasons=reasons,
            issues=issues,
            scheme_id=scheme.id,
            scheme_version_id=ver.id,
            scheme_title=scheme_title,
            source_freshness=freshness,
            source_references=source_refs,
            eligibility_status=elig_status,
            missing_eligibility_fields=missing_fields,
            unmet_reason_codes=unmet_codes,
            document_summary=doc_reqs.summary,
            document_groups=doc_reqs.groups,
            unresolved_prerequisite_count=unres_prereqs,
            plan_id=plan_res.plan.id,
            plan_revision=plan_res.plan.revision,
            plan_status=plan_res.plan.status,
            mandatory_tasks_completed=plan_res.mandatory_completed,
            mandatory_tasks_total=plan_res.mandatory_total,
            completed_task_titles=completed_titles,
            pending_or_blocked_task_titles=pending_titles,
            submission_instructions=instructions,
            can_record_submission=(category == "ready"),
            voice_summary_text=_localized_readiness_voice(
                locale=active_locale,
                scheme_title=scheme_title,
                category=category,
                issue_count=len(issues),
            ),
            disclaimer=_READINESS_DISCLAIMER,
        )

    def confirm_submission(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        explicit_confirmation: bool,
        expected_plan_revision: int | None = None,
        submission_channel: ApplicationChannel | None = None,
        submitted_at: datetime | None = None,
        reference_number: str | None = None,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> ApplicationStatusResponse:
        """Persist citizen-reported submission confirmation & status event atomically."""
        if not explicit_confirmation:
            raise ValueError(
                "explicit_confirmation=true is required; JANSETU AI never marks applications submitted automatically."
            )

        active_locale: SupportedLocale = locale or session_doc.locale
        readiness = self.get_readiness(
            session_doc=session_doc,
            context=context,
            locale=active_locale,
            today=today,
        )
        if readiness.readiness_category != "ready" or not readiness.plan_id:
            raise ValueError(
                f"Cannot record submission while readiness is '{readiness.readiness_category}': "
                + "; ".join(readiness.reasons[:2])
            )

        plan_id = readiness.plan_id
        masked_ref = mask_reference_number(reference_number)
        now = datetime.now(timezone.utc)
        rec_ts = submitted_at or now
        evt_id = f"evt_{secrets.token_hex(8)}"

        def _txn(tx: TransactionSession) -> None:
            p_raw = tx.get("plans", plan_id)
            if p_raw is None:
                raise DocumentNotFoundError(f"Plan '{plan_id}' was not found.")
            pdoc = PlanDoc.model_validate(p_raw)
            if pdoc.session_id != session_doc.id:
                raise RepositoryAccessError("Unauthorized: cross-session submission update forbidden.")
            if expected_plan_revision is not None and pdoc.revision != expected_plan_revision:
                raise PlanRevisionConflictError(
                    f"Plan revision conflict: expected {expected_plan_revision}, active revision is {pdoc.revision}."
                )

            next_plan = pdoc.model_copy(
                update={
                    "revision": pdoc.revision + 1,
                    "stage": "follow_up",
                    "status": "SUBMISSION_REPORTED",
                    "updated_at": now,
                }
            )
            tx.set("plans", next_plan.id, next_plan.model_dump(mode="json"), merge=False)
            tx.set(
                "sessions",
                session_doc.id,
                {
                    "active_stage": "follow_up",
                    "active_plan_id": next_plan.id,
                    "updated_at": now.isoformat(),
                },
                merge=True,
            )
            evt = StatusEventDoc(
                id=evt_id,
                plan_id=next_plan.id,
                session_id=session_doc.id,
                owner_id=session_doc.owner_id,
                event_type="SUBMISSION_REPORTED",
                status="SUBMISSION_REPORTED",
                provenance="user_reported",
                masked_reference=masked_ref,
                recorded_at=rec_ts,
            )
            tx.create("status_events", evt.id, evt.model_dump(mode="json"))

        self._repo.run_transaction(_txn, context)
        return self.get_status(
            session_doc=session_doc.model_copy(
                update={
                    "active_plan_id": plan_id,
                    "selected_scheme_id": readiness.scheme_id,
                    "selected_scheme_version_id": readiness.scheme_version_id,
                }
            ),
            context=context,
            locale=active_locale,
            today=today,
        )

    def get_status(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> ApplicationStatusResponse:
        """Load session-owned status timeline, masked references, grievance & tracking links."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale

        plan_raw: dict[str, Any] | None = None
        if session_doc.active_plan_id:
            plan_raw = self._repo.get("plans", session_doc.active_plan_id, context)
        if plan_raw is None:
            plans_for_sess = self._repo.query(
                "plans",
                context,
                QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
            )
            if plans_for_sess:
                plans_for_sess.sort(key=lambda p: str(p.get("updated_at", "")), reverse=True)
                plan_raw = plans_for_sess[0]

        if plan_raw is None:
            raise DocumentNotFoundError(
                "No submitted or active application plan found yet. Complete Stage 4 (/apply) and Stage 6 (/review) first."
            )

        pdoc = PlanDoc.model_validate(plan_raw)
        if pdoc.session_id != session_doc.id:
            raise RepositoryAccessError("Unauthorized: cross-session status access forbidden.")

        sraw = self._repo.get("schemes", pdoc.scheme_id, context)
        vraw = self._repo.get("scheme_versions", pdoc.scheme_version_id, context)
        if not sraw or not vraw:
            raise DocumentNotFoundError("Scheme version associated with this plan was not found.")
        ver = SchemeVersionDoc.model_validate(vraw)
        scheme_title, notes = self._get_localized_copy(
            ver=ver, locale=active_locale, context=context
        )
        _, source_refs = self._extract_freshness_and_sources(
            ver=ver, current_day=current_day, context=context
        )
        instructions = self._build_submission_instructions(
            ver=ver, notes=notes, locale=active_locale
        )

        raw_events = self._repo.query(
            "status_events",
            context,
            QueryOptions(filters=[QueryFilter(field="plan_id", op="==", value=pdoc.id)]),
        )
        valid_events: list[StatusEventDoc] = []
        for eraw in raw_events:
            try:
                ev = StatusEventDoc.model_validate(eraw)
                if ev.session_id == session_doc.id:
                    valid_events.append(ev)
            except Exception:
                continue
        valid_events.sort(key=lambda e: (e.recorded_at, e.id))

        event_views = [
            StatusEventView(
                id=ev.id,
                plan_id=ev.plan_id,
                session_id=ev.session_id,
                event_type=ev.event_type,
                status=ev.status,
                provenance=ev.provenance,
                provenance_label=_provenance_label(ev.provenance, active_locale),
                is_official_verified=(ev.provenance == "official_verified"),
                masked_reference=ev.masked_reference,
                scheme_id=pdoc.scheme_id,
                scheme_version_id=pdoc.scheme_version_id,
                recorded_at=ev.recorded_at,
            )
            for ev in valid_events
        ]

        submitted_ev = next(
            (e for e in reversed(valid_events) if e.event_type == "SUBMISSION_REPORTED"),
            None,
        )
        latest_with_ref = next(
            (e for e in reversed(valid_events) if e.masked_reference),
            None,
        )
        latest_ev = valid_events[-1] if valid_events else None

        follow_up_steps = [
            {
                "mr-IN": "तुमचा जतन केलेला अर्ज क्रमांक आणि पोचपावती (receipt) सुरक्षित ठेवा.",
                "hi-IN": "अपनी सहेजी गई आवेदन संख्या और रसीद सुरक्षित रखें।",
                "en-IN": "Keep your acknowledgement receipt and masked application reference safe.",
                "bn-IN": "আপনার সংরক্ষিত আবেদন নম্বর ও রসিদ নিরাপদে রাখুন।",
                "te-IN": "మీ దరఖాస్తు సంఖ్య మరియు రసీదును భద్రంగా ఉంచుకోండి.",
                "ta-IN": "உங்கள் விண்ணப்ப எண் மற்றும் ஒப்புகை ரசீதைப் பாதுகாப்பாக வைத்திருங்கள்.",
                "gu-IN": "તમારો સાચવેલો અરજી નંબર અને રસીદ સુરક્ષિત રાખો.",
            }[active_locale],
            {
                "mr-IN": "संबंधित अधिकृत पोर्टलवर नियमितपणे 'Application Status' तपासा; JANSETU सरकारी स्थितीची पडताळणी स्वतः करत नाही.",
                "hi-IN": "आधिकारिक पोर्टल पर नियमित 'Application Status' जांचें; JANSETU स्वयं सरकारी स्थिति सत्यापित नहीं करता।",
                "en-IN": "Check official portal status periodically; JANSETU AI never fabricates live government tracking updates.",
                "bn-IN": "সংশ্লিষ্ট সরকারি পোর্টালে নিয়মিত আবেদনের অবস্থা দেখুন; JANSETU নিজে সরকারি অবস্থা যাচাই করে না।",
                "te-IN": "అధికారిక పోర్టల్‌లో ఎప్పటికప్పుడు స్థితిని తనిఖీ చేయండి; JANSETU ప్రభుత్వ స్థితిని స్వయంగా ధృవీకరించదు.",
                "ta-IN": "அதிகாரப்பூர்வ இணையதளத்தில் விண்ணப்ப நிலையைச் சரிபார்க்கவும்; JANSETU அரசு நிலையைத் தானாகச் சரிபார்க்காது.",
                "gu-IN": "અધિકૃત પોર્ટલ પર નિયમિત અરજીની સ્થિતિ તપાસો; JANSETU સરકારી સ્થિતિની ચકાસણી કરતું નથી.",
            }[active_locale],
        ]
        if instructions.processing_timeline_text:
            follow_up_steps.append(
                {
                    "mr-IN": f"प्रकाशित प्रक्रिया कालावधी: {instructions.processing_timeline_text}.",
                    "hi-IN": f"प्रकाशित प्रसंस्करण समय: {instructions.processing_timeline_text}।",
                    "en-IN": f"Published processing timeline: {instructions.processing_timeline_text}.",
                    "bn-IN": f"প্রকাশিত প্রক্রিয়াকরণ সময়: {instructions.processing_timeline_text}।",
                    "te-IN": f"ప్రచురించబడిన ప్రాసెసింగ్ సమయం: {instructions.processing_timeline_text}.",
                    "ta-IN": f"வெளியிடப்பட்ட செயலாக்க காலம்: {instructions.processing_timeline_text}.",
                    "gu-IN": f"પ્રકાશિત પ્રક્રિયા સમયગાળો: {instructions.processing_timeline_text}.",
                }[active_locale]
            )

        masked_ref = latest_with_ref.masked_reference if latest_with_ref else None
        return ApplicationStatusResponse(
            session_id=session_doc.id,
            locale=active_locale,
            scheme_id=pdoc.scheme_id,
            scheme_version_id=pdoc.scheme_version_id,
            scheme_title=scheme_title,
            plan_id=pdoc.id,
            plan_revision=pdoc.revision,
            plan_status=pdoc.status,
            submitted_at=submitted_ev.recorded_at if submitted_ev else None,
            masked_reference=masked_ref,
            latest_provenance=latest_ev.provenance if latest_ev else None,
            events=event_views,
            follow_up_instructions=follow_up_steps,
            processing_timeline_text=instructions.processing_timeline_text,
            grievance_channels=instructions.grievance_channels,
            official_tracking_links=instructions.official_tracking_links,
            source_references=source_refs,
            voice_summary_text=_localized_followup_voice(
                locale=active_locale,
                scheme_title=scheme_title,
                status=pdoc.status,
                masked_ref=masked_ref,
                timeline=instructions.processing_timeline_text,
            ),
            disclaimer=_FOLLOWUP_DISCLAIMER,
        )

    def add_status_event(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        event_type: Any,
        status: PlanStatus,
        provenance: StatusProvenance,
        reference_number: str | None = None,
        recorded_at: datetime | None = None,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> ApplicationStatusResponse:
        """Append citizen-reported correction/outcome event or authorized official verification."""
        if provenance == "official_verified" and context.actor_role not in ("system", "admin"):
            raise RepositoryAccessError(
                "Unauthorized: official_verified status events require an authorized official integration."
            )

        status_resp = self.get_status(
            session_doc=session_doc,
            context=context,
            locale=locale or session_doc.locale,
            today=today,
        )
        plan_id = status_resp.plan_id
        masked_ref = mask_reference_number(reference_number)
        now = datetime.now(timezone.utc)
        rec_ts = recorded_at or now
        evt_id = f"evt_{secrets.token_hex(8)}"

        def _txn(tx: TransactionSession) -> None:
            p_raw = tx.get("plans", plan_id)
            if p_raw is None:
                raise DocumentNotFoundError(f"Plan '{plan_id}' was not found.")
            pdoc = PlanDoc.model_validate(p_raw)
            if pdoc.session_id != session_doc.id and context.actor_role == "citizen":
                raise RepositoryAccessError("Unauthorized: cross-session status write forbidden.")

            next_plan = pdoc.model_copy(
                update={
                    "revision": pdoc.revision + 1,
                    "status": status,
                    "updated_at": now,
                }
            )
            tx.set("plans", next_plan.id, next_plan.model_dump(mode="json"), merge=False)
            evt = StatusEventDoc(
                id=evt_id,
                plan_id=pdoc.id,
                session_id=session_doc.id,
                owner_id=session_doc.owner_id,
                event_type=event_type,
                status=status,
                provenance=provenance,
                masked_reference=masked_ref,
                recorded_at=rec_ts,
            )
            tx.create("status_events", evt.id, evt.model_dump(mode="json"))

        self._repo.run_transaction(_txn, context)
        return self.get_status(
            session_doc=session_doc,
            context=context,
            locale=locale or session_doc.locale,
            today=today,
        )
