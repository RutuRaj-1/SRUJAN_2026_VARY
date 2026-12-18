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
    }
    return labels[locale][domain]


def _localized_notice(kind: str, locale: SupportedLocale) -> str:
    messages: dict[str, dict[SupportedLocale, str]] = {
        "empty_catalogue": {
            "mr-IN": "सध्या कोणतीही परीक्षक-मंजूर (Reviewed) योजना प्रकाशित झालेली नाही. केवळ तपासलेल्या योजनाच येथे दाखवल्या जातात.",
            "hi-IN": "अभी कोई भी समीक्षक-स्वीकृत (Reviewed) योजना प्रकाशित नहीं हुई है। केवल सत्यापित योजनाएं ही दिखाई जाती हैं।",
            "en-IN": "No human-reviewed schemes are published in the catalogue yet. Unreviewed DRAFT schemes are excluded.",
        },
        "no_match": {
            "mr-IN": "तुमच्या शोध वाक्याशी जुळणारी प्रमाणित योजना सापडली नाही. कृपया थोडा अधिक तपशील देऊन पुन्हा शोधा.",
            "hi-IN": "आपकी खोज से मेल खाने वाली कोई समीक्षित योजना नहीं मिली। कृपया थोड़ा और विवरण देकर पुनः प्रयास करें।",
            "en-IN": "No reviewed schemes matched your query cleanly. Try describing the sector, state, or assistance needed in more detail.",
        },
        "ambiguous": {
            "mr-IN": "गरज थोडी अस्पष्ट आहे; संभाव्य योजना दाखवल्या आहेत किंवा कृपया अधिक तपशील जोडा.",
            "hi-IN": "आवश्यकता थोड़ी अस्पष्ट है; कृपया बेहतर मिलान के लिए राज्य, श्रेणी या सहायता प्रकार बताएं।",
            "en-IN": "Query intent is broad; share more details such as assistance goal, state, or category for sharper matches.",
        },
        "disclaimer": {
            "mr-IN": "प्रारंभिक शोध हा अंतिम पात्रता निर्णय नाही; अधिकृत अटी पुढील टप्प्यात तपासल्या जातात.",
            "hi-IN": "प्रारंभिक मिलान अंतिम पात्रता नहीं है; आधिकारिक शर्तों की जांच अगले चरण में की जाती है।",
            "en-IN": "Initial discovery match is not a final eligibility approval; verified criteria are checked in the next stage.",
        },
    }
    return messages[kind][locale]


def _tokenize(text: str) -> set[str]:
    return {tok.lower() for tok in _TOKEN_SPLIT_RE.split(text) if len(tok) >= 2}


class CatalogueRetrievalService:
    """Retrieves and ranks strictly active, non-expired, reviewer-approved schemes."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository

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
        if locale == "mr-IN":
            return f"संबंधित विभाग: {label}"
        if locale == "hi-IN":
            return f"संबंधित क्षेत्र: {label}"
        return f"Matched domain: {label}"

    @staticmethod
    def _reason_beneficiary(btype: str, locale: SupportedLocale) -> str:
        if locale == "mr-IN":
            return f"लक्ष्य लाभार्थी: {btype}"
        if locale == "hi-IN":
            return f"लक्षित लाभार्थी: {btype}"
        return f"Beneficiary match: {btype}"

    @staticmethod
    def _reason_keywords(hits: list[str], locale: SupportedLocale) -> str:
        joined = ", ".join(hits)
        if locale == "mr-IN":
            return f"जुळणारे शब्द: {joined}"
        if locale == "hi-IN":
            return f"मिलान शब्द: {joined}"
        return f"Keyword match: {joined}"

    @staticmethod
    def _reason_jurisdiction(jurisdiction: Any, locale: SupportedLocale) -> str:
        if jurisdiction.level == "central":
            return (
                "अखिल भारतीय / केंद्रीय योजना"
                if locale == "mr-IN"
                else ("केंद्रीय / अखिल भारतीय योजना" if locale == "hi-IN" else "Central Government (Pan-India)")
            )
        codes = ", ".join(jurisdiction.state_codes)
        if locale == "mr-IN":
            return f"राज्य कार्यक्षेत्र: {codes}"
        if locale == "hi-IN":
            return f"राज्य अधिकार क्षेत्र: {codes}"
        return f"State scope: {codes}"
