"""Configurable Sarvam AI and Gemini structured intent extraction with deterministic fallback."""

import asyncio
import json
import re
from typing import Any, Callable
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import Settings
from app.schemas.discovery import ExtractedIntent, InferredFactItem
from app.schemas.enums import ALL_DOMAIN_SLUGS, BeneficiaryType, DomainSlug, SupportedLocale

SARVAM_CHAT_URL = "https://api.sarvam.ai/v2/chat/completions"
GEMINI_GENERATE_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
DEFAULT_LLM_TIMEOUT = httpx.Timeout(25.0, connect=6.0)

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.DOTALL)
_STATE_MH_RE = re.compile(
    r"(maharashtra|महाराष्ट्र|মহারাষ্ট্র|మహారాష్ట్ర|மகாராஷ்டிரா|મહારાષ્ટ્ર|mumbai|मुंबई|pune|पुणे|nagpur|नागपूर|nashik|नाशिक|thane|ठाणे|kolhapur|कोल्हापूर|mh\b)",
    re.IGNORECASE,
)
_AGE_RE = re.compile(
    r"\b(?:age|वय|उम्र|বয়স|వయస్సు|வயது|ઉંમર)\s*[:=-]?\s*(\d{1,3})\b|\b(\d{2})\s*(?:years|yrs|वर्षे|साल|বছর|సంవత్సరాలు|ஆண்டுகள்|વર્ષ)\b",
    re.IGNORECASE,
)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_GUJARATI_RE = re.compile(r"[\u0A80-\u0AFF]")

