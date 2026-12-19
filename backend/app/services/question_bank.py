"""Canonical reusable eligibility question bank with 7-language localization and UI control hints.

All fact keys, value types, and option values map strictly to reviewed scheme eligibility rules.
This module enriches Firestore QuestionFieldDoc metadata with citizen-friendly categories,
UI control hints (cards/radio/select/boolean/numeric/date), contextual help text, and
complete 7-locale translations (en-IN, hi-IN, mr-IN, bn-IN, te-IN, ta-IN, gu-IN) without
inventing any new eligibility rules or altering canonical option values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from app.schemas.catalogue import QuestionFieldDoc, QuestionOption
from app.schemas.enums import SupportedLocale

QuestionCategory = Literal[
    "personal",
    "residence",
    "income",
    "social_family",
    "education",
    "employment_domain",
]

QuestionUiControl = Literal[
    "cards",
    "radio",
    "select",
    "boolean",
    "numeric",
    "date",
    "text",
]

# Semantically identical canonical fact keys across reviewed schemes.
# Confirming one satisfies its alias without creating duplicate Firestore FactDocs
# or asking the citizen the same question twice.
CANONICAL_ALIAS_TO_PRIMARY: dict[str, str] = {
    "residency_state": "state_of_residence",
    "family_income_inr": "family_annual_income_inr",
}

PRIMARY_TO_CANONICAL_ALIASES: dict[str, tuple[str, ...]] = {
    "state_of_residence": ("state_of_residence", "residency_state"),
    "family_annual_income_inr": ("family_annual_income_inr", "family_income_inr"),
}


@dataclass(frozen=True)
class QuestionBankEntry:
    """Metadata and 7-locale enrichment for a canonical eligibility fact_key."""

    fact_key: str
    category: QuestionCategory
    preferred_control: QuestionUiControl | None = None
    prompts: dict[str, str] = field(default_factory=dict)
    help_texts: dict[str, str] = field(default_factory=dict)
    option_labels: dict[str, dict[str, str]] = field(default_factory=dict)


def _loc(
    en: str,
    hi: str,
    mr: str,
    bn: str,
    te: str,
    ta: str,
    gu: str,
) -> dict[str, str]:
    return {
        "en-IN": en,
        "hi-IN": hi,
        "mr-IN": mr,
        "bn-IN": bn,
        "te-IN": te,
        "ta-IN": ta,
        "gu-IN": gu,
    }


QUESTION_BANK: dict[str, QuestionBankEntry] = {
    # ------------------------------------------------------------------
    # 1. Personal Details
    # ------------------------------------------------------------------
    "applicant_age_years": QuestionBankEntry(
        fact_key="applicant_age_years",
        category="personal",
        preferred_control="numeric",
        prompts=_loc(
            "What is your age in completed years?",
            "आपकी पूर्ण आयु (वर्षों में) कितनी है?",
            "तुमचे पूर्ण झालेले वय (वर्षांत) किती आहे?",
            "আপনার পূর্ণ বয়স (বছরে) কত?",
            "మీ పూర్తి వయస్సు (సంవత్సరాలలో) ఎంత?",
            "உங்கள் முழுமையான வயது (ஆண்டுகளில்) என்ன?",
            "તમારી પૂર્ણ ઉંમર (વર્ષમાં) કેટલી છે?",
        ),
        help_texts=_loc(
            "Enter your age in full years as per your official birth or ID record.",
            "अपने आधिकारिक जन्म या पहचान पत्र के अनुसार पूर्ण वर्षों में आयु दर्ज करें।",
            "तुमच्या अधिकृत जन्म किंवा ओळखपत्राप्रमाणे पूर्ण वर्षांत वय नोंदवा.",
            "আপনার সরকারি জন্ম বা পরিচয়পত্র অনুযায়ী পূর্ণ বছরে বয়স লিখুন।",
            "మీ అధికారిక జనన లేదా గుర్తింపు పత్రం ప్రకారం పూర్తి సంవత్సరాలలో వయస్సు నమోదు చేయండి.",
            "உங்கள் அதிகாரப்பூர்வ பிறப்பு அல்லது அடையாள ஆவணத்தின்படி வயதை உள்ளிடவும்.",
            "તમારા સત્તાવાર જન્મ અથવા ઓળખ દસ્તાવેજ મુજબ પૂર્ણ વર્ષમાં ઉંમર લખો.",
        ),
    ),
    "applicant_gender": QuestionBankEntry(
        fact_key="applicant_gender",
        category="personal",
        preferred_control="cards",
        prompts=_loc(
            "What is the applicant's gender?",
            "आवेदक का लिंग क्या है?",
            "अर्जदाराचे लिंग कोणते आहे?",
            "আবেদনকারীর লিঙ্গ কী?",
            "దరఖాస్తుదారుని లింగం ఏమిటి?",
            "விண்ணப்பதாரரின் பாலினம் என்ன?",
            "અરજદારનું લિંગ શું છે?",
        ),
        help_texts=_loc(
            "Some welfare and maternity schemes apply specifically to women applicants.",
            "कुछ कल्याणकारी और मातृत्व योजनाएँ विशेष रूप से महिला आवेदकों के लिए हैं।",
            "काही कल्याणकारी आणि मातृत्व योजना विशेषतः महिला अर्जदारांसाठी आहेत.",
            "কিছু কল্যাণমূলক ও মাতৃত্বকালীন প্রকল্প বিশেষভাবে মহিলা আবেদনকারীদের জন্য।",
            "కొన్ని సంక్షేమ మరియు మాతృత్వ పథకాలు ప్రత్యేకంగా మహిళా దరఖాస్తుదారులకు వర్తిస్తాయి.",
            "சில நலத்திட்டங்கள் மற்றும் மகப்பேறு திட்டங்கள் பெண்களுக்கென பிரத்யேகமானவை.",
            "કેટલીક કલ્યાણ અને માતૃત્વ યોજનાઓ ખાસ મહિલા અરજદારો માટે છે.",
        ),
        option_labels={
            "female": _loc("Female", "महिला", "महिला", "মহিলা", "మహిళ", "பெண்", "મહિલા"),
            "male_or_other": _loc(
                "Male / Other",
                "पुरुष / अन्य",
                "पुरुष / इतर",
                "পুরুষ / অন্যান্য",
                "పురుషుడు / ఇతరులు",
                "ஆண் / பிறர்",
                "પુરુષ / અન્ય",
            ),
        },
    ),
    "is_indian_citizen": QuestionBankEntry(
        fact_key="is_indian_citizen",
        category="personal",
        preferred_control="boolean",
        prompts=_loc(
            "Are you an Indian citizen?",
            "क्या आप भारतीय नागरिक हैं?",
            "तुम्ही भारतीय नागरिक आहात का?",
            "আপনি কি একজন ভারতীয় নাগরিক?",
            "మీరు భారతీయ పౌరులేనా?",
            "நீங்கள் இந்திய குடிமகனா?",
            "શું તમે ભારતીય નાગરિક છો?",
        ),
        help_texts=_loc(
            "Central and state government benefit schemes require Indian citizenship.",
            "केंद्र और राज्य की सरकारी योजनाओं के लिए भारतीय नागरिकता आवश्यक है।",
            "केंद्र आणि राज्य शासनाच्या योजनांसाठी भारतीय नागरिकत्व आवश्यक असते.",
            "কেন্দ্রীয় ও রাজ্য সরকারি প্রকল্পের জন্য ভারতীয় নাগরিকত্ব প্রয়োজন।",
            "కేంద్ర మరియు రాష్ట్ర ప్రభుత్వ పథకాలకు భారతీయ పౌరసత్వం అవసరం.",
            "மத்திய மற்றும் மாநில அரசு திட்டங்களுக்கு இந்திய குடியுரிமை அவசியம்.",
            "કેન્દ્ર અને રાજ્ય સરકારની યોજનાઓ માટે ભારતીય નાગરિકત્વ જરૂરી છે.",
        ),
    ),

    # ------------------------------------------------------------------
    # 2. Residence & Domicile
    # ------------------------------------------------------------------
    "state_of_residence": QuestionBankEntry(
        fact_key="state_of_residence",
        category="residence",
        preferred_control="cards",
        prompts=_loc(
            "What is your current permanent state of residence?",
            "आपका वर्तमान स्थायी निवास राज्य कौन-सा है?",
            "तुमचे सध्याचे कायमस्वरूपी निवासाचे राज्य कोणते आहे?",
            "আপনার বর্তমান স্থায়ী বসবাসের রাজ্য কোনটি?",
            "మీ ప్రస్తుత శాశ్వత నివాస రాష్ట్రం ఏది?",
            "உங்கள் தற்போதைய நிரந்தர வசிப்பிட மாநிலம் எது?",
            "તમારું હાલનું કાયમી રહેઠાણનું રાજ્ય કયું છે?",
        ),
        help_texts=_loc(
            "State-run schemes require permanent domicile in that state; central schemes apply across India.",
            "राज्य योजनाओं के लिए उस राज्य का स्थायी निवास आवश्यक है; केंद्रीय योजनाएँ पूरे भारत में लागू हैं।",
            "राज्य योजनांसाठी संबंधित राज्याचे कायमचे वास्तव्य आवश्यक असते; केंद्रीय योजना संपूर्ण भारतात लागू आहेत.",
            "রাজ্য প্রকল্পের জন্য সেই রাজ্যের স্থায়ী বাসিন্দা হতে হবে; কেন্দ্রীয় প্রকল্প সারা ভারতে প্রযোজ্য।",
            "రాష్ట్ర పథకాలకు ఆ రాష్ట్ర శాశ్వత నివాసం అవసరం; కేంద్ర పథకాలు భారతదేశమంతటా వర్తిస్తాయి.",
            "மாநில திட்டங்களுக்கு அந்த மாநில நிரந்தர வசிப்பிடம் தேவை; மத்திய திட்டங்கள் இந்தியா முழுவதும் பொருந்தும்.",
            "રાજ્ય યોજનાઓ માટે તે રાજ્યનું કાયમી રહેઠાણ જરૂરી છે; કેન્દ્રીય યોજનાઓ સમગ્ર ભારતમાં લાગુ પડે છે.",
        ),
        option_labels={
            "MH": _loc("Maharashtra", "महाराष्ट्र", "महाराष्ट्र", "মহারাষ্ট্র", "మహారాష్ట్ర", "மகாராஷ்டிரா", "મહારાષ્ટ્ર"),
            "OTHER": _loc("Other State", "अन्य राज्य", "इतर राज्य", "অন্য রাজ্য", "ఇతర రాష్ట్రం", "பிற மாநிலம்", "અન્ય રાજ્ય"),
        },
    ),
    "residency_state": QuestionBankEntry(
        fact_key="residency_state",
        category="residence",
        preferred_control="cards",
        prompts=_loc(
            "What is your domicile state?",
            "आपका मूल निवास (डोमिसाइल) राज्य कौन-सा है?",
            "तुमचे अधिवास (डोमिसाइल) राज्य कोणते आहे?",
            "আপনার স্থায়ী আবাসিক রাজ্য কোনটি?",
            "మీ నివాస (డొమిసైల్) రాష్ట్రం ఏది?",
            "உங்கள் நிரந்தர வசிப்பிட மாநிலம் எது?",
            "તમારું ડોમિસાઇલ (રહેઠાણ) રાજ્ય કયું છે?",
        ),
        option_labels={
            "MH": _loc("Maharashtra", "महाराष्ट्र", "महाराष्ट्र", "মহারাষ্ট্র", "మహారాష్ట్ర", "மகாராஷ்டிரா", "મહારાષ્ટ્ર"),
            "OTHER": _loc("Other State", "अन्य राज्य", "इतर राज्य", "অন্য রাজ্য", "ఇతర రాష్ట్రం", "பிற மாநிலம்", "અન્ય રાજ્ય"),
        },
    ),
    "mh_residence_years": QuestionBankEntry(
        fact_key="mh_residence_years",
        category="residence",
        preferred_control="numeric",
        prompts=_loc(
            "For how many years have you been permanently residing in Maharashtra?",
            "आप महाराष्ट्र में कितने वर्षों से स्थायी रूप से निवास कर रहे हैं?",
            "तुम्ही महाराष्ट्रात किती वर्षांपासून कायमस्वरूपी वास्तव्य करत आहात?",
            "আপনি কত বছর ধরে মহারাষ্ট্রে স্থায়ীভাবে বসবাস করছেন?",
            "మీరు మహారాష్ట్రలో ఎన్ని సంవత్సరాలుగా శాశ్వతంగా నివసిస్తున్నారు?",
            "நீங்கள் மகாராஷ்டிராவில் எத்தனை ஆண்டுகளாக நிரந்தரமாக வசிக்கிறீர்கள்?",
            "તમે મહારાષ્ટ્રમાં કેટલા વર્ષોથી કાયમી વસવાટ કરો છો?",
        ),
        help_texts=_loc(
            "Maharashtra social pensions such as Shravan Bal and Sanjay Gandhi Niradhar require at least 15 years of residence.",
            "श्रावण बाळ और संजय गांधी निराधार जैसी महाराष्ट्र पेंशन योजनाओं के लिए कम से कम 15 वर्ष का निवास आवश्यक है।",
            "श्रावण बाळ आणि संजय गांधी निराधार सारख्या महाराष्ट्र पेन्शन योजनांसाठी किमान १५ वर्षांचे वास्तव्य आवश्यक आहे.",
            "শ্রাবণ বাল ও সঞ্জয় গান্ধী নিরাধারের মতো মহারাষ্ট্র পেনশন প্রকল্পের জন্য কমপক্ষে ১৫ বছরের বসবাস প্রয়োজন।",
            "శ్రవణ్ బాల్ మరియు సంజయ్ గాంధీ నిరాధార్ వంటి మహారాష్ట్ర పెన్షన్ పథకాలకు కనీసం 15 సంవత్సరాల నివాసం అవసరం.",
            "சிரவண் பால் மற்றும் சஞ்சய் காந்தி நிராதார் போன்ற மகாராஷ்டிரா ஓய்வூதியத் திட்டங்களுக்கு குறைந்தது 15 ஆண்டுகள் வசிப்பிடம் தேவை.",
            "શ્રવણ બાળ અને સંજય ગાંધી નિરાધાર જેવી મહારાષ્ટ્ર પેન્શન યોજનાઓ માટે ઓછામાં ઓછો ૧૫ વર્ષનો વસવાટ જરૂરી છે.",
        ),
    ),

    # ------------------------------------------------------------------
    # 3. Income & Household Economic Status
    # ------------------------------------------------------------------
    "family_annual_income_inr": QuestionBankEntry(
        fact_key="family_annual_income_inr",
        category="income",
        preferred_control="numeric",
        prompts=_loc(
            "What is your total annual family income from all sources (in INR)?",
            "सभी स्रोतों से आपकी कुल वार्षिक पारिवारिक आय (INR में) कितनी है?",
            "सर्व स्रोतांमधून तुमचे एकूण वार्षिक कौटुंबिक उत्पन्न (रुपयांत) किती आहे?",
            "সব উৎস মিলিয়ে আপনার পরিবারের মোট বার্ষিক আয় (টাকায়) কত?",
            "అన్ని వనరుల నుండి మీ మొత్తం వార్షిక కుటుంబ ఆదాయం (రూపాయలలో) ఎంత?",
            "அனைத்து ஆதாரங்களிலிருந்தும் உங்கள் குடும்பத்தின் மொத்த ஆண்டு வருமானம் (ரூபாயில்) எவ்வளவு?",
            "તમામ સ્ત્રોતોમાંથી તમારી કુલ વાર્ષિક કૌટુંબિક આવક (રૂપિયામાં) કેટલી છે?",
        ),
        help_texts=_loc(
            "Enter total yearly household income in Indian Rupees (e.g. 120000 for ₹1.2 Lakh).",
            "भारतीय रुपये में कुल वार्षिक पारिवारिक आय दर्ज करें (जैसे ₹1.2 लाख के लिए 120000)।",
            "रुपयांमध्ये एकूण वार्षिक कौटुंबिक उत्पन्न नोंदवा (उदा. ₹१.२ लाखासाठी 120000).",
            "ভারতীয় টাকায় পরিবারের মোট বার্ষিক আয় লিখুন (যেমন ₹১.২ লাখের জন্য 120000)।",
            "భారతీయ రూపాయలలో మొత్తం వార్షిక కుటుంబ ఆదాయాన్ని నమోదు చేయండి (ఉదా. ₹1.2 లక్షలకు 120000).",
            "இந்திய ரூபாயில் மொத்த ஆண்டு குடும்ப வருமானத்தை உள்ளிடவும் (எ.கா. ₹1.2 லட்சத்திற்கு 120000).",
            "ભારતીય રૂપિયામાં કુલ વાર્ષિક કૌટુંબિક આવક લખો (દા.ત. ₹૧.૨ લાખ માટે 120000).",
        ),
    ),
    "family_income_inr": QuestionBankEntry(
        fact_key="family_income_inr",
        category="income",
        preferred_control="numeric",
        prompts=_loc(
            "What is your total annual family income in INR?",
            "आपकी कुल वार्षिक पारिवारिक आय (INR में) कितनी है?",
            "तुमचे एकूण वार्षिक कौटुंबिक उत्पन्न (रुपयांत) किती आहे?",
            "আপনার পরিবারের মোট বার্ষিক আয় (টাকায়) কত?",
            "మీ మొత్తం వార్షిక కుటుంబ ఆదాయం (రూపాయలలో) ఎంత?",
            "உங்கள் குடும்பத்தின் மொத்த ஆண்டு வருமானம் (ரூபாயில்) எவ்வளவு?",
            "તમારી કુલ વાર્ષિક કૌટુંબિક આવક (રૂપિયામાં) કેટલી છે?",
        ),
    ),
    "net_family_annual_income_inr": QuestionBankEntry(
        fact_key="net_family_annual_income_inr",
        category="income",
        preferred_control="numeric",
        prompts=_loc(
            "What is your net annual family/parental income (in INR)?",
            "आपकी शुद्ध वार्षिक पारिवारिक/अभिभावक आय (INR में) कितनी है?",
            "तुमचे निव्वळ वार्षिक कौटुंबिक/पालकांचे उत्पन्न (रुपयांत) किती आहे?",
            "আপনার পরিবারের নিট বার্ষিক আয় (টাকায়) কত?",
            "మీ నికర వార్షిక కుటుంబ/తల్లిదండ్రుల ఆదాయం (రూపాయలలో) ఎంత?",
            "உங்கள் நிகர ஆண்டு குடும்ப/பெற்றோர் வருமானம் (ரூபாயில்) எவ்வளவு?",
            "તમારી ચોખ્ખી વાર્ષિક કૌટુંબિક/વાલી આવક (રૂપિયામાં) કેટલી છે?",
        ),
        help_texts=_loc(
            "Used for central scholarship / maternity income caps (e.g. PM-USP ₹4.5 Lakh net income limit).",
            "केंद्रीय छात्रवृत्ति/मातृत्व आय सीमा के लिए उपयोग किया जाता है (जैसे PM-USP ₹4.5 लाख शुद्ध आय सीमा)।",
            "केंद्रीय शिष्यवृत्ती/मातृत्व उत्पन्न मर्यादेसाठी वापरले जाते (उदा. PM-USP ₹४.५ लाख निव्वळ उत्पन्न मर्यादा).",
            "কেন্দ্রীয় বৃত্তি বা মাতৃত্বকালীন আয়ের সীমা যাচাইয়ের জন্য ব্যবহৃত হয়।",
            "కేంద్ర ఉపకారవేతనం / మాతృత్వ ఆదాయ పరిమితుల కోసం ఉపయోగించబడుతుంది.",
            "மத்திய கல்வி உதவித்தொகை / மகப்பேறு வருமான வரம்புகளுக்கு இது பயன்படுகிறது.",
            "કેન્દ્રીય શિષ્યવૃત્તિ / માતૃત્વ આવક મર્યાદા માટે ઉપયોગમાં લેવાય છે.",
        ),
    ),
    "is_bpl_household": QuestionBankEntry(
        fact_key="is_bpl_household",
        category="income",
        preferred_control="boolean",
        prompts=_loc(
            "Is your household listed under Below Poverty Line (BPL)?",
            "क्या आपका परिवार गरीबी रेखा से नीचे (BPL) सूचीबद्ध है?",
            "तुमचे कुटुंब दारिद्र्यरेषेखालील (BPL) यादीत समाविष्ट आहे का?",
            "আপনার পরিবার কি দারিদ্র্যসীমার নিচে (BPL) তালিকাভুক্ত?",
            "మీ కుటుంబం దారిద్య్ర రేఖకు దిగువన (BPL) జాబితాలో ఉందా?",
            "உங்கள் குடும்பம் வறுமைக்கோட்டிற்கு கீழ் (BPL) பட்டியலில் உள்ளதா?",
            "શું તમારું કુટુંબ ગરીબી રેખા નીચે (BPL) યાદીમાં નોંધાયેલ છે?",
        ),
        help_texts=_loc(
            "If yes, BPL households may qualify directly without meeting separate income thresholds in certain pension schemes.",
            "यदि हाँ, तो कुछ पेंशन योजनाओं में BPL परिवार अलग आय सीमा के बिना भी पात्र हो सकते हैं।",
            "होय असल्यास, काही निवृत्तीवेतन योजनांमध्ये BPL कुटुंबे स्वतंत्र उत्पन्न मर्यादेशिवाय पात्र ठरू शकतात.",
            "হ্যাঁ হলে, কিছু পেনশন প্রকল্পে BPL পরিবার আলাদা আয়ের সীমা ছাড়াই যোগ্য হতে পারে।",
            "అవును అయితే, కొన్ని పెన్షన్ పథకాలలో BPL కుటుంబాలు ప్రత్యేక ఆదాయ పరిమితి లేకుండానే అర్హత పొందవచ్చు.",
            "ஆம் எனில், சில ஓய்வூதியத் திட்டங்களில் BPL குடும்பங்கள் தனி வருமான வரம்பு இன்றி தகுதி பெறலாம்.",
            "જો હા, તો કેટલીક પેન્શન યોજનાઓમાં BPL કુટુંબો અલગ આવક મર્યાદા વિના પાત્ર થઈ શકે છે.",
        ),
    ),
    "family_has_income_tax_payer": QuestionBankEntry(
        fact_key="family_has_income_tax_payer",
        category="income",
        preferred_control="boolean",
        prompts=_loc(
            "Is any member of your family an income tax payer?",
            "क्या आपके परिवार का कोई सदस्य आयकर दाता है?",
            "तुमच्या कुटुंबातील कोणताही सदस्य आयकर दाता आहे का?",
            "আপনার পরিবারের কোনো সদস্য কি আয়কর দাতা?",
            "మీ కుటుంబంలోని ఎవరైనా ఆదాయపు పన్ను చెల్లింపుదారులా?",
            "உங்கள் குடும்பத்தில் யாரேனும் வருமான வரி செலுத்துபவரா?",
            "શું તમારા કુટુંબનો કોઈ સભ્ય આવકવેરો ભરનાર છે?",
        ),
    ),
    "family_owns_non_tractor_four_wheeler": QuestionBankEntry(
        fact_key="family_owns_non_tractor_four_wheeler",
        category="income",
        preferred_control="boolean",
        prompts=_loc(
            "Does your family own a four-wheeler vehicle (excluding tractors)?",
            "क्या आपके परिवार के पास (ट्रैक्टर को छोड़कर) कोई चार पहिया वाहन है?",
            "तुमच्या कुटुंबाकडे (ट्रॅक्टर वगळता) चारचाकी वाहन आहे का?",
            "আপনার পরিবারের কি (ট্র্যাক্টর ছাড়া) কোনো চার চাকার গাড়ি আছে?",
            "మీ కుటుంబానికి (ట్రాక్టర్ కాకుండా) నాలుగు చక్రాల వాహనం ఉందా?",
            "உங்கள் குடும்பத்தில் (டிராக்டர் தவிர) நான்கு சக்கர வாகனம் உள்ளதா?",
            "શું તમારા કુટુંબ પાસે (ટ્રેક્ટર સિવાય) કોઈ ચાર પૈડાનું વાહન છે?",
        ),
    ),

    # ------------------------------------------------------------------
    # 4. Social Category, Disability & Family / Maternity
    # ------------------------------------------------------------------
    "applicant_category": QuestionBankEntry(
        fact_key="applicant_category",
        category="social_family",
        preferred_control="cards",
        prompts=_loc(
            "Which admission / social category applies to you?",
            "आप पर कौन-सी प्रवेश / सामाजिक श्रेणी लागू होती है?",
            "तुम्हाला कोणती प्रवेश / सामाजिक प्रवर्ग श्रेणी लागू होते?",
            "আপনার ক্ষেত্রে কোন ভর্তি বা সামাজিক বিভাগ প্রযোজ্য?",
            "మీకు ఏ ప్రవేశ / సామాజিক వర్గం వర్తిస్తుంది?",
            "உங்களுக்கு எந்த சேர்க்கை / சமூகப் பிரிவு பொருந்தும்?",
            "તમને કઈ પ્રવેશ / સામાજિક શ્રેણી લાગુ પડે છે?",
        ),
        option_labels={
            "OPEN": _loc("General (Open)", "सामान्य (Open)", "खुला प्रवर्ग (Open)", "সাধারণ (Open)", "జనరల్ (Open)", "பொதுப் பிரிவு (Open)", "જનરલ (Open)"),
            "EWS": _loc("EWS", "EWS (आर्थिक रूप से कमजोर)", "EWS (आर्थिकदृष्ट्या दुर्बल)", "EWS", "EWS", "EWS", "EWS"),
            "SEBC": _loc("SEBC", "SEBC", "SEBC", "SEBC", "SEBC", "SEBC", "SEBC"),
            "RESERVED_OTHER": _loc(
                "SC / ST / OBC / VJNT / SBC",
                "SC / ST / OBC / VJNT / SBC",
                "SC / ST / OBC / VJNT / SBC",
                "SC / ST / OBC / VJNT / SBC",
                "SC / ST / OBC / VJNT / SBC",
                "SC / ST / OBC / VJNT / SBC",
                "SC / ST / OBC / VJNT / SBC",
            ),
        },
    ),
    "has_disability": QuestionBankEntry(
        fact_key="has_disability",
        category="social_family",
        preferred_control="boolean",
        prompts=_loc(
            "Does the applicant have a certified disability?",
            "क्या आवेदक के पास प्रमाणित दिव्यांगता है?",
            "अर्जदाराकडे प्रमाणित दिव्यांगत्व आहे का?",
            "আবেদনকারীর কি প্রত্যয়িত প্রতিবন্ধকতা রয়েছে?",
            "దరఖాస్తుదారునికి ధృవీకరించబడిన వైకల్యం ఉందా?",
            "விண்ணப்பதாரருக்கு சான்றளிக்கப்பட்ட மாற்றுத்திறன் உள்ளதா?",
            "શું અરજદાર પાસે પ્રમાણિત દિવ્યાંગતા છે?",
        ),
    ),
    "marital_category": QuestionBankEntry(
        fact_key="marital_category",
        category="social_family",
        preferred_control="select",
        prompts=_loc(
            "Which family or marital eligibility status applies to you?",
            "आप पर कौन-सी पारिवारिक या वैवाहिक पात्रता स्थिति लागू होती है?",
            "तुम्हाला कोणती कौटुंबिक किंवा वैवाहिक पात्रता स्थिती लागू होते?",
            "আপনার ক্ষেত্রে কোন পারিবারিক বা বৈবাহিক যোগ্যতা প্রযোজ্য?",
            "మీకు ఏ కుటుంబ లేదా వైవాహిక అర్హత స్థితి వర్తిస్తుంది?",
            "உங்களுக்கு எந்த குடும்ப அல்லது திருமணத் தகுதி நிலை பொருந்தும்?",
            "તમને કઈ કૌટુંબિક અથવા વૈવાહિક પાત્રતા સ્થિતિ લાગુ પડે છે?",
        ),
        option_labels={
            "married": _loc("Married", "विवाहित", "विवाहित", "বিবাহিত", "వివాహిత", "திருமணமானவர்", "પરિણીત"),
            "widowed": _loc("Widowed", "विधवा", "विधवा", "বিধবা", "వితంతువు", "விதவை", "વિધવા"),
            "divorced": _loc("Divorced", "तलाकशुदा", "घटस्फोटित", "তালাকপ্রাপ্ত", "విడాకులు తీసుకున్నవారు", "விவாகரத்தானவர்", "છૂટાછેડા લીધેલ"),
            "abandoned_destitute": _loc("Abandoned / Destitute", "परित्यक्ता / निराश्रित", "परित्यक्ता / निराधार", "পরিত্যক্তা / নিঃস্ব", "వదిలివేయబడిన / నిరాశ్రయ", "கைவிடப்பட்ட / ஆதரவற்றவர்", "ત્યજી દેવાયેલ / નિરાધાર"),
            "single_unmarried_allowed": _loc("One Unmarried Woman in Family", "परिवार में एक अविवाहित महिला", "कुटुंबातील एक अविवाहित महिला", "পরিবারের একজন অবিবাহিত মহিলা", "కుటుంబంలో ఒక అవివాహిత మహిళ", "குடும்பத்தில் ஒரு திருமணமாகாத பெண்", "કુટુંબમાં એક અપરિણીત મહિલા"),
            "second_unmarried_ineligible": _loc("Additional Unmarried Member (Excluded)", "अतिरिक्त अविवाहित सदस्य (पात्र नहीं)", "अतिरिक्त अविवाहित सदस्य (अपात्र)", "অতিরিক্ত অবিবাহিত সদস্য (অযোগ্য)", "అదనపు అవివాహిత సభ్యురాలు (అనర్హులు)", "கூடுதல் திருமணமாகாத உறுப்பினர் (தகுதியற்றவர்)", "વધારાના અપરિણીત સભ્ય (અપાત્ર)"),
        },
    ),
    "maternity_status": QuestionBankEntry(
        fact_key="maternity_status",
        category="social_family",
        preferred_control="cards",
        prompts=_loc(
            "What is your current pregnancy or motherhood status?",
            "आपकी वर्तमान गर्भावस्था या मातृत्व स्थिति क्या है?",
            "तुमची सध्याची गर्भधारणा किंवा मातृत्व स्थिती काय आहे?",
            "আপনার বর্তমান গর্ভাবস্থা বা মাতৃত্বের অবস্থা কী?",
            "మీ ప్రస్తుత గర్భధారణ లేదా మాతృత్వ స్థితి ఏమిటి?",
            "உங்கள் தற்போதைய கர்ப்பம் அல்லது தாய்மை நிலை என்ன?",
            "તમારી હાલની ગર્ભાવસ્થા અથવા માતૃત્વ સ્થિતિ શું છે?",
        ),
        option_labels={
            "pregnant": _loc("Pregnant Woman", "गर्भवती महिला", "गर्भवती महिला", "গর্ভবতী মহিলা", "గర్భిణీ స్త్రీ", "கர்ப்பிணிப் பெண்", "ગર્ભવતી મહિલા"),
            "lactating": _loc("Lactating Mother", "स्तनपान कराने वाली माता", "स्तनपान करणारी माता", "স্তন্যদানকারী মা", "పాలిచ్చే తల్లి", "பாலூட்டும் தாய்", "સ્તનપાન કરાવતી માતા"),
            "not_applicable": _loc("Neither Pregnant nor Lactating", "न गर्भवती और न ही स्तनपान कराने वाली", "गर्भवती किंवा स्तनपान करणारी नाही", "গর্ভবতী বা স্তন্যদানকারী নন", "గర్భిణీ కాదు మరియు పాలిచ్చే తల్లి కాదు", "கர்ப்பிணியும் அல்ல பாலூட்டும் தாயும் அல்ல", "ગર્ભવતી કે સ્તનપાન કરાવતી નથી"),
        },
    ),
    "child_birth_order": QuestionBankEntry(
        fact_key="child_birth_order",
        category="social_family",
        preferred_control="numeric",
        prompts=_loc(
            "Which living child order is this pregnancy or delivery (1st or 2nd)?",
            "यह गर्भावस्था या प्रसव किस क्रम का जीवित शिशु है (पहला या दूसरा)?",
            "ही गर्भधारणा किंवा प्रसूती कितव्या जिवंत अपत्याची आहे (१ ले किंवा २ रे)?",
            "এই গর্ভাবস্থা বা প্রসব কততম জীবিত সন্তানের (১ম বা ২য়)?",
            "ఈ గర్భధారణ లేదా ప్రసవం ఎన్నవ సజీవ సంతానం (1వ లేదా 2వ)?",
            "இந்த கர்ப்பம் அல்லது பிரசவம் எத்தனையாவது உயிருள்ள குழந்தை (1வது அல்லது 2வது)?",
            "આ ગર્ભાવસ્થા અથવા પ્રસૂતિ કેટલામાં જીવંત બાળકની છે (૧લું કે ૨જું)?",
        ),
    ),
    "second_child_is_girl": QuestionBankEntry(
        fact_key="second_child_is_girl",
        category="social_family",
        preferred_control="boolean",
        prompts=_loc(
            "If applying for a 2nd child, is the child a girl (or twins/triplets with at least 1 girl)?",
            "यदि दूसरे बच्चे के लिए आवेदन कर रहे हैं, तो क्या शिशु बालिका है (या कम से कम 1 बालिका वाले जुड़वाँ)?",
            "दुसऱ्या अपत्यासाठी अर्ज करत असल्यास, ते अपत्य मुलगी आहे का (किंवा किमान १ मुलगी असलेली जुळी)?",
            "দ্বিতীয় সন্তানের জন্য আবেদন করলে, সন্তানটি কি কন্যাশিশু (বা অন্তত ১টি কন্যাশিশুসহ যমজ)?",
            "రెండవ బిడ్డ కోసం దరఖాస్తు చేస్తుంటే, ఆ బిడ్డ ఆడపిల్లేనా (లేదా కనీసం 1 ఆడపిల్ల ఉన్న కవలలా)?",
            "2வது குழந்தைக்கு விண்ணப்பித்தால், அக்குழந்தை பெண் குழந்தையா (அல்லது குறைந்தது 1 பெண் குழந்தை கொண்ட இரட்டையரா)?",
            "જો બીજા બાળક માટે અરજી કરતા હોવ, તો શું બાળક દીકરી છે (અથவா ઓછામાં ઓછી ૧ દીકરી સાથે જોડિયા)?",
        ),
    ),
    "pmmvy_vulnerability_group": QuestionBankEntry(
        fact_key="pmmvy_vulnerability_group",
        category="social_family",
        preferred_control="select",
        prompts=_loc(
            "Which PMMVY 2.0 socio-economic category applies to you?",
            "आप पर कौन-सी PMMVY 2.0 सामाजिक-आर्थिक श्रेणी लागू होती है?",
            "तुम्हाला कोणती PMMVY 2.0 सामाजिक-आर्थिक श्रेणी लागू होते?",
            "আপনার ক্ষেত্রে কোন PMMVY 2.0 আর্থ-সামাজিক বিভাগ প্রযোজ্য?",
            "మీకు ఏ PMMVY 2.0 సామాజిక-ఆర్థిక వర్గం వర్తిస్తుంది?",
            "உங்களுக்கு எந்த PMMVY 2.0 சமூக-பொருளாதார பிரிவு பொருந்தும்?",
            "તમને કઈ PMMVY 2.0 સામાજિક-આર્થિક શ્રેણી લાગુ પડે છે?",
        ),
        option_labels={
            "sc_st": _loc("SC / ST", "SC / ST", "SC / ST", "SC / ST", "SC / ST", "SC / ST", "SC / ST"),
            "divyangjan": _loc("Divyangjan (PwD)", "दिव्यांगजन (PwD)", "दिव्यांगजन (PwD)", "দিব্যাঙ্গজন (PwD)", "దివ్యాంగులు (PwD)", "மாற்றுத்திறனாளி (PwD)", "દિવ્યાંગજન (PwD)"),
            "bpl_pmjay_eshram": _loc("BPL / Ayushman PMJAY / e-Shram", "BPL / आयुष्मान PMJAY / ई-श्रम", "BPL / आयुष्मान PMJAY / ई-श्रम", "BPL / আয়ুষ্মান PMJAY / ই-শ্রম", "BPL / ఆయుష్మాన్ PMJAY / ఈ-శ్రమ్", "BPL / ஆயுஷ்மான் PMJAY / இ-ஷ்ரம்", "BPL / આયુષ્માન PMJAY / ઈ-શ્રમ"),
            "pmkisan_mgnrega": _loc("PM-KISAN / MGNREGA Card", "PM-KISAN / मनरेगा कार्ड", "PM-KISAN / मनरेगा कार्ड", "PM-KISAN / মনরেগা কার্ড", "PM-KISAN / MGNREGA కార్డు", "PM-KISAN / MGNREGA அட்டை", "PM-KISAN / મનરેગા કાર્ડ"),
            "aww_awh_asha": _loc("AWW / AWH / ASHA Worker", "आंगनवाड़ी / आशा कार्यकर्ता", "अंगणवाडी / आशा सेविका", "অঙ্গনওয়াড়ি / আশা কর্মী", "అంగన్‌వాడీ / ఆశా కార్యకర్త", "அங்கன்வாடி / ஆஷா பணியாளர்", "આંગણવાડી / આશા કાર્યકર"),
            "income_verified_other": _loc("Qualifying via Net Income < INR 8 Lakh", "शुद्ध आय < ₹8 लाख के आधार पर पात्र", "निव्वळ उत्पन्न < ₹८ लाख द्वारे पात्र", "নিট আয় < ₹৮ লাখের মাধ্যমে যোগ্য", "నికర ఆదాయం < ₹8 లక్షల ద్వారా అర్హత", "நிகர வருமானம் < ₹8 லட்சம் மூலம் தகுதி", "ચોખ્ખી આવક < ₹૮ લાખ દ્વારા પાત્ર"),
        },
    ),
    "family_eligible_child_rank": QuestionBankEntry(
        fact_key="family_eligible_child_rank",
        category="social_family",
        preferred_control="numeric",
        prompts=_loc(
            "Which child number in the family are you (scholarship applies to first two children)?",
            "आप परिवार में किस क्रम के बच्चे हैं (छात्रवृत्ति पहले दो बच्चों पर लागू होती है)?",
            "तुम्ही कुटुंबातील कितवे अपत्य आहात (शिष्यवृत्ती पहिल्या दोन अपत्यांना लागू होते)?",
            "আপনি পরিবারের কততম সন্তান (বৃত্তি প্রথম দুই সন্তানের জন্য প্রযোজ্য)?",
            "మీరు కుటుంబంలో ఎన్నవ సంతానం (ఉపకారవేతనం మొదటి ఇద్దరు పిల్లలకు వర్తిస్తుంది)?",
            "நீங்கள் குடும்பத்தில் எத்தனையாவது குழந்தை (உதவித்தொகை முதல் இரண்டு குழந்தைகளுக்கு பொருந்தும்)?",
            "તમે કુટુંબમાં કેટલામાં સંતાન છો (શિષ્યવૃત્તિ પ્રથમ બે બાળકોને લાગુ પડે છે)?",
        ),
    ),

    # ------------------------------------------------------------------
    # 5. Education & Academic Records
    # ------------------------------------------------------------------
    "application_type": QuestionBankEntry(
        fact_key="application_type",
        category="education",
        preferred_control="cards",
        prompts=_loc(
            "Is this a Fresh or Renewal scholarship application?",
            "क्या यह नया (Fresh) या नवीनीकरण (Renewal) छात्रवृत्ति आवेदन है?",
            "हा नवीन (Fresh) की नूतनीकरण (Renewal) शिष्यवृत्ती अर्ज आहे?",
            "এটি কি নতুন (Fresh) নাকি নবায়ন (Renewal) বৃত্তির আবেদন?",
            "ఇది కొత్త (Fresh) లేదా పునరుద్ధరణ (Renewal) ఉపకారవేతన దరఖాస్తునా?",
            "இது புதிய (Fresh) அல்லது புதுப்பித்தல் (Renewal) உதவித்தொகை விண்ணப்பமா?",
            "શું આ નવી (Fresh) કે નવીકરણ (Renewal) શિષ્યવૃત્તિ અરજી છે?",
        ),
        option_labels={
            "fresh": _loc("Fresh", "नया (Fresh)", "नवीन (Fresh)", "নতুন (Fresh)", "కొత్త (Fresh)", "புதியது (Fresh)", "નવું (Fresh)"),
            "renewal": _loc("Renewal", "नवीनीकरण (Renewal)", "नूतनीकरण (Renewal)", "নবায়ন (Renewal)", "పునరుద్ధరణ (Renewal)", "புதுப்பித்தல் (Renewal)", "નવીકરણ (Renewal)"),
        },
    ),
    "course_mode": QuestionBankEntry(
        fact_key="course_mode",
        category="education",
        preferred_control="cards",
        prompts=_loc(
            "Which course mode are you enrolled in?",
            "आप किस पाठ्यक्रम मोड में नामांकित हैं?",
            "तुम्ही कोणत्या अभ्यासक्रम प्रकारात प्रवेश घेतला आहे?",
            "আপনি কোন কোর্স পদ্ধতিতে ভর্তি হয়েছেন?",
            "మీరు ఏ కోర్సు విధానంలో నమోదయ్యారు?",
            "நீங்கள் எந்தப் படிப்பு முறையில் சேர்ந்துள்ளீர்கள்?",
            "તમે કયા અભ્યાસક્રમ મોડમાં નોંધાયેલા છો?",
        ),
        option_labels={
            "regular_degree": _loc(
                "Regular Full-Time UG/PG Degree",
                "नियमित पूर्णकालिक UG/PG डिग्री",
                "नियमित पूर्णवेळ UG/PG पदवी",
                "নিয়মিত পূর্ণকালীন UG/PG ডিগ্রি",
                "రెగ్యులర్ ఫుల్-టైమ్ UG/PG డిగ్రీ",
                "முழுநேர UG/PG பட்டப்படிப்பு",
                "નિયમિત પૂર્ણ-સમય UG/PG ડિગ્રી",
            ),
            "distance_or_diploma": _loc(
                "Correspondence / Distance / Diploma",
                "पत्राचार / दूरस्थ / डिप्लोमा",
                "पत्रव्यवहार / दूरस्थ / पदविका",
                "করসপন্ডেন্স / দূরশিক্ষা / ডিপ্লোমা",
                "కరస్పాండెన్స్ / దూరవిద్య / డిప్లొమా",
                "தொலைதூரக் கல்வி / டிப்ளமோ",
                "પત્રવ્યવહાર / દૂરસ્થ / ડિપ્લોમા",
            ),
        },
    ),
    "admission_mode": QuestionBankEntry(
        fact_key="admission_mode",
        category="education",
        preferred_control="cards",
        prompts=_loc(
            "How was your regular full-time course admission secured?",
            "आपके नियमित पूर्णकालिक पाठ्यक्रम में प्रवेश किस माध्यम से हुआ है?",
            "तुमच्या नियमित पूर्णवेळ अभ्यासक्रमाचा प्रवेश कोणत्या प्रक्रियेने झाला आहे?",
            "আপনার নিয়মিত পূর্ণকালীন কোর্সে ভর্তি কীভাবে হয়েছে?",
            "మీ రెగ్యులర్ ఫుల్-టైమ్ కోర్సు ప్రవేశం ఎలా జరిగింది?",
            "உங்கள் முழுநேரப் படிப்பில் சேர்க்கை எவ்வாறு நடைபெற்றது?",
            "તમારા નિયમિત પૂર્ણ-સમયના અભ્યાસક્રમમાં પ્રવેશ કેવી રીતે થયો?",
        ),
        option_labels={
            "CAP": _loc(
                "CAP Regular Full-Time Admission",
                "CAP नियमित पूर्णकालिक प्रवेश",
                "CAP नियमित पूर्णवेळ प्रवेश",
                "CAP নিয়মিত পূর্ণকালীন ভর্তি",
                "CAP రెగ్యులర్ ఫుల్-టైమ్ ప్రవేశం",
                "CAP முழுநேர சேர்க்கை",
                "CAP નિયમિત પૂર્ણ-સમય પ્રવેશ",
            ),
            "MANAGEMENT_OR_DISTANCE": _loc(
                "Management Quota / Part-Time / Distance",
                "मैनेजमेंट कोटा / अंशकालिक / दूरस्थ",
                "मॅनेजमेंट कोटा / अर्धवेळ / दूरस्थ",
                "ম্যানেজমেন্ট কোটা / আংশিক / দূরশিক্ষা",
                "మేనేజ్‌మెంట్ కోటా / పార్ట్-టైమ్ / దూరవిద్య",
                "மேனேஜ்மென்ட் ஒதுக்கீடு / பகுதிநேர / தொலைதூரக் கல்வி",
                "મેનેજમેન્ટ ક્વોટા / પાર્ટ-ટાઇમ / દૂરસ્થ",
            ),
        },
    ),
    "class_12_above_80th_percentile": QuestionBankEntry(
        fact_key="class_12_above_80th_percentile",
        category="education",
        preferred_control="boolean",
        prompts=_loc(
            "Did you score above the 80th percentile in your Class XII board exam stream?",
            "क्या आपने कक्षा XII बोर्ड परीक्षा में अपने संकाय के 80वें पर्सेंटाइल से अधिक अंक प्राप्त किए हैं?",
            "तुम्ही इयत्ता १२ वी बोर्ड परीक्षेत तुमच्या शाखेतील ८० व्या पर्सेंटाइलपेक्षा जास्त गुण मिळवले आहेत का?",
            "আপনি কি দ্বাদশ শ্রেণির বোর্ড পরীক্ষায় আপনার শাখায় ৮০তম পার্সেন্টাইলের উপরে নম্বর পেয়েছেন?",
            "మీరు 12వ తరగతి బోర్డు పరీక్షలో మీ విభాగంలో 80వ పర్సంటైల్ కంటే ఎక్కువ సాధించారా?",
            "12ஆம் வகுப்பு பொதுத் தேர்வில் உங்கள் பிரிவில் 80வது சதவீதத்திற்கு மேல் மதிப்பெண் பெற்றீர்களா?",
            "શું તમે ધોરણ ૧૨ બોર્ડની પરીક્ષામાં તમારા પ્રવાહમાં ૮૦મા પર્સન્ટાઇલથી વધુ ગુણ મેળવ્યા છે?",
        ),
    ),
    "gap_year_after_class_12": QuestionBankEntry(
        fact_key="gap_year_after_class_12",
        category="education",
        preferred_control="boolean",
        prompts=_loc(
            "Did you take any gap year after passing Class XII?",
            "क्या आपने कक्षा XII उत्तीर्ण करने के बाद कोई अंतराल (गैप ईयर) लिया था?",
            "इयत्ता १२ वी उत्तीर्ण झाल्यानंतर तुम्ही कोणताही गॅप घेतला होता का?",
            "দ্বাদশ শ্রেণি পাশ করার পর আপনি কি কোনো গ্যাপ ইয়ার নিয়েছিলেন?",
            "12వ తరగతి ఉత్తీర్ణత తర్వాత మీరు ఏదైనా గ్యాప్ ఇయర్ తీసుకున్నారా?",
            "12ஆம் வகுப்பு தேர்ச்சிக்குப் பிறகு இடைவெளி ஆண்டு எடுத்துக்கொண்டீர்களா?",
            "ધોરણ ૧૨ પાસ કર્યા પછી શું તમે કોઈ ગેપ વર્ષ લીધું હતું?",
        ),
    ),
    "has_education_gap": QuestionBankEntry(
        fact_key="has_education_gap",
        category="education",
        preferred_control="boolean",
        prompts=_loc(
            "Have you had an academic gap year prior to this course?",
            "क्या इस पाठ्यक्रम से पहले आपकी पढ़ाई में कोई अंतराल (गैप ईयर) रहा है?",
            "या अभ्यासक्रमापूर्वी तुमच्या शिक्षणात कोणताही गॅप होता का?",
            "এই কোর্সের আগে আপনার শিক্ষাজীবনে কি কোনো গ্যাপ ছিল?",
            "ఈ కోర్సుకు ముందు మీ విద్యాభ్యాసంలో ఏదైనా గ్యాప్ ఉందా?",
            "இந்தப் படிப்பிற்கு முன் உங்கள் கல்வியில் இடைவெளி இருந்ததா?",
            "શું આ અભ્યાસક્રમ પહેલાં તમારા અભ્યાસમાં કોઈ ગેપ રહ્યો છે?",
        ),
    ),
    "previous_exam_passed": QuestionBankEntry(
        fact_key="previous_exam_passed",
        category="education",
        preferred_control="boolean",
        prompts=_loc(
            "Have you passed the previous qualifying/academic year examination?",
            "क्या आपने पिछली अर्हक / शैक्षणिक वर्ष की परीक्षा उत्तीर्ण की है?",
            "तुम्ही मागील पात्रता / शैक्षणिक वर्षाची परीक्षा उत्तीर्ण केली आहे का?",
            "আপনি কি পূর্ববর্তী যোগ্যতা/শিক্ষাবর্ষের পরীক্ষায় উত্তীর্ণ হয়েছেন?",
            "మీరు మునుపటి అర్హత / విద్యా సంవత్సర పరీక్షలో ఉత్తీర్ణులయ్యారా?",
            "முந்தைய தகுதி / கல்வியாண்டு தேர்வில் தேர்ச்சி பெற்றுள்ளீர்களா?",
            "શું તમે અગાઉના લાયકાત / શૈક્ષણિક વર્ષની પરીક્ષા પાસ કરી છે?",
        ),
    ),
    "annual_exam_percentage": QuestionBankEntry(
        fact_key="annual_exam_percentage",
        category="education",
        preferred_control="numeric",
        prompts=_loc(
            "What percentage did you secure in the previous annual college examination (Renewal)?",
            "पिछली वार्षिक कॉलेज परीक्षा में आपने कितने प्रतिशत अंक प्राप्त किए (नवीनीकरण)?",
            "मागील वार्षिक महाविद्यालयीन परीक्षेत तुम्हाला किती टक्के गुण मिळाले (नूतनीकरण)?",
            "পূর্ববর্তী বার্ষিক কলেজ পরীক্ষায় আপনি কত শতাংশ নম্বর পেয়েছেন (নবায়ন)?",
            "మునుపటి వార్షిక కళాశాల పరీక్షలో మీరు ఎంత శాతం సాధించారు (పునరుద్ధరణ)?",
            "முந்தைய ஆண்டு கல்லூரித் தேர்வில் எத்தனை சதவீதம் பெற்றீர்கள் (புதுப்பித்தல்)?",
            "અગાઉની વાર્ષિક કોલેજ પરીક્ષામાં તમે કેટલા ટકા મેળવ્યા હતા (નવીકરણ)?",
        ),
    ),
    "college_attendance_percentage": QuestionBankEntry(
        fact_key="college_attendance_percentage",
        category="education",
        preferred_control="numeric",
        prompts=_loc(
            "What is your verified college attendance percentage (Renewal)?",
            "आपकी सत्यापित कॉलेज उपस्थिति का प्रतिशत कितना है (नवीनीकरण)?",
            "तुमची प्रमाणित महाविद्यालयीन उपस्थिती किती टक्के आहे (नूतनीकरण)?",
            "আপনার যাচাইকৃত কলেজের উপস্থিতির হার কত শতাংশ (নবায়ন)?",
            "మీ ధృవీకరించబడిన కళాశాల హాజరు శాతం ఎంత (పునరుద్ధరణ)?",
            "உங்கள் சரிபார்க்கப்பட்ட கல்லூரி வருகை சதவீதம் என்ன (புதுப்பித்தல்)?",
            "તમારી ચકાસાયેલ કોલેજ હાજરીની ટકાવારી કેટલી છે (નવીકરણ)?",
        ),
    ),

    # ------------------------------------------------------------------
    # 6. Employment, Banking, Energy & Domain-Specific Criteria
    # ------------------------------------------------------------------
    "regular_govt_or_psu_employee": QuestionBankEntry(
        fact_key="regular_govt_or_psu_employee",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Are you in regular employment with Central/State Govt or a PSU?",
            "क्या आप केंद्र/राज्य सरकार या किसी सार्वजनिक उपक्रम (PSU) में नियमित कर्मचारी हैं?",
            "तुम्ही केंद्र/राज्य शासन किंवा सार्वजनिक उपक्रमात (PSU) नियमित कर्मचारी आहात का?",
            "আপনি কি কেন্দ্রীয়/রাজ্য সরকার বা কোনো রাষ্ট্রায়ত্ত সংস্থার (PSU) নিয়মিত কর্মী?",
            "మీరు కేంద్ర/రాష్ట్ర ప్రభుత్వం లేదా PSUలో రెగ్యులర్ ఉద్యోగిగా ఉన్నారా?",
            "நீங்கள் மத்திய/மாநில அரசு அல்லது பொதுத்துறை நிறுவனத்தில் (PSU) நிரந்தரப் பணியாளரா?",
            "શું તમે કેન્દ્ર/રાજ્ય સરકાર અથવા PSU માં નિયમિત કર્મચારી છો?",
        ),
    ),
    "family_has_govt_employee_or_pensioner": QuestionBankEntry(
        fact_key="family_has_govt_employee_or_pensioner",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Is any family member a regular government/PSU employee or pensioner?",
            "क्या आपके परिवार का कोई सदस्य नियमित सरकारी/PSU कर्मचारी या पेंशनभोगी है?",
            "तुमच्या कुटुंबातील कोणी नियमित शासकीय/PSU कर्मचारी किंवा निवृत्तीवेतनधारक आहे का?",
            "আপনার পরিবারের কোনো সদস্য কি নিয়মিত সরকারি/PSU কর্মী বা পেনশনভোগী?",
            "మీ కుటుంబంలో ఎవరైనా రెగ్యులర్ ప్రభుత్వ/PSU ఉద్యోగి లేదా పెన్షనర్ ఉన్నారా?",
            "உங்கள் குடும்பத்தில் யாரேனும் நிரந்தர அரசு/PSU பணியாளர் அல்லது ஓய்வூதியதாரரா?",
            "શું તમારા કુટુંબનો કોઈ સભ્ય નિયમિત સરકારી/PSU કર્મચારી કે પેન્શનર છે?",
        ),
    ),
    "receiving_other_scheme_over_1500_inr": QuestionBankEntry(
        fact_key="receiving_other_scheme_over_1500_inr",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Are you receiving ₹1,500/month or more from another government scheme?",
            "क्या आप किसी अन्य सरकारी योजना से ₹1,500 प्रति माह या उससे अधिक लाभ ले रही हैं?",
            "तुम्ही इतर कोणत्याही शासकीय योजनेतून दरमहा ₹१,५०० किंवा त्याहून अधिक लाभ घेत आहात का?",
            "আপনি কি অন্য কোনো সরকারি প্রকল্প থেকে মাসে ₹১,৫০০ বা তার বেশি পাচ্ছেন?",
            "మీరు మరొక ప్రభుత్వ పథకం నుండి నెలకు ₹1,500 లేదా అంతకంటే ఎక్కువ పొందుతున్నారా?",
            "மற்றொரு அரசுத் திட்டத்திலிருந்து மாதம் ₹1,500 அல்லது அதற்கு மேல் பெறுகிறீர்களா?",
            "શું તમે અન્ય કોઈ સરકારી યોજનામાંથી દર મહિને ₹૧,૫૦૦ કે તેથી વધુ મેળવો છો?",
        ),
    ),
    "receiving_other_govt_scholarship": QuestionBankEntry(
        fact_key="receiving_other_govt_scholarship",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Are you receiving any other scholarship or fee reimbursement scheme?",
            "क्या आप किसी अन्य छात्रवृत्ति या शुल्क प्रतिपूर्ति योजना का लाभ ले रहे हैं?",
            "तुम्ही इतर कोणत्याही शिष्यवृत्ती किंवा शुल्क प्रतिपूर्ती योजनेचा लाभ घेत आहात का?",
            "আপনি কি অন্য কোনো বৃত্তি বা ফি ফেরতের সুবিধা পাচ্ছেন?",
            "మీరు మరేదైనా ఉపకారవేతనం లేదా ఫీజు రీయింబర్స్‌మెంట్ పొందుతున్నారా?",
            "நீங்கள் வேறு ஏதேனும் கல்வி உதவித்தொகை அல்லது கட்டணத் திரும்பப் பெறுதல் பெறுகிறீர்களா?",
            "શું તમે અન્ય કોઈ શિષ્યવૃત્તિ કે ફી વળતર યોજનાનો લાભ મેળવી રહ્યા છો?",
        ),
    ),
    "receiving_other_statutory_maternity_benefit": QuestionBankEntry(
        fact_key="receiving_other_statutory_maternity_benefit",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Are you already receiving matching maternity benefits under another law?",
            "क्या आप पहले से किसी अन्य कानून के तहत समान मातृत्व लाभ प्राप्त कर रही हैं?",
            "तुम्ही आधीच इतर कोणत्याही कायद्यांतर्गत समान मातृत्व लाभ घेत आहात का?",
            "আপনি কি ইতিমধ্যেই অন্য কোনো আইনের অধীনে অনুরূপ মাতৃত্বকালীন সুবিধা পাচ্ছেন?",
            "మీరు ఇప్పటికే మరొక చట్టం కింద సమాన మాతృత్వ ప్రయోజనాలు పొందుతున్నారా?",
            "மற்றொரு சட்டத்தின் கீழ் இதே போன்ற மகப்பேறு பலன்களை ஏற்கனவே பெறுகிறீர்களா?",
            "શું તમે પહેલેથી જ અન્ય કોઈ કાયદા હેઠળ સમાન માતૃત્વ લાભ મેળવી રહ્યા છો?",
        ),
    ),
    "has_existing_bsbd_account": QuestionBankEntry(
        fact_key="has_existing_bsbd_account",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Do you already hold an active BSBD / Jan Dhan bank account?",
            "क्या आपके पास पहले से कोई सक्रिय BSBD / जन धन बैंक खाता है?",
            "तुमचे आधीच सक्रिय BSBD / जन धन बँक खाते आहे का?",
            "আপনার কি ইতিমধ্যেই একটি সক্রিয় BSBD / জন ধন ব্যাংক অ্যাকাউন্ট আছে?",
            "మీకు ఇప్పటికే యాక్టివ్ BSBD / జన్ ధన్ బ్యాంక్ ఖాతా ఉందా?",
            "உங்களிடம் ஏற்கனவே செயலில் உள்ள BSBD / ஜன் தன் வங்கிக் கணக்கு உள்ளதா?",
            "શું તમારી પાસે પહેલેથી જ સક્રિય BSBD / જન ધન બેંક ખાતું છે?",
        ),
    ),
    "is_non_corporate_non_farm_enterprise": QuestionBankEntry(
        fact_key="is_non_corporate_non_farm_enterprise",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Is this a non-corporate, non-farm (manufacturing, trading, service, or allied agri) enterprise?",
            "क्या यह एक गैर-कॉर्पोरेट, गैर-कृषि (विनिर्माण, व्यापार, सेवा या संबद्ध कृषि) उद्यम है?",
            "हा गैर-कॉर्पोरेट, बिगर-शेती (उत्पादन, व्यापार, सेवा किंवा संलग्न कृषी) व्यवसाय आहे का?",
            "এটি কি অ-কর্পোরেট, অ-কৃষি (উৎপাদন, ব্যবসা, সেবা বা সহযোগী কৃষি) উদ্যোগ?",
            "ఇది నాన్-కార్పొరేట్, నాన్-ఫార్మ్ (తయారీ, వ్యాపారం, సేవ లేదా అనుబంధ వ్యవసాయ) సంస్థా?",
            "இது கார்ப்பரேட் அல்லாத, வேளாண்மை சாரா (உற்பத்தி, வர்த்தகம், சேவை) நிறுவனமா?",
            "શું આ બિન-કોર્પોરેટ, બિન-ખેતી (ઉત્પાદન, વેપાર, સેવા) સાહસ છે?",
        ),
    ),
    "is_bank_defaulter": QuestionBankEntry(
        fact_key="is_bank_defaulter",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Are you currently in default with any bank or financial institution?",
            "क्या आप वर्तमान में किसी बैंक या वित्तीय संस्थान के डिफॉल्टर हैं?",
            "तुम्ही सध्या कोणत्याही बँकेचे किंवा वित्तीय संस्थेचे थकबाकीदार (डिफॉल्टर) आहात का?",
            "আপনি কি বর্তমানে কোনো ব্যাংক বা আর্থিক প্রতিষ্ঠানের ঋণখেলাপি?",
            "మీరు ప్రస్తుతం ఏదైనా బ్యాంక్ లేదా ఆర్థిక సంస్థలో డిఫాల్టర్‌గా ఉన్నారా?",
            "நீங்கள் தற்போது எந்த வங்கி அல்லது நிதி நிறுவனத்திலும் கடன் தவறியவரா?",
            "શું તમે હાલમાં કોઈ બેંક કે નાણાકીય સંસ્થાના ડિફોલ્ટર છો?",
        ),
    ),
    "requested_mudra_tier": QuestionBankEntry(
        fact_key="requested_mudra_tier",
        category="employment_domain",
        preferred_control="cards",
        prompts=_loc(
            "Which MUDRA loan tier corresponds to your requirement?",
            "आपकी आवश्यकता के अनुसार कौन-सा मुद्रा (MUDRA) ऋण स्तर उपयुक्त है?",
            "तुमच्या गरजेनुसार कोणता मुद्रा (MUDRA) कर्ज टप्पा लागू होतो?",
            "আপনার প্রয়োজন অনুযায়ী কোন মুদ্রা (MUDRA) ঋণ স্তর প্রযোজ্য?",
            "మీ అవసరానికి ఏ ముద్రా (MUDRA) రుణ శ్రేణి సరిపోతుంది?",
            "உங்கள் தேவைக்கு எந்த முத்ரா (MUDRA) கடன் பிரிவு பொருந்தும்?",
            "તમારી જરૂરિયાત મુજબ કયો મુદ્રા (MUDRA) લોન સ્તર લાગુ પડે છે?",
        ),
        option_labels={
            "shishu": _loc("Shishu (up to ₹50,000)", "शिशु (₹50,000 तक)", "शिशू (₹५०,००० पर्यंत)", "শিশু (₹৫০,০০০ পর্যন্ত)", "శిశు (₹50,000 వరకు)", "சிசு (₹50,000 வரை)", "શિશુ (₹૫૦,૦૦૦ સુધી)"),
            "kishor": _loc("Kishor (₹50,001 to ₹5 Lakh)", "किशोर (₹50,001 से ₹5 लाख)", "किशोर (₹५०,००१ ते ₹५ लाख)", "কিশোর (₹৫০,০০১ থেকে ₹৫ লাখ)", "కిశోర్ (₹50,001 నుండి ₹5 లక్షలు)", "கிஷோர் (₹50,001 முதல் ₹5 லட்சம்)", "કિશોર (₹૫૦,૦૦૧ થી ₹૫ લાખ)"),
            "tarun": _loc("Tarun (₹5 Lakh to ₹10 Lakh)", "तरुण (₹5 लाख से ₹10 लाख)", "तरुण (₹५ लाख ते ₹१० लाख)", "তরুণ (₹৫ লাখ থেকে ₹১০ লাখ)", "తరుణ్ (₹5 లక్షల నుండి ₹10 లక్షలు)", "தருண் (₹5 லட்சம் முதல் ₹10 லட்சம்)", "તરુણ (₹૫ લાખ થી ₹૧૦ લાખ)"),
            "tarun_plus": _loc("Tarun Plus (₹10 Lakh to ₹20 Lakh)", "तरुण प्लस (₹10 लाख से ₹20 लाख)", "तरुण प्लस (₹१० लाख ते ₹२० लाख)", "তরুণ প্লাস (₹১০ লাখ থেকে ₹২০ লাখ)", "తరుణ్ ప్లస్ (₹10 లక్షల నుండి ₹20 లక్షలు)", "தருண் பிளஸ் (₹10 லட்சம் முதல் ₹20 லட்சம்)", "તરુણ પ્લસ (₹૧૦ લાખ થી ₹૨૦ લાખ)"),
        },
    ),
    "repaid_previous_tarun_loan": QuestionBankEntry(
        fact_key="repaid_previous_tarun_loan",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Have you previously availed and fully repaid a MUDRA Tarun category loan?",
            "क्या आपने पहले मुद्रा तरुण श्रेणी का ऋण लेकर उसका पूरा भुगतान कर दिया है?",
            "तुम्ही यापूर्वी मुद्रा तरुण श्रेणीचे कर्ज घेऊन पूर्ण परतफेड केली आहे का?",
            "আপনি কি আগে মুদ্রা তরুণ শ্রেণির ঋণ নিয়ে সম্পূর্ণ পরিশোধ করেছেন?",
            "మీరు గతంలో ముద్రా తరుణ్ వర్గపు రుణం తీసుకుని పూర్తిగా తిరిగి చెల్లించారా?",
            "முன்பு முத்ரா தருண் பிரிவு கடன் பெற்று முழுமையாக திருப்பிச் செலுத்தியுள்ளீர்களா?",
            "શું તમે અગાઉ મુદ્રા તરુણ શ્રેણીની લોન લઈને સંપૂર્ણ ભરપાઈ કરી છે?",
        ),
    ),
    "has_domestic_grid_connection": QuestionBankEntry(
        fact_key="has_domestic_grid_connection",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Does your household have an active domestic grid electricity connection?",
            "क्या आपके घर में सक्रिय घरेलू ग्रिड बिजली कनेक्शन है?",
            "तुमच्या घरात सक्रिय घरगुती वीज कनेक्शन आहे का?",
            "আপনার বাড়িতে কি সক্রিয় গৃহস্থালি বিদ্যুৎ সংযোগ আছে?",
            "మీ ఇంటికి యాక్టివ్ గృహ విద్యుత్ కనెక్షన్ ఉందా?",
            "உங்கள் வீட்டில் செயலில் உள்ள வீட்டு மின் இணைப்பு உள்ளதா?",
            "શું તમારા ઘરમાં સક્રિય ઘરેલુ વીજ કનેક્શન છે?",
        ),
    ),
    "owns_residential_roof_or_noc": QuestionBankEntry(
        fact_key="owns_residential_roof_or_noc",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Do you own a suitable residential roof or have the property owner's NOC?",
            "क्या आपके पास उपयुक्त आवासीय छत का स्वामित्व है या संपत्ति मालिक की NOC है?",
            "तुमच्याकडे योग्य निवासी छताची मालकी आहे किंवा मालमत्ता मालकाचे NOC आहे का?",
            "আপনার কি উপযুক্ত আবাসিক ছাদের মালিকানা বা মালিকের অনাপত্তিপত্র (NOC) আছে?",
            "మీకు తగిన నివాస పైకప్పు యాజమాన్యం లేదా యజమాని NOC ఉందా?",
            "உங்களுக்குத் தகுந்த வீட்டுக் கூரை உரிமை அல்லது உரிமையாளரின் NOC உள்ளதா?",
            "શું તમારી પાસે યોગ્ય રહેણાંક છતની માલિકી કે માલિકની NOC છે?",
        ),
    ),
    "prior_rooftop_solar_subsidy": QuestionBankEntry(
        fact_key="prior_rooftop_solar_subsidy",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Have you previously availed any government rooftop solar subsidy on this connection?",
            "क्या आपने इस बिजली कनेक्शन पर पहले कोई सरकारी रूफटॉप सोलर सब्सिडी ली है?",
            "तुम्ही या कनेक्शनवर यापूर्वी कोणतीही सरकारी रूफटॉप सोलर सबसिडी घेतली आहे का?",
            "আপনি কি এই সংযোগে আগে কোনো সরকারি রুফটপ সোলার ভর্তুকি নিয়েছেন?",
            "మీరు ఈ కనెక్షన్‌పై గతంలో ఏదైనా ప్రభుత్వ రూఫ్‌టాప్ సోలార్ సబ్సిడీ పొందారా?",
            "இந்த இணைப்பில் முன்பு ஏதேனும் அரசு கூரை சூரிய சக்தி மானியம் பெற்றுள்ளீர்களா?",
            "શું તમે આ કનેક્શન પર અગાઉ કોઈ સરકારી રૂફટોપ સોલર સબસિડી લીધી છે?",
        ),
    ),
    "ev_vehicle_category": QuestionBankEntry(
        fact_key="ev_vehicle_category",
        category="employment_domain",
        preferred_control="cards",
        prompts=_loc(
            "Which electric vehicle category are you planning to purchase?",
            "आप किस श्रेणी का इलेक्ट्रिक वाहन खरीदने की योजना बना रहे हैं?",
            "तुम्ही कोणत्या प्रकारचे इलेक्ट्रिक वाहन खरेदी करण्याचा विचार करत आहात?",
            "আপনি কোন শ্রেণির বৈদ্যুতিক গাড়ি কেনার পরিকল্পনা করছেন?",
            "మీరు ఏ వర్గపు ఎలక్ట్రిక్ వాహనాన్ని కొనుగోలు చేయాలనుకుంటున్నారు?",
            "நீங்கள் எந்த வகை மின்சார வாகனத்தை வாங்கத் திட்டமிட்டுள்ளீர்கள்?",
            "તમે કઈ શ્રેણીનું ઇલેક્ટ્રિક વાહન ખરીદવાનું વિચારી રહ્યા છો?",
        ),
        option_labels={
            "e_2w": _loc("Electric Two-Wheeler (e-2W)", "इलेक्ट्रिक दोपहिया (e-2W)", "इलेक्ट्रिक दुचाकी (e-2W)", "ইলেকট্রিক দুই চাকা (e-2W)", "ఎలక్ట్రిక్ ద్విచక్ర వాహనం (e-2W)", "மின்சார இருசக்கர வாகனம் (e-2W)", "ઇલેક્ટ્રિક ટુ-વ્હીલર (e-2W)"),
            "e_rickshaw_e_cart": _loc("E-Rickshaw / E-Cart (Commercial)", "ई-रिक्शा / ई-कार्ट (वाणिज्यिक)", "ई-रिक्षा / ई-कार्ट (व्यावसायिक)", "ই-রিকশা / ই-কার্ট (বাণিজ্যিক)", "ఇ-రిక్షా / ఇ-కార్ట్ (వాణిజ్య)", "இ-ரிக்ஷா / இ-கார்ட் (வணிகம்)", "ઇ-રિક્ષા / ઇ-કાર્ટ (વાણિજ્યિક)"),
            "l5_e_auto": _loc("L5 E-Auto (PM E-DRIVE quota closed Dec 2025)", "L5 ई-ऑटो (PM E-DRIVE कोटा बंद)", "L5 ई-ऑटो (PM E-DRIVE कोटा बंद)", "L5 ই-অটো (কোটা বন্ধ)", "L5 ఇ-ఆటో (కోటా ముగిసింది)", "L5 இ-ஆட்டோ (ஒதுக்கீடு மூடப்பட்டது)", "L5 ઇ-ઓટો (ક્વોટા બંધ)"),
            "private_e_4w": _loc("Private Electric Car (4-Wheeler)", "निजी इलेक्ट्रिक कार (4-व्हीलर)", "खाजगी इलेक्ट्रिक कार (४-चाकी)", "ব্যক্তিগত ইলেকট্রিক গাড়ি (৪-চাকা)", "ప్రైవేట్ ఎలక్ట్రిక్ కారు (4-చక్రాల)", "தனியார் மின்சார கார் (4-சக்கரம்)", "ખાનગી ઇલેક્ટ્રિક કાર (૪-વ્હીલર)"),
        },
    ),
    "has_advanced_chemistry_battery": QuestionBankEntry(
        fact_key="has_advanced_chemistry_battery",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Does the EV use advanced battery chemistry (excluding lead-acid)?",
            "क्या EV में उन्नत बैटरी केमिस्ट्री (लेड-एसिड को छोड़कर) का उपयोग है?",
            "EV मध्ये प्रगत बॅटरी तंत्रज्ञान (लेड-अ‍ॅसिड वगळून) वापरले आहे का?",
            "বৈদ্যুতিক গাড়িতে কি উন্নত ব্যাটারি প্রযুক্তি (লেড-অ্যাসিড ছাড়া) ব্যবহৃত হয়েছে?",
            "EVలో అధునాతన బ్యాటరీ కెమిస్ట్రీ (లెడ్-యాసిడ్ కాకుండా) ఉందా?",
            "மின்சார வாகனத்தில் மேம்பட்ட பேட்டரி தொழில்நுட்பம் (லெட்-ஆசிட் தவிர்த்து) உள்ளதா?",
            "શું EV માં અદ્યતન બેટરી ટેકનોલોજી (લેડ-એસિડ સિવાય) વપરાયેલ છે?",
        ),
    ),
    "ev_ex_factory_price_inr": QuestionBankEntry(
        fact_key="ev_ex_factory_price_inr",
        category="employment_domain",
        preferred_control="numeric",
        prompts=_loc(
            "What is the EV's ex-factory price in INR?",
            "EV की एक्स-फैक्ट्री कीमत (INR में) क्या है?",
            "EV ची एक्स-फॅक्टरी किंमत (रुपयांत) किती आहे?",
            "EV-টির এক্স-ফ্যাক্টরি দাম (টাকায়) কত?",
            "EV యొక్క ఎక్స్-ఫ్యాక్టరీ ధర (రూపాయలలో) ఎంత?",
            "மின்சார வாகனத்தின் எக்ஸ்-ஃபேக்டரி விலை (ரூபாயில்) என்ன?",
            "EV ની એક્સ-ફેક્ટરી કિંમત (રૂપિયામાં) કેટલી છે?",
        ),
    ),
    "is_commercial_registration": QuestionBankEntry(
        fact_key="is_commercial_registration",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Will the vehicle be registered for commercial use?",
            "क्या वाहन वाणिज्यिक उपयोग के लिए पंजीकृत किया जाएगा?",
            "वाहन व्यावसायिक वापरासाठी नोंदणीकृत केले जाईल का?",
            "গাড়িটি কি বাণিজ্যিক ব্যবহারের জন্য নিবন্ধিত হবে?",
            "వాహనం వాణిజ్య ఉపయోగం కోసం నమోదు చేయబడుతుందా?",
            "வாகனம் வணிகப் பயன்பாட்டிற்காகப் பதிவு செய்யப்படுமா?",
            "શું વાહન વાણિજ્યિક ઉપયોગ માટે નોંધાયેલ હશે?",
        ),
    ),
    "prior_pm_edrive_claim_in_category": QuestionBankEntry(
        fact_key="prior_pm_edrive_claim_in_category",
        category="employment_domain",
        preferred_control="boolean",
        prompts=_loc(
            "Have you previously claimed a PM E-DRIVE incentive in this same vehicle category?",
            "क्या आपने पहले इसी वाहन श्रेणी में PM E-DRIVE प्रोत्साहन का दावा किया है?",
            "तुम्ही यापूर्वी याच वाहन प्रकारात PM E-DRIVE प्रोत्साहन लाभाचा दावा केला आहे का?",
            "আপনি কি আগে একই গাড়ির শ্রেণিতে PM E-DRIVE ভর্তুকি নিয়েছেন?",
            "మీరు గతంలో ఇదే వాహన వర్గంలో PM E-DRIVE ప్రోత్సాహకాన్ని క్లెయిమ్ చేశారా?",
            "இதே வாகனப் பிரிவில் முன்பு PM E-DRIVE ஊக்கத்தொகை பெற்றுள்ளீர்களா?",
            "શું તમે અગાઉ આ જ વાહન શ્રેણીમાં PM E-DRIVE પ્રોત્સાહનનો દાવો કર્યો છે?",
        ),
    ),
}


def get_question_bank_entry(fact_key: str) -> QuestionBankEntry | None:
    """Return reusable canonical enrichment metadata for a fact_key, if present."""
    return QUESTION_BANK.get(fact_key)


def resolve_canonical_primary_key(fact_key: str) -> str:
    """Map duplicate semantic keys (e.g. residency_state) to their primary canonical key."""
    return CANONICAL_ALIAS_TO_PRIMARY.get(fact_key, fact_key)


def resolve_ui_control(
    field_doc: QuestionFieldDoc,
    entry: QuestionBankEntry | None = None,
) -> QuestionUiControl:
    """Choose the clearest accessible UI control based on option count and value type."""
    if field_doc.options:
        if entry and entry.preferred_control in ("cards", "radio", "select"):
            # Respect explicit select for >=5 options, cards/radio for compact choices
            if len(field_doc.options) >= 5:
                return "select"
            return entry.preferred_control
        return "select" if len(field_doc.options) >= 5 else "cards"
    if field_doc.value_type == "enum":
        return "select"
    if field_doc.value_type == "boolean":
        return "boolean"
    if field_doc.value_type in ("integer", "number"):
        return "numeric"
    if field_doc.value_type == "date":
        return "date"
    return "text"


def enrich_question_metadata(
    field_doc: QuestionFieldDoc,
    locale: SupportedLocale,
) -> tuple[
    QuestionCategory,
    QuestionUiControl,
    dict[SupportedLocale, str],
    dict[SupportedLocale, str],
    list[QuestionOption],
]:
    """Merge Firestore QuestionFieldDoc with 7-language bank prompts, help_text, and labels."""
    entry = get_question_bank_entry(field_doc.fact_key)
    category: QuestionCategory = entry.category if entry else "personal"
    ui_control = resolve_ui_control(field_doc, entry)

    merged_prompts: dict[SupportedLocale, str] = {}
    for loc_key in ("en-IN", "hi-IN", "mr-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"):
        typed_loc: SupportedLocale = loc_key  # type: ignore[assignment]
        existing_prompt = field_doc.prompts.get(typed_loc)
        bank_prompt = entry.prompts.get(loc_key) if entry else None
        if existing_prompt:
            merged_prompts[typed_loc] = existing_prompt
        elif bank_prompt:
            merged_prompts[typed_loc] = bank_prompt
        elif field_doc.prompts.get("en-IN"):
            merged_prompts[typed_loc] = field_doc.prompts["en-IN"]

    merged_help: dict[SupportedLocale, str] = {}
    for loc_key in ("en-IN", "hi-IN", "mr-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"):
        typed_loc: SupportedLocale = loc_key  # type: ignore[assignment]
        existing_help = field_doc.help_text.get(typed_loc)
        bank_help = entry.help_texts.get(loc_key) if entry else None
        if existing_help:
            merged_help[typed_loc] = existing_help
        elif bank_help:
            merged_help[typed_loc] = bank_help

    merged_options: list[QuestionOption] = []
    for opt in field_doc.options:
        labels = dict(opt.labels)
        bank_opt = entry.option_labels.get(opt.value, {}) if entry else {}
        for loc_key in ("en-IN", "hi-IN", "mr-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"):
            typed_loc: SupportedLocale = loc_key  # type: ignore[assignment]
            if not labels.get(typed_loc) and bank_opt.get(loc_key):
                labels[typed_loc] = bank_opt[loc_key]
        merged_options.append(QuestionOption(value=opt.value, labels=labels))

    return category, ui_control, merged_prompts, merged_help, merged_options
