"""Review-gated Firestore scheme retrieval and multilingual contextual ranking."""

from datetime import date
import re
from typing import Any

from app.repositories.base import DocumentRepository
from app.schemas.catalogue import (
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.discovery import (
    DiscoveryCandidateItem,
    DiscoverySearchResponse,
    ExtractedIntent,
    SchemeSourceReference,
)
from app.schemas.enums import DomainSlug, SupportedLocale
from app.security.boundary import AccessContext

_TOKEN_SPLIT_RE = re.compile(r"[\s,.;:!?/()\-_]+")


def _localize_domain(domain: DomainSlug, locale: SupportedLocale) -> str:
    labels: dict[SupportedLocale, dict[DomainSlug, str]] = {
        "mr-IN": {
            "social_welfare": "सामाजिक कल्याण",
            "energy_ev": "ऊर्जा व इलेक्ट्रिक वाहने",
            "finance_banking": "वित्त व बँकिंग",
            "education": "शिक्षण व शिष्यवृत्ती",
            "women_empowerment": "महिला सक्षमीकरण",
        },
        "hi-IN": {
            "social_welfare": "सामाजिक कल्याण",
            "energy_ev": "ऊर्जा एवं ईवी",
            "finance_banking": "वित्त एवं बैंकिंग",
            "education": "शिक्षा एवं छात्रवृत्ति",
            "women_empowerment": "महिला सशक्तिकरण",
        },
        "en-IN": {
            "social_welfare": "Social Welfare",
            "energy_ev": "Energy & EV",
            "finance_banking": "Finance & Banking",
            "education": "Education",
            "women_empowerment": "Women Empowerment",
        },
        "bn-IN": {
            "social_welfare": "সামাজিক কল্যাণ",
            "energy_ev": "শক্তি ও বৈদ্যুতিক যান",
            "finance_banking": "অর্থ ও ব্যাংকিং",
            "education": "শিক্ষা ও বৃত্তি",
            "women_empowerment": "নারী ক্ষমতায়ন",
        },
        "te-IN": {
            "social_welfare": "సామాజిక సంక్షేమం",
            "energy_ev": "శక్తి & ఎలక్ట్రిక్ వాహనాలు",
            "finance_banking": "ఆర్థిక & బ్యాంకింగ్",
            "education": "విద్య & స్కాలర్‌షిప్‌లు",
            "women_empowerment": "మహిళా సాధికారత",
        },
        "ta-IN": {
            "social_welfare": "சமூக நலன்",
            "energy_ev": "எரிசக்தி & மின்சார வாகனம்",
            "finance_banking": "நிதி & வங்கி",
            "education": "கல்வி & உதவித்தொகை",
            "women_empowerment": "மகளிர் மேம்பாடு",
        },
        "gu-IN": {
            "social_welfare": "સામાજિક કલ્યાણ",
            "energy_ev": "ઊર્જા અને ઇ-વાહન",
            "finance_banking": "નાણાં અને બેંકિંગ",
            "education": "શિક્ષણ અને શિષ્યવૃત્તિ",
            "women_empowerment": "મહિલા સશક્તિકરણ",
        },
    }
    return labels[locale][domain]


def _localized_notice(kind: str, locale: SupportedLocale) -> str:
    messages: dict[str, dict[SupportedLocale, str]] = {
        "empty_catalogue": {
            "mr-IN": "सध्या कोणतीही परीक्षक-मंजूर (Reviewed) योजना प्रकाशित झालेली नाही. केवळ तपासलेल्या योजनाच येथे दाखवल्या जातात.",
            "hi-IN": "अभी कोई भी समीक्षक-स्वीकृत (Reviewed) योजना प्रकाशित नहीं हुई है। केवल सत्यापित योजनाएं ही दिखाई जाती हैं।",
            "en-IN": "No human-reviewed schemes are published in the catalogue yet. Unreviewed DRAFT schemes are excluded.",
            "bn-IN": "এখনও কোনো পর্যালোচনা-অনুমোদিত (Reviewed) প্রকল্প প্রকাশিত হয়নি। কেবল যাচাইকৃত প্রকল্পই এখানে দেখানো হয়।",
            "te-IN": "ఇంకా సమీక్షించబడిన (Reviewed) పథకాలు ఏవీ ప్రచురించబడలేదు. ధృవీకరించబడిన పథకాలు మాత్రమే ఇక్కడ చూపబడతాయి.",
            "ta-IN": "மதிப்பாய்வு செய்யப்பட்டு அங்கீகரிக்கப்பட்ட திட்டங்கள் எதுவும் இன்னும் வெளியிடப்படவில்லை. சரிபார்க்கப்பட்ட திட்டங்கள் மட்டுமே காட்டப்படும்.",
            "gu-IN": "હજી સુધી કોઈ સમીક્ષક-મંજૂર (Reviewed) યોજના પ્રકાશિત થઈ નથી. અહીં માત્ર ચકાસાયેલી યોજનાઓ જ બતાવવામાં આવે છે.",
        },
        "no_match": {
            "mr-IN": "तुमच्या शोध वाक्याशी जुळणारी प्रमाणित योजना सापडली नाही. कृपया थोडा अधिक तपशील देऊन पुन्हा शोधा.",
            "hi-IN": "आपकी खोज से मेल खाने वाली कोई समीक्षित योजना नहीं मिली। कृपया थोड़ा और विवरण देकर पुनः प्रयास करें।",
            "en-IN": "No reviewed schemes matched your query cleanly. Try describing the sector, state, or assistance needed in more detail.",
            "bn-IN": "আপনার অনুসন্ধানের সাথে মিলে এমন কোনো যাচাইকৃত প্রকল্প পাওয়া যায়নি। অনুগ্রহ করে আরও বিবরণ দিয়ে আবার চেষ্টা করুন।",
            "te-IN": "మీ శోధనకు సరిపోయే ధృవీకరించబడిన పథకం ఏదీ కనుగొనబడలేదు. దయచేసి మరిన్ని వివరాలతో మళ్ళీ ప్రయత్నించండి.",
            "ta-IN": "உங்கள் தேடலுக்குப் பொருந்தும் சரிபார்க்கப்பட்ட திட்டங்கள் எதுவும் கிடைக்கவில்லை. மேலும் விவரங்களுடன் மீண்டும் முயற்சிக்கவும்.",
            "gu-IN": "તમારી શોધ સાથે મેળ ખાતી કોઈ ચકાસાયેલી યોજના મળી નથી. કૃપા કરીને વધુ વિગતો સાથે ફરી પ્રયાસ કરો.",
        },
        "ambiguous": {
            "mr-IN": "गरज थोडी अस्पष्ट आहे; संभाव्य योजना दाखवल्या आहेत किंवा कृपया अधिक तपशील जोडा.",
            "hi-IN": "आवश्यकता थोड़ी अस्पष्ट है; कृपया बेहतर मिलान के लिए राज्य, श्रेणी या सहायता प्रकार बताएं।",
            "en-IN": "Query intent is broad; share more details such as assistance goal, state, or category for sharper matches.",
            "bn-IN": "চাহিদাটি কিছুটা অস্পষ্ট; আরও সঠিক ফলের জন্য অনুগ্রহ করে রাজ্য, বিভাগ বা সহায়তার ধরন উল্লেখ করুন।",
            "te-IN": "మీ అవసరం కొంత అస్పష్టంగా ఉంది; మెరుగైన సరిపోలిక కోసం దయచేసి రాష్ట్రం, వర్గం లేదా సహాయ వివరాలను తెలపండి.",
            "ta-IN": "தேவை சற்று பொதுவாக உள்ளது; துல்லியமான திட்டங்களுக்கு மாநிலம், பிரிவு அல்லது உதவி விவரங்களைப் பகிரவும்.",
            "gu-IN": "તમારી જરૂરિયાત થોડી અસ્પષ્ટ છે; વધુ ચોક્કસ પરિણામ માટે કૃપા કરીને રાજ્ય, શ્રેણી અથવા સહાયનો પ્રકાર જણાવો.",
        },
        "disclaimer": {
            "mr-IN": "प्रारंभिक शोध हा अंतिम पात्रता निर्णय नाही; अधिकृत अटी पुढील टप्प्यात तपासल्या जातात.",
            "hi-IN": "प्रारंभिक मिलान अंतिम पात्रता नहीं है; आधिकारिक शर्तों की जांच अगले चरण में की जाती है।",
            "en-IN": "Initial discovery match is not a final eligibility approval; verified criteria are checked in the next stage.",
            "bn-IN": "প্রাথমিক অনুসন্ধান ফলাফল চূড়ান্ত যোগ্যতার নিশ্চয়তা নয়; পরবর্তী ধাপে যাচাইকৃত শর্তাবলী পরীক্ষা করা হয়।",
            "te-IN": "ప్రాథమిక శోధన ఫలితం తుది అర్హత నిర్ధారణ కాదు; తదుపరి దశలో అధికారిక నిబంధనలు తనిఖీ చేయబడతాయి.",
            "ta-IN": "தொடக்கத் தேடல் பொருத்தம் இறுதித் தகுதி ஒப்புதல் அல்ல; அடுத்த கட்டத்தில் அதிகாரப்பூர்வ விதிகள் சரிபார்க்கப்படும்.",
            "gu-IN": "પ્રારંભિક શોધ પરિણામ એ અંતિમ પાત્રતા મંજૂરી નથી; અધિકૃત શરતો આગળના તબક્કામાં તપાસવામાં આવે છે.",
        },
    }
    return messages[kind][locale]


def _tokenize(text: str) -> set[str]:
    return {tok.lower() for tok in _TOKEN_SPLIT_RE.split(text) if len(tok) >= 2}


class CatalogueRetrievalService:
    """Retrieves and ranks strictly active, non-expired, reviewer-approved schemes."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository

    def _load_active_reviewed_data(
        self,
        *,
        context: AccessContext,
        current_day: date,
    ) -> tuple[
        list[tuple[SchemeDoc, SchemeVersionDoc, list[SchemeSourceReference]]],
        dict[str, dict[SupportedLocale, SchemeLocalizationDoc]],
    ]:
        raw_schemes = self._repo.query("schemes", context)
        raw_versions = self._repo.query("scheme_versions", context)
        raw_sources = self._repo.query("source_versions", context)
        raw_locs = self._repo.query("scheme_localizations", context)

        schemes_by_id: dict[str, SchemeDoc] = {}
        for item in raw_schemes:
            try:
                scheme = SchemeDoc.model_validate(item)
            except Exception:
                continue
            if scheme.is_synthetic or not scheme.active_version_id:
                continue
            schemes_by_id[scheme.id] = scheme

        approved_sources: dict[str, SourceVersionDoc] = {}
        for item in raw_sources:
            try:
                sv = SourceVersionDoc.model_validate(item)
            except Exception:
                continue
            if sv.is_synthetic or sv.approval_state != "APPROVED":
                continue
            if sv.effective_to is not None and sv.effective_to < current_day:
                continue
            approved_sources[sv.id] = sv

        locs_by_sv: dict[str, dict[SupportedLocale, SchemeLocalizationDoc]] = {}
        for item in raw_locs:
            try:
                loc = SchemeLocalizationDoc.model_validate(item)
            except Exception:
                continue
            if loc.is_synthetic:
                continue
            locs_by_sv.setdefault(loc.scheme_version_id, {})[loc.locale] = loc

        active_reviewed_versions: list[tuple[SchemeDoc, SchemeVersionDoc, list[SchemeSourceReference]]] = []
        for item in raw_versions:
            try:
                ver = SchemeVersionDoc.model_validate(item)
            except Exception:
                continue
            if ver.is_synthetic:
                continue
            if ver.coverage_status not in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
                continue
            if ver.effective_to is not None and ver.effective_to < current_day:
                continue

            parent_scheme = schemes_by_id.get(ver.scheme_id)
            if parent_scheme is None or parent_scheme.active_version_id != ver.id:
                continue

            source_refs: list[SchemeSourceReference] = []
            for src_id in ver.source_version_ids:
                src_doc = approved_sources.get(src_id)
                if src_doc is not None:
                    source_refs.append(
                        SchemeSourceReference(
                            source_version_id=src_doc.id,
                            source_url=src_doc.url,
                            publisher=src_doc.publisher,
                            retrieved_at=src_doc.retrieved_at,
                        )
                    )
            if not source_refs:
                continue

            active_reviewed_versions.append((parent_scheme, ver, source_refs))
        return active_reviewed_versions, locs_by_sv

    def hydrate_candidates_by_ids(
        self,
        *,
        session_id: str,
        scheme_ids: list[str],
        locale: SupportedLocale,
        today: date | None = None,
    ) -> list[DiscoveryCandidateItem]:
        """Re-hydrate active, non-expired, non-synthetic candidate cards in the requested locale."""
        if not scheme_ids:
            return []
        current_day = today or date.today()
        context = AccessContext(actor_role="citizen", session_id=session_id)
        active_reviewed_versions, locs_by_sv = self._load_active_reviewed_data(
            context=context, current_day=current_day
        )
        by_scheme_id = {scheme.id: (scheme, ver, refs) for scheme, ver, refs in active_reviewed_versions}
        hydrated: list[DiscoveryCandidateItem] = []
        for sid in scheme_ids:
            entry = by_scheme_id.get(sid)
            if entry is None:
                continue
            scheme, ver, source_refs = entry
            loc_map = locs_by_sv.get(ver.id, {})
            selected_loc = loc_map.get(locale) or loc_map.get("en-IN")
            localized_title = selected_loc.title if selected_loc else ver.official_name
            localized_summary = (
                selected_loc.summary
                if selected_loc
                else (
                    ver.benefit.amount_description.get(locale)
                    or ver.benefit.amount_description.get("en-IN")
                    or ver.official_name
                )
            )
            hydrated.append(
                DiscoveryCandidateItem(
                    scheme_id=scheme.id,
                    canonical_slug=scheme.canonical_slug,
                    scheme_version_id=ver.id,
                    revision=ver.revision,
                    primary_domain_id=scheme.primary_domain_id,
                    official_name=ver.official_name,
                    localized_title=localized_title,
                    localized_summary=localized_summary,
                    beneficiary_type=ver.beneficiary_type,
                    jurisdiction=ver.jurisdiction,
                    application_channel=ver.application_channel,
                    coverage_status=ver.coverage_status,  # type: ignore[arg-type]
                    coverage_level=ver.coverage_level,
                    official_url=ver.official_url,
                    benefit_summary=ver.benefit,
                    source_references=source_refs,
                    match_score=1.0,
                    match_reasons=[self._reason_domain(scheme.primary_domain_id, locale)],
                )
            )
        return hydrated

    def search(
        self,
        *,
        session_id: str,
        intent: ExtractedIntent,
        locale: SupportedLocale,
        limit: int = 10,
        fallback_used: bool = False,
        today: date | None = None,
    ) -> DiscoverySearchResponse:
        current_day = today or date.today()
        context = AccessContext(actor_role="citizen", session_id=session_id)

        active_reviewed_versions, locs_by_sv = self._load_active_reviewed_data(
            context=context, current_day=current_day
        )

        if not active_reviewed_versions:
            return DiscoverySearchResponse(
                session_id=session_id,
                locale=locale,
                intent=intent,
                candidates=[],
                total_matched=0,
                catalogue_empty=True,
                no_match=True,
                fallback_used=fallback_used,
                notice=_localized_notice("empty_catalogue", locale),
                disclaimer=_localized_notice("disclaimer", locale),
            )

        query_tokens = _tokenize(intent.normalized_query) | {
            kw.lower() for kw in intent.keywords if len(kw) >= 2
        }

        scored: list[tuple[float, DiscoveryCandidateItem]] = []
        for scheme, ver, source_refs in active_reviewed_versions:
            # Explicit state exclusion: if caller specified state (e.g. MH), exclude other states' local schemes
            if intent.state_code and ver.jurisdiction.level == "state":
                if intent.state_code not in ver.jurisdiction.state_codes:
                    continue

            loc_map = locs_by_sv.get(ver.id, {})
            selected_loc = loc_map.get(locale) or loc_map.get("en-IN")
            localized_title = selected_loc.title if selected_loc else ver.official_name
            localized_summary = (
                selected_loc.summary
                if selected_loc
                else (ver.benefit.amount_description.get(locale) or ver.benefit.amount_description.get("en-IN") or ver.official_name)
            )

            searchable_parts: list[str] = [
                ver.official_name,
                scheme.canonical_slug.replace("_", " "),
                ver.benefit.benefit_type.replace("_", " "),
                *scheme.secondary_tags,
            ]
            for alias_list in ver.aliases.values():
                searchable_parts.extend(alias_list)
            for loc_doc in loc_map.values():
                searchable_parts.extend([loc_doc.title, loc_doc.summary, loc_doc.eligibility_overview])

            haystack_text = " ".join(searchable_parts).lower()
            haystack_tokens = _tokenize(haystack_text)

            keyword_hits = sorted(
                tok for tok in query_tokens if tok in haystack_tokens or (len(tok) >= 4 and tok in haystack_text)
            )

            domain_matched = False
            score = 0.0
            reasons: list[str] = []

            if intent.primary_domain and scheme.primary_domain_id == intent.primary_domain:
                score += 4.5
                domain_matched = True
                reasons.append(
                    self._reason_domain(scheme.primary_domain_id, locale)
                )
            elif scheme.primary_domain_id in intent.candidate_domains:
                score += 2.5
                domain_matched = True
                reasons.append(self._reason_domain(scheme.primary_domain_id, locale))

            if intent.beneficiary_type and ver.beneficiary_type == intent.beneficiary_type:
                score += 2.5
                reasons.append(self._reason_beneficiary(ver.beneficiary_type, locale))

            if keyword_hits:
                score += min(6.0, len(keyword_hits) * 1.5)
                reasons.append(self._reason_keywords(keyword_hits[:4], locale))

            # Do not return unrelated records if neither domain nor keyword nor beneficiary matched
            if not domain_matched and not keyword_hits:
                continue

            if ver.jurisdiction.level == "state" and intent.state_code in ver.jurisdiction.state_codes:
                score += 3.0
                reasons.append(self._reason_jurisdiction(ver.jurisdiction, locale))
            elif ver.jurisdiction.level == "central":
                score += 1.5
                reasons.append(self._reason_jurisdiction(ver.jurisdiction, locale))
            elif intent.state_code is None and ver.jurisdiction.level == "state":
                score += 0.5
                reasons.append(self._reason_jurisdiction(ver.jurisdiction, locale))

            if ver.coverage_status == "WORKFLOW_READY":
                score += 0.5

            candidate = DiscoveryCandidateItem(
                scheme_id=scheme.id,
                canonical_slug=scheme.canonical_slug,
                scheme_version_id=ver.id,
                revision=ver.revision,
                primary_domain_id=scheme.primary_domain_id,
                official_name=ver.official_name,
                localized_title=localized_title,
                localized_summary=localized_summary,
                beneficiary_type=ver.beneficiary_type,
                jurisdiction=ver.jurisdiction,
                application_channel=ver.application_channel,
                coverage_status=ver.coverage_status,  # type: ignore[arg-type]
                coverage_level=ver.coverage_level,
                official_url=ver.official_url,
                benefit_summary=ver.benefit,
                source_references=source_refs,
                match_score=round(score, 2),
                match_reasons=reasons or [self._reason_domain(scheme.primary_domain_id, locale)],
            )
            scored.append((score, candidate))

        scored.sort(key=lambda item: (-item[0], item[1].official_name))
        total_matched = len(scored)
        capped = [item[1] for item in scored[:limit]]

        notice: str | None = None
        if total_matched == 0:
            notice = _localized_notice("no_match", locale)
        elif intent.ambiguous:
            notice = _localized_notice("ambiguous", locale)

        return DiscoverySearchResponse(
            session_id=session_id,
            locale=locale,
            intent=intent,
            candidates=capped,
            total_matched=total_matched,
            catalogue_empty=False,
            no_match=total_matched == 0,
            fallback_used=fallback_used,
            notice=notice,
            disclaimer=_localized_notice("disclaimer", locale),
        )

    @staticmethod
    def _reason_domain(domain: DomainSlug, locale: SupportedLocale) -> str:
        label = _localize_domain(domain, locale)
        return {
            "mr-IN": f"संबंधित विभाग: {label}",
            "hi-IN": f"संबंधित क्षेत्र: {label}",
            "en-IN": f"Matched domain: {label}",
            "bn-IN": f"সংশ্লিষ্ট বিভাগ: {label}",
            "te-IN": f"సరిపోలిన విభాగం: {label}",
            "ta-IN": f"பொருந்தும் துறை: {label}",
            "gu-IN": f"સંબંધિત વિભાગ: {label}",
        }[locale]

    @staticmethod
    def _reason_beneficiary(btype: str, locale: SupportedLocale) -> str:
        return {
            "mr-IN": f"लक्ष्य लाभार्थी: {btype}",
            "hi-IN": f"लक्षित लाभार्थी: {btype}",
            "en-IN": f"Beneficiary match: {btype}",
            "bn-IN": f"লক্ষ্য সুবিধাভোগী: {btype}",
            "te-IN": f"లబ్ధిదారుల వర్గం: {btype}",
            "ta-IN": f"பயனாளி வகை: {btype}",
            "gu-IN": f"લક્ષિત લાભાર્થી: {btype}",
        }[locale]

    @staticmethod
    def _reason_keywords(hits: list[str], locale: SupportedLocale) -> str:
        joined = ", ".join(hits)
        return {
            "mr-IN": f"जुळणारे शब्द: {joined}",
            "hi-IN": f"मिलान शब्द: {joined}",
            "en-IN": f"Keyword match: {joined}",
            "bn-IN": f"মিলে যাওয়া শব্দ: {joined}",
            "te-IN": f"సరిపోలిన పదాలు: {joined}",
            "ta-IN": f"பொருந்தும் சொற்கள்: {joined}",
            "gu-IN": f"મેળ ખાતા શબ્દો: {joined}",
        }[locale]

    @staticmethod
    def _reason_jurisdiction(jurisdiction: Any, locale: SupportedLocale) -> str:
        if jurisdiction.level == "central":
            return {
                "mr-IN": "अखिल भारतीय / केंद्रीय योजना",
                "hi-IN": "केंद्रीय / अखिल भारतीय योजना",
                "en-IN": "Central Government (Pan-India)",
                "bn-IN": "কেন্দ্রীয় সরকারি প্রকল্প (সর্বভারতীয়)",
                "te-IN": "కేంద్ర ప్రభుత్వ పథకం (అఖిల భారత)",
                "ta-IN": "மத்திய அரசுத் திட்டம் (அனைத்திந்திய)",
                "gu-IN": "કેન્દ્ર સરકારની યોજના (અખિલ ભારતીય)",
            }[locale]
        codes = ", ".join(jurisdiction.state_codes)
        return {
            "mr-IN": f"राज्य कार्यक्षेत्र: {codes}",
            "hi-IN": f"राज्य अधिकार क्षेत्र: {codes}",
            "en-IN": f"State scope: {codes}",
            "bn-IN": f"রাজ্য আওতা: {codes}",
            "te-IN": f"రాష్ట్ర పరిధి: {codes}",
            "ta-IN": f"மாநில வரம்பு: {codes}",
            "gu-IN": f"રાજ્ય કાર્યક્ષેત્ર: {codes}",
        }[locale]