_DOMAIN_KEYWORDS: dict[DomainSlug, tuple[str, ...]] = {
    "social_welfare": (
        "pension", "old age", "senior", "elderly", "widow", "disability", "divyang", "ration", "housing", "awas",
        "पेन्शन", "निवृत्तिवेतन", "वृद्ध", "ज्येष्ठ", "विधवा", "दिव्यांग", "निराधार", "रेशन", "घरकुल", "श्रावण बाळ",
        "पेंशन", "वृद्धावस्था", "निराश्रित", "राशन", "आवास", "shravan bal", "sanjay gandhi", "vridha", "udid",
        "পেনশন", "বয়স্ক", "প্রবীণ", "বিধবা", "রেশন", "আবাস",
        "పెన్షన్", "వృద్ధాప్య", "సీనియర్", "రేషన్", "గృహ", "వితంతు",
        "ஓய்வூதியம்", "முதியோர்", "விதவை", "ரேஷன்", "வீடு",
        "પેન્શન", "વૃદ્ધ", "વરિષ્ઠ", "વિધવા", "રેશન", "આવાસ",
    ),
    "energy_ev": (
        "solar", "rooftop", "electricity", "ev", "electric vehicle", "scooter", "rickshaw", "biogas", "lpg", "ujjwala", "pump", "led",
        "सोलर", "सौर", "वीज", "इलेक्ट्रिक", "बायोगॅस", "गॅस", "पंप", "सूर्य घर",
        "सोलर", "बिजली", "सूर्य घर", "उज्ज्वला", "ई-वाहन", "pmsurya", "surya ghar", "pm e-drive", "kusum", "msedcl",
        "সোলার", "সৌর", "বিদ্যুৎ", "ইলেকট্রিক", "উজ্জ্বলা",
        "సోలార్", "సౌర", "విద్యుత్", "ఎలక్ట్రిక్", "ఉజ్వల",
        "சூரிய", "சோலார்", "மின்சாரம்", "மின்சார வாகனம்", "உஜ்வாலா",
        "સોલાર", "સૌર", "વીજળી", "ઇલેક્ટ્રિક", "ઉજ્જ્વલા",
    ),
    "finance_banking": (
        "bank", "account", "loan", "mudra", "credit", "insurance", "jan dhan", "pension fund", "apy", "nps", "ppf", "svanidhi", "kcc", "fasal bima",
        "बँक", "खाते", "कर्ज", "विमा", "जन धन", "मुद्रा", "किसान क्रेडिट", "पीक विमा",
        "बैंक", "खाता", "ऋण", "बीमा", "जन धन", "मुद्रा", "स्वनिधि", "अटल पेंशन", "pmjdy", "pmjjby", "pmsby",
        "ব্যাংক", "অ্যাকাউন্ট", "ঋণ", "বীমা", "জন ধন", "মুদ্রা",
        "బ్యాంకు", "ఖాతా", "రుణం", "బీమా", "జన్ ధన్", "ముద్ర",
        "வங்கி", "கணக்கு", "கடன்", "காப்பீடு", "ஜன் தன்", "முத்ரா",
        "બેંક", "ખાતું", "લોન", "વીમો", "જન ધન", "મુદ્રા",
    ),
    "education": (
        "scholarship", "tuition", "fee", "college", "university", "student", "school", "hostel", "mahadbt", "nsp", "aicte", "education loan",
        "शिष्यवृत्ती", "शिक्षण शुल्क", "महाविद्यालय", "विद्यापीठ", "विद्यार्थी", "शाळा", "वसतिगृह", "महाडीबीटी", "परीक्षा शुल्क",
        "छात्रवृत्ति", "फीस", "कॉलेज", "विश्वविद्यालय", "छात्र", "छात्रावास", "विद्यालय", "shahu maharaj", "vidyalaxmi", "nmmss",
        "বৃত্তি", "স্কলারশিপ", "ছাত্র", "কলেজ", "বিশ্ববিদ্যালয়", "টিউশন",
        "స్కాలర్‌షిప్", "ఉపకారవేతనం", "విద్యార్థి", "కళాశాల", "ఫీజు",
        "உதவித்தொகை", "மாணவர்", "கல்லூரி", "கல்வி", "கட்டணம்",
        "શિષ્યવૃત્તિ", "વિદ્યાર્થી", "કોલેજ", "ફી", "શાળા",
    ),
    "women_empowerment": (
        "woman", "women", "girl", "maternity", "pregnant", "ladki bahin", "matru", "shg", "self help", "bima sakhi", "lek ladki", "sukanya",
        "महिला", "स्त्री", "मुलगी", "गर्भवती", "मातृ", "लाडकी बहीण", "लेक लाडकी", "बचत गट", "सुकन्या", "उमेद", "माविम",
        "महिला", "बालिका", "गर्भवती", "मातृत्व", "लाडकी बहिन", "मातृ वंदना", "स्वयं सहायता", "सुकन्या", "lakhpati didi", "pmmvy",
        "মহিলা", "নারী", "গর্ভবতী", "মাতৃত্ব", "সুকন্যা", "স্বনির্ভর",
        "మహిళ", "గర్భిణీ", "మాతృత్వ", "సుకన్య", "స్వయం సహాయక",
        "பெண்", "மகளிர்", "கர்ப்பிணி", "மகப்பேறு", "சுய உதவிக் குழு",
        "મહિલા", "સગર્ભા", "માતૃત્વ", "સુકન્યા", "સ્વસહાય",
    ),
}

_BENEFICIARY_PATTERNS: tuple[tuple[BeneficiaryType, tuple[str, ...]], ...] = (
    ("senior_citizen", ("senior", "old age", "elderly", "60+", "65+", "ज्येष्ठ", "वृद्ध", "बुजुर्ग", "वयोवृद्ध", "প্রবীণ", "বয়স্ক", "సీనియర్", "వృద్ధులు", "முதியோர்", "વરિષ્ઠ", "વૃદ્ધ", "shravan bal")),
    ("student", ("student", "college", "school", "scholarship", "hostel", "विद्यार्थी", "छात्र", "शाळा", "महाविद्यालय", "कॉलेज", "ছাত্র", "শিক্ষার্থী", "విద్యార్థి", "மாணவர்", "વિદ્યાર્થી")),
    ("woman", ("woman", "women", "pregnant", "maternity", "widow", "girl", "महिला", "स्त्री", "विधवा", "गर्भवती", "माता", "लाडकी", "মহিলা", "নারী", "మహిళ", "பெண்", "મહિલા")),
    ("farmer", ("farmer", "agriculture", "crop", "kisan", "irrigation", "pump", "शेतकरी", "कृषी", "किसान", "फसल", "पीक", "सिंचन", "কৃষক", "রাইতু", "రైతు", "விவசாயி", "ખેડૂત")),
    ("business", ("business", "startup", "msme", "enterprise", "mudra", "shg", "self help", "udyam", "व्यवसाय", "उद्योग", "स्टार्टअप", "बचत गट", "स्वयं सहायता", "ব্যবসা", "వ్యాపారం", "தொழில்", "વ્યવસાય")),
    ("household", ("household", "family", "ration", "home", "house", "lpg", "solar rooftop", "कुटुंब", "रेशन", "घर", "परिवार", "পরিবার", "রেশন", "కుటుంబం", "குடும்பம்", "કુટુંબ")),
)


class _LLMRawInferredFact(BaseModel):
    model_config = ConfigDict(extra="ignore")

    fact_key: str
    value: str | int | float | bool
    value_type: str = "string"
    confidence: float = 0.7
    needs_explicit_confirmation: bool = True
    source_phrase: str | None = None


class _LLMRawOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    primary_domain: str | None = None
    candidate_domains: list[str] = Field(default_factory=list)
    assistance_required: str | None = None
    beneficiary_type: str | None = None
    state_code: str | None = None
    keywords: list[str] = Field(default_factory=list)
    inferred_facts: list[Any] = Field(default_factory=list)
    missing_context: list[str] = Field(default_factory=list)
    ambiguous: bool = False
    clarifying_prompt: str | None = None


_VALID_BENEFICIARIES: frozenset[str] = frozenset(
    {"individual", "household", "student", "senior_citizen", "woman", "farmer", "business"}
)
_BENEFICIARY_SYNONYMS: dict[str, BeneficiaryType] = {
    "elderly": "senior_citizen",
    "senior": "senior_citizen",
    "seniors": "senior_citizen",
    "women": "woman",
    "female": "woman",
    "girl": "woman",
    "mother": "woman",
    "pregnant": "woman",
    "students": "student",
    "msme": "business",
    "entrepreneur": "business",
    "self_employed": "business",
    "family": "household",
    "farmers": "farmer",
}


def _clarifying_message(locale: SupportedLocale) -> str:
    messages: dict[SupportedLocale, str] = {
        "mr-IN": "कृपया तुमची गरज थोडी अधिक स्पष्ट करा (उदा. शिक्षण शिष्यवृत्ती, ज्येष्ठ पेन्शन, सोलर अनुदान, कर्ज किंवा महिला योजना).",
        "hi-IN": "कृपया अपनी आवश्यकता थोड़ा और स्पष्ट करें (जैसे शिक्षा छात्रवृत्ति, वृद्धावस्था पेंशन, सोलर सब्सिडी, ऋण या महिला योजना)।",
        "en-IN": "Please share a little more context about the help you need (for example: pension, rooftop solar, scholarship, business loan, or maternity/women support).",
        "bn-IN": "আপনার প্রয়োজনীয় সহায়তা সম্পর্কে আরও একটু বিস্তারিত লিখুন (যেমন: পেনশন, সোলার ভর্তুকি, বৃত্তি, ঋণ বা মহিলা প্রকল্প)।",
        "te-IN": "మీకు కావలసిన సహాయం గురించి మరికొంత వివరించండి (ఉదాహరణకు: పెన్షన్, సోలార్ సబ్సిడీ, స్కాలర్‌షిప్, రుణం లేదా మహిళా పథకం).",
        "ta-IN": "உங்களுக்குத் தேவையான உதவி குறித்து சற்று தெளிவாகப் பகிரவும் (எ.கா: ஓய்வூதியம், சோலார் மானியம், கல்வி உதவித்தொகை, கடன் அல்லது மகளிர் திட்டம்).",
        "gu-IN": "કૃપા કરીને તમારી જરૂરિયાત અંગે થોડી વધુ વિગત આપો (જેમ કે: પેન્શન, સોલાર સબસિડી, શિષ્યવૃત્તિ, લોન અથવા મહિલા સહાય).",
    }
    return messages[locale]


def _detect_language(text: str, fallback: SupportedLocale) -> SupportedLocale:
    if _BENGALI_RE.search(text):
        return "bn-IN"
    if _TELUGU_RE.search(text):
        return "te-IN"
    if _TAMIL_RE.search(text):
        return "ta-IN"
    if _GUJARATI_RE.search(text):
        return "gu-IN"
    if _DEVANAGARI_RE.search(text):
        # Distinguish Marathi-specific characters/markers vs Hindi if user switched locale
        if any(marker in text for marker in ("आहे", "हवी", "साठी", "मला", "तुम्ही", "बहीण", "शिष्यवृत्ती", "ज्येष्ठ", "ळ")):
            return "mr-IN"
        if any(marker in text for marker in ("है", "चाहिए", "मुझे", "के लिए", "छात्रवृत्ति", "योजनाएं", "बहन")):
            return "hi-IN"
        return fallback if fallback in ("mr-IN", "hi-IN") else "mr-IN"
    return "en-IN" if fallback == "en-IN" else fallback


def extract_intent_deterministic(
    *,
    query: str,
    locale: SupportedLocale,
    explicit_state_code: str | None = None,
    domain_hint: DomainSlug | None = None,
) -> ExtractedIntent:
    """Extract structured multilingual intent deterministically without inventing personal facts."""
    lowered = query.strip().lower()
    detected_lang = _detect_language(query, locale)

    domain_scores: list[tuple[DomainSlug, int, list[str]]] = []
    matched_keywords: list[str] = []

    for slug, kw_tuple in _DOMAIN_KEYWORDS.items():
        hits = [kw for kw in kw_tuple if kw in lowered]
        if hits:
            domain_scores.append((slug, len(hits), hits))
            matched_keywords.extend(hits)

    domain_scores.sort(key=lambda item: item[1], reverse=True)
    candidate_domains = [item[0] for item in domain_scores]
    if domain_hint and domain_hint not in candidate_domains:
        candidate_domains.insert(0, domain_hint)

    primary_domain = domain_hint or (candidate_domains[0] if candidate_domains else None)

    inferred_beneficiary: BeneficiaryType | None = None
    for btype, patterns in _BENEFICIARY_PATTERNS:
        if any(p in lowered for p in patterns):
            inferred_beneficiary = btype
            break

    inferred_state = explicit_state_code
    inferred_facts: list[InferredFactItem] = []

    if inferred_state is None and _STATE_MH_RE.search(query):
        inferred_state = "MH"
        inferred_facts.append(
            InferredFactItem(
                fact_key="residency_state",
                value="MH",
                value_type="string",
                confidence=0.75,
                confirmed=False,
                needs_explicit_confirmation=True,
                source_phrase="Maharashtra context detected",
            )
        )

    age_match = _AGE_RE.search(query)
    if age_match:
        age_str = age_match.group(1) or age_match.group(2)
        if age_str and age_str.isdigit():
            inferred_facts.append(
                InferredFactItem(
                    fact_key="applicant_age_years",
                    value=int(age_str),
                    value_type="integer",
                    confidence=0.8,
                    confirmed=False,
                    needs_explicit_confirmation=True,
                    source_phrase=age_match.group(0),
                )
            )

    raw_tokens = [tok for tok in re.split(r"[\s,.;:!?/()]+", query.strip()) if len(tok) >= 2]
    dedup_keywords = list(dict.fromkeys([*matched_keywords, *raw_tokens]))[:16]

    missing_context: list[str] = []
    if inferred_state is None:
        missing_context.append("residency_state")
    if primary_domain is None:
        missing_context.append("primary_domain")

    ambiguous = primary_domain is None and len(raw_tokens) <= 3

    return ExtractedIntent(
        normalized_query=query.strip(),
        detected_language=detected_lang,
        primary_domain=primary_domain,
        candidate_domains=candidate_domains[:5],
        assistance_required=primary_domain,
        beneficiary_type=inferred_beneficiary,
        state_code=inferred_state,
        keywords=dedup_keywords,
        inferred_facts=inferred_facts,
        missing_context=missing_context,
        ambiguous=ambiguous,
        clarifying_prompt=_clarifying_message(locale) if ambiguous else None,
        provider_used="rule_fallback",
        model_used=None,
    )


def _strip_json_fences(raw_text: str) -> str:
    return _FENCE_RE.sub("", raw_text.strip()).strip()


def _sanitize_raw_llm_output(
    raw_json_text: str,
    *,
    query: str,
    locale: SupportedLocale,
    explicit_state_code: str | None,
    domain_hint: DomainSlug | None,
    provider: str,
    model_used: str,
) -> ExtractedIntent:
    parsed_dict = json.loads(_strip_json_fences(raw_json_text))
    raw_obj = _LLMRawOutput.model_validate(parsed_dict)

    fallback = extract_intent_deterministic(
        query=query,
        locale=locale,
        explicit_state_code=explicit_state_code,
        domain_hint=domain_hint,
    )

    raw_primary = (
        raw_obj.primary_domain
        if raw_obj.primary_domain in ALL_DOMAIN_SLUGS
        else None
    )
    candidate_domains = list(
        dict.fromkeys(
            [d for d in raw_obj.candidate_domains if d in ALL_DOMAIN_SLUGS]
            + fallback.candidate_domains
        )
    )[:5]
    primary_domain: DomainSlug | None = domain_hint or raw_primary or fallback.primary_domain  # type: ignore[assignment]
    if primary_domain and primary_domain not in candidate_domains:
        candidate_domains = [primary_domain, *candidate_domains][:5]

    raw_btype = (raw_obj.beneficiary_type or "").strip().lower()
    normalized_btype: BeneficiaryType | None = (
        raw_btype  # type: ignore[assignment]
        if raw_btype in _VALID_BENEFICIARIES
        else _BENEFICIARY_SYNONYMS.get(raw_btype)
    )

    state_code = explicit_state_code or (
        raw_obj.state_code.upper()
        if raw_obj.state_code and re.fullmatch(r"[A-Za-z]{2}", raw_obj.state_code.strip())
        else fallback.state_code
    )

    sanitized_facts: list[InferredFactItem] = []
    valid_types = {"string", "integer", "number", "boolean", "date", "enum"}
    for raw_item in raw_obj.inferred_facts[:10]:
        if isinstance(raw_item, str):
            continue
        try:
            item = _LLMRawInferredFact.model_validate(raw_item)
        except ValidationError:
            continue
        vtype = item.value_type if item.value_type in valid_types else "string"
        try:
            sanitized_facts.append(
                InferredFactItem(
                    fact_key=item.fact_key,
                    value=item.value,
                    value_type=vtype,  # type: ignore[arg-type]
                    confidence=min(1.0, max(0.0, float(item.confidence))),
                    confirmed=False,
                    needs_explicit_confirmation=True,
                    source_phrase=item.source_phrase,
                )
            )
        except ValidationError:
            continue

    keywords = list(dict.fromkeys([k.strip() for k in raw_obj.keywords if k.strip()] + fallback.keywords))[:16]
    ambiguous = bool(raw_obj.ambiguous and primary_domain is None)

    return ExtractedIntent(
        normalized_query=query.strip(),
        detected_language=fallback.detected_language,
        primary_domain=primary_domain,
        candidate_domains=candidate_domains,  # type: ignore[arg-type]
        assistance_required=raw_obj.assistance_required or primary_domain,
        beneficiary_type=normalized_btype or fallback.beneficiary_type,
        state_code=state_code,
        keywords=keywords,
        inferred_facts=sanitized_facts or fallback.inferred_facts,
        missing_context=raw_obj.missing_context or fallback.missing_context,
        ambiguous=ambiguous,
        clarifying_prompt=raw_obj.clarifying_prompt or (_clarifying_message(locale) if ambiguous else None),
        provider_used=provider,  # type: ignore[arg-type]
        model_used=model_used,
    )


def _build_system_prompt() -> str:
    return (
        "You extract structured citizen welfare intent from Marathi, Hindi, English, Bengali, Telugu, Tamil, or Gujarati text for JANSETU AI. "
        "Return ONLY valid JSON with keys: primary_domain (one of social_welfare, energy_ev, finance_banking, "
        "education, women_empowerment, or null), candidate_domains (array), assistance_required (short snake_case label), "
        "beneficiary_type (individual, household, student, senior_citizen, woman, farmer, business, or null), "
        "state_code (two-letter code like MH ONLY if explicitly mentioned, else null — do not guess or conflate birthplace/domicile), "
        "keywords (up to 10 short multilingual keywords), "
        "inferred_facts (array of objects {fact_key, value, value_type, confidence, source_phrase}; [] if none), "
        "missing_context (array of missing info keys), ambiguous (boolean), clarifying_prompt (short question if ambiguous else null). "
        "Never fabricate income, age, caste, disability, or scheme names."
    )


class LLMReasoningService:
    """Server-side Sarvam/Gemini intent extraction with strict validation and deterministic fallback."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._injected_client = client

    async def extract_intent(
        self,
        *,
        query: str,
        locale: SupportedLocale,
        explicit_state_code: str | None = None,
        domain_hint: DomainSlug | None = None,
    ) -> tuple[ExtractedIntent, bool]:
        """Extract structured intent using configured LLM provider, fallback provider, or rule fallback.

        Returns `(intent, fallback_used)` where `fallback_used` is True if deterministic
        or secondary fallback was needed due to missing credentials or upstream failure.
        """
        provider_order = (
            ("gemini", "sarvam")
            if self._settings.llm_provider.strip().lower() == "gemini"
            else ("sarvam", "gemini")
        )

        primary_attempted_failed = False

        for idx, provider in enumerate(provider_order):
            if provider == "sarvam" and not self._settings.sarvam_configured:
                if idx == 0:
                    primary_attempted_failed = True
                continue
            if provider == "gemini" and not self._settings.gemini_configured:
                if idx == 0:
                    primary_attempted_failed = True
                continue

            try:
                raw_text, model_used = (
                    await self._call_sarvam(query=query, locale=locale)
                    if provider == "sarvam"
                    else await self._call_gemini(query=query, locale=locale)
                )
                intent = _sanitize_raw_llm_output(
                    raw_text,
                    query=query,
                    locale=locale,
                    explicit_state_code=explicit_state_code,
                    domain_hint=domain_hint,
                    provider=provider,
                    model_used=model_used,
                )
                return intent, (primary_attempted_failed or idx > 0)
            except Exception:
                if idx == 0:
                    primary_attempted_failed = True
                continue

        deterministic = extract_intent_deterministic(
            query=query,
            locale=locale,
            explicit_state_code=explicit_state_code,
            domain_hint=domain_hint,
        )
        return deterministic, True

    async def complete_grounded_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        validator: Callable[[dict[str, Any]], bool] | None = None,
    ) -> tuple[dict[str, Any] | None, str, str | None, bool]:
        """Execute strict JSON-mode completion across Sarvam/Gemini order without throwing on failure."""
        provider_order = (
            ("gemini", "sarvam")
            if self._settings.llm_provider.strip().lower() == "gemini"
            else ("sarvam", "gemini")
        )
        primary_attempted_failed = False

        for idx, provider in enumerate(provider_order):
            if provider == "sarvam" and not self._settings.sarvam_configured:
                if idx == 0:
                    primary_attempted_failed = True
                continue
            if provider == "gemini" and not self._settings.gemini_configured:
                if idx == 0:
                    primary_attempted_failed = True
                continue

            try:
                raw_text, model_used = (
                    await self._call_sarvam_prompts(
                        system_prompt=system_prompt, user_prompt=user_prompt
                    )
                    if provider == "sarvam"
                    else await self._call_gemini_prompts(
                        system_prompt=system_prompt, user_prompt=user_prompt
                    )
                )
                cleaned = _FENCE_RE.sub("", raw_text.strip()).strip()
                parsed = json.loads(cleaned)
                if not isinstance(parsed, dict):
                    raise ValueError("LLM JSON completion did not return a JSON object.")
                if validator is not None and not validator(parsed):
                    raise ValueError("LLM completion failed grounding or schema validation.")
                return parsed, provider, model_used, (primary_attempted_failed or idx > 0)
            except Exception:
                if idx == 0:
                    primary_attempted_failed = True
                continue

        return None, "grounded_fallback", None, True

    async def _post_json(
        self,
        url: str,
        *,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> httpx.Response:
        if self._injected_client is not None:
            return await self._injected_client.post(
                url,
                headers=headers,
                json=payload,
                timeout=DEFAULT_LLM_TIMEOUT,
            )
        transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=2)
        async with httpx.AsyncClient(
            timeout=DEFAULT_LLM_TIMEOUT,
            transport=transport,
        ) as client:
            for attempt in range(2):
                try:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code in (429, 503) and attempt == 0:
                        await asyncio.sleep(0.75)
                        continue
                    return resp
                except httpx.ConnectTimeout:
                    if attempt == 1:
                        raise
        raise RuntimeError("Unreachable HTTP retry loop")

    async def _call_sarvam(self, *, query: str, locale: SupportedLocale) -> tuple[str, str]:
        return await self._call_sarvam_prompts(
            system_prompt=_build_system_prompt(),
            user_prompt=f"Locale={locale}\nCitizen Query={query}",
        )

    async def _call_sarvam_prompts(
        self, *, system_prompt: str, user_prompt: str
    ) -> tuple[str, str]:
        assert self._settings.sarvam_api_key is not None
        api_key = self._settings.sarvam_api_key.get_secret_value().strip()
        model = self._settings.sarvam_chat_model

        response = await self._post_json(
            SARVAM_CHAT_URL,
            headers={
                "api-subscription-key": api_key,
                "Content-Type": "application/json",
            },
            payload={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
            },
        )
        if response.status_code != 200:
            raise RuntimeError(f"Sarvam Chat failed with HTTP {response.status_code}")

        body = response.json()
        content = body["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Sarvam Chat returned empty content.")
        return content, model

    async def _call_gemini(self, *, query: str, locale: SupportedLocale) -> tuple[str, str]:
        return await self._call_gemini_prompts(
            system_prompt=_build_system_prompt(),
            user_prompt=f"Locale={locale}\nCitizen Query={query}",
        )

    async def _call_gemini_prompts(
        self, *, system_prompt: str, user_prompt: str
    ) -> tuple[str, str]:
        assert self._settings.gemini_api_key is not None
        api_key = self._settings.gemini_api_key.get_secret_value().strip()
        model = self._settings.gemini_chat_model
        url = GEMINI_GENERATE_URL_TEMPLATE.format(model=model)

        response = await self._post_json(
            url,
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
            payload={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.0,
                    "responseMimeType": "application/json",
                },
            },
        )
        if response.status_code != 200:
            raise RuntimeError(f"Gemini generateContent failed with HTTP {response.status_code}")

        body = response.json()
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Gemini returned empty response text.")
        return text, model
