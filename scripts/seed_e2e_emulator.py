"""Isolated Firestore Emulator fixture seeder/cleaner for Playwright end-to-end tests."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.repositories.firebase_client import FirestoreClientManager  # noqa: E402
from app.repositories.firestore import FirestoreRepository  # noqa: E402
from app.security.boundary import AccessContext  # noqa: E402

NOW = datetime.now(timezone.utc)


def _records() -> list[tuple[str, str, dict]]:
    now_iso = NOW.isoformat()
    today_iso = NOW.date().isoformat()
    exp_iso = (NOW.date() + timedelta(days=180)).isoformat()

    return [
        # --- Shared E2E Verified Official Source ---
        ("source_versions", "e2e_src_mh__v1", {
            "source_id": "e2e_src_mh",
            "version": 1,
            "url": "https://aaplesarkar.mahaonline.gov.in/",
            "publisher": "Govt of Maharashtra E2E Test Source",
            "document_title": "Aaple Sarkar & MahaDBT Official Portal",
            "evidence_locator": "sec-e2e-1",
            "checksum": "e" * 64,
            "retrieved_at": now_iso,
            "reviewed_at": now_iso,
            "reviewer_id": "e2e_reviewer_gate",
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "approval_state": "APPROVED",
            "is_synthetic": False,
        }),
        # --- Shared Question Fields ---
        ("fields", "e2e_age", {
            "fact_key": "e2e_age",
            "value_type": "integer",
            "sensitivity": "low",
            "prompts": {
                "mr-IN": "अर्जदाराचे वय किती आहे?",
                "hi-IN": "आवेदक की आयु क्या है?",
                "en-IN": "What is the applicant age (years)?",
                "bn-IN": "[মেশিন অনুবাদ] আবেদনকারীর বয়স (বছর) কত?",
                "te-IN": "[యాంత్రిక అనువాదం] దరఖాస్తుదారు వయస్సు (సంవత్సరాలు) ఎంత?",
                "ta-IN": "[இயந்திர மொழிபெயர்ப்பு] விண்ணப்பதாரரின் வயது (ஆண்டுகள்) என்ன?",
                "gu-IN": "[મશીન અનુવાદ] અરજદારની ઉંમર (વર્ષ) કેટલી છે?",
            },
            "options": [],
            "min_value": 1,
            "max_value": 120,
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("fields", "e2e_income", {
            "fact_key": "e2e_income",
            "value_type": "integer",
            "sensitivity": "medium",
            "prompts": {
                "mr-IN": "कौटुंबिक वार्षिक उत्पन्न (INR) किती आहे?",
                "hi-IN": "वार्षिक पारिवारिक आय (INR) कितनी है?",
                "en-IN": "What is your annual family income (INR)?",
                "bn-IN": "[মেশিন অনুবাদ] আপনার পরিবারের বার্ষিক আয় (INR) কত?",
                "te-IN": "[యాంత్రిక అనువాదం] మీ కుటుంబ వార్షిక ఆదాయం (INR) ఎంత?",
                "ta-IN": "[இயந்திர மொழிபெயர்ப்பு] உங்கள் குடும்ப ஆண்டு வருமானம் (INR) எவ்வளவு?",
                "gu-IN": "[મશીન અનુવાદ] તમારા પરિવારની વાર્ષિક આવક (INR) કેટલી છે?",
            },
            "options": [],
            "min_value": 0,
            "max_value": 10000000,
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("fields", "e2e_stream", {
            "fact_key": "e2e_stream",
            "value_type": "enum",
            "sensitivity": "low",
            "prompts": {
                "mr-IN": "तुमचा अभ्यासक्रम प्रकार निवडा",
                "hi-IN": "अपना पाठ्यक्रम प्रकार चुनें",
                "en-IN": "Select your course stream",
                "bn-IN": "[মেশিন অনুবাদ] আপনার কোর্সের ধারা নির্বাচন করুন",
                "te-IN": "[యాంత్రిక అనువాదం] మీ కోర్సు విభాగాన్ని ఎంచుకోండి",
                "ta-IN": "[இயந்திர மொழிபெயர்ப்பு] உங்கள் பாடப் பிரிவைத் தேர்ந்தெடுக்கவும்",
                "gu-IN": "[મશીન અનુવાદ] તમારો અભ્યાસક્રમ પ્રકાર પસંદ કરો",
            },
            "options": [
                {
                    "value": "technical",
                    "labels": {
                        "mr-IN": "तांत्रिक (Technical)",
                        "hi-IN": "तकनीकी (Technical)",
                        "en-IN": "Technical / Professional",
                        "bn-IN": "[MT] কারিগরি / পেশাদার",
                        "te-IN": "[MT] సాంకేతిక / వృత్తిపరమైన",
                        "ta-IN": "[MT] தொழில்நுட்ப / தொழில்முறை",
                        "gu-IN": "[MT] ટેકનિકલ / વ્યવસાયિક",
                    },
                },
                {
                    "value": "arts_science",
                    "labels": {
                        "mr-IN": "कला / विज्ञान",
                        "hi-IN": "कला / विज्ञान",
                        "en-IN": "Arts / Science",
                        "bn-IN": "[MT] কলা / বিজ্ঞান",
                        "te-IN": "[MT] కళలు / విజ్ఞానం",
                        "ta-IN": "[MT] கலை / அறிவியல்",
                        "gu-IN": "[MT] કલા / વિજ્ઞાન",
                    },
                },
            ],
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        # --- Journey 1: Senior Citizen Pension + Missing Income Cert ---
        ("schemes", "e2e_pension_shravan", {
            "canonical_slug": "e2e-senior-pension-shravan",
            "primary_domain_id": "social_welfare",
            "secondary_tags": ["senior_citizen", "pension", "shravan_bal", " पेन्शन"],
            "beneficiary_type": "senior_citizen",
            "active_version_id": "e2e_pension_shravan__v1",
            "is_synthetic": False,
        }),
        ("scheme_versions", "e2e_pension_shravan__v1", {
            "scheme_id": "e2e_pension_shravan",
            "revision": 1,
            "official_name": "E2E Shravan Bal Senior Citizen Pension",
            "aliases": {"en-IN": ["senior citizen pension"], "mr-IN": ["ज्येष्ठ नागरिक पेन्शन"], "hi-IN": ["वृद्धावस्था पेंशन"]},
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "beneficiary_type": "senior_citizen",
            "coverage_status": "WORKFLOW_READY",
            "coverage_level": "complete",
            "application_channel": "official_portal",
            "official_url": "https://aaplesarkar.mahaonline.gov.in/",
            "benefit": {"benefit_type": "monthly_pension", "amount_inr": 1500.0, "amount_description": {"en-IN": "INR 1500 per month", "mr-IN": "दरमहा ₹१५००", "hi-IN": "₹1500 प्रति माह"}, "recurring": True},
            "processing_time_text": {"mr-IN": "३० दिवस", "hi-IN": "30 दिन", "en-IN": "30 days"},
            "issuing_authority": "Maharashtra Social Justice Dept",
            "source_version_ids": ["e2e_src_mh__v1"],
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "published_at": now_iso,
            "is_immutable": True,
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__mr-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "mr-IN",
            "title": "ई२ई श्रावण बाळ ज्येष्ठ नागरिक पेन्शन",
            "summary": "६५+ ज्येष्ठ नागरिकांसाठी दरमहा ₹१५०० निवृत्तीवेतन",
            "eligibility_overview": "वय >= ६५ आणि वार्षिक उत्पन्न <= ₹२१,०००",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__hi-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "hi-IN",
            "title": "ई2ई श्रवण बाल वृद्धावस्था पेंशन",
            "summary": "65+ वरिष्ठ नागरिकों के लिए ₹1500 मासिक पेंशन",
            "eligibility_overview": "आयु >= 65 और वार्षिक आय <= ₹21,000",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__en-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "en-IN",
            "title": "E2E Shravan Bal Senior Citizen Pension",
            "summary": "Monthly pension INR 1500 for Maharashtra senior citizens",
            "eligibility_overview": "Age >= 65 and annual family income <= INR 21,000",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__bn-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "bn-IN",
            "title": "ই২ই শ্রাবণ বাল প্রবীণ নাগরিক পেনশন [মেশিন অনুবাদ]",
            "summary": "মহারাষ্ট্রের প্রবীণ নাগরিকদের জন্য মাসিক ₹1500 পেনশন",
            "eligibility_overview": "বয়স >= 65 এবং বার্ষিক পারিবারিক আয় <= ₹21,000",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__te-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "te-IN",
            "title": "ఈ2ఈ శ్రవణ్ బాల్ వృద్ధాప్య పెన్షన్ [యాంత్రిక అనువాదం]",
            "summary": "మహారాష్ట్ర వృద్ధులకు నెలవారీ ₹1500 పెన్షన్",
            "eligibility_overview": "వయస్సు >= 65 మరియు వార్షిక కుటుంబ ఆదాయం <= ₹21,000",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__ta-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "ta-IN",
            "title": "இ2இ ஸ்ரவண் பால் மூத்த குடிமக்கள் ஓய்வூதியம் [இயந்திர மொழிபெயர்ப்பு]",
            "summary": "மகாராஷ்டிரா மூத்த குடிமக்களுக்கு மாதம் ₹1500 ஓய்வூதியம்",
            "eligibility_overview": "வயது >= 65 மற்றும் குடும்ப ஆண்டு வருமானம் <= ₹21,000",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_pension_shravan__v1__gu-IN", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "locale": "gu-IN",
            "title": "ઈ2ઈ શ્રવણ બાલ વરિષ્ઠ નાગરિક પેન્શન [મશીન અનુવાદ]",
            "summary": "મહારાષ્ટ્રના વરિષ્ઠ નાગરિકો માટે માસિક ₹1500 પેન્શન",
            "eligibility_overview": "ઉંમર >= 65 અને વાર્ષિક પારિવારિક આવક <= ₹21,000",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("eligibility_rules", "e2e_rule_pension", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "expression": {
                "node_type": "logical",
                "op": "AND",
                "children": [
                    {
                        "node_type": "comparison",
                        "rule_id": "e2e_pen_age",
                        "field_key": "e2e_age",
                        "op": "GTE",
                        "value": 65,
                        "max_value": None,
                        "units": "years",
                        "source_version_id": "e2e_src_mh__v1",
                        "reason_code": "MIN_AGE_65",
                    },
                    {
                        "node_type": "comparison",
                        "rule_id": "e2e_pen_inc",
                        "field_key": "e2e_income",
                        "op": "LTE",
                        "value": 21000,
                        "max_value": None,
                        "units": "INR",
                        "source_version_id": "e2e_src_mh__v1",
                        "reason_code": "INCOME_WITHIN_21K",
                    },
                ],
            },
            "coverage_level": "complete",
            "source_version_id": "e2e_src_mh__v1",
            "reason_code": "SENIOR_PENSION_ELIGIBLE",
            "is_synthetic": False,
        }),
        ("document_types", "e2e_doc_income", {
            "code": "mh_income_cert",
            "labels": {
                "mr-IN": "तहसीलदार उत्पन्न प्रमाणपत्र",
                "hi-IN": "तहसीलदार आय प्रमाणपत्र",
                "en-IN": "Tahsildar Annual Income Certificate",
            },
            "issuer": "Tahsildar / Aaple Sarkar",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("document_groups", "e2e_grp_pen_income", {
            "scheme_version_id": "e2e_pension_shravan__v1",
            "title": {
                "mr-IN": "उत्पन्न प्रमाणपत्र गट",
                "hi-IN": "आय प्रमाणपत्र समूह",
                "en-IN": "Income Certificate Requirement",
            },
            "min_required": 1,
            "source_version_id": "e2e_src_mh__v1",
            "is_mandatory": True,
            "is_synthetic": False,
        }),
        ("document_group_members", "e2e_gm_pen_inc", {
            "group_id": "e2e_grp_pen_income",
            "document_type_id": "e2e_doc_income",
            "is_preferred": True,
            "is_synthetic": False,
        }),
        ("prerequisite_services", "e2e_svc_aaple_income", {
            "title": {
                "mr-IN": "आपले सरकार उत्पन्न दाखला सेवा",
                "hi-IN": "आपले सरकार आय प्रमाणपत्र सेवा",
                "en-IN": "Aaple Sarkar Income Certificate Service",
            },
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "issuer": "MahaIT Revenue Department",
            "official_url": "https://aaplesarkar.mahaonline.gov.in/",
            "known_fee_inr": 33.6,
            "known_timeline_text": {"mr-IN": "१५ दिवस", "hi-IN": "15 दिन", "en-IN": "15 days"},
            "active_version": 1,
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("dependency_edges", "e2e_edge_pen_inc", {
            "from_node_type": "document_type",
            "from_node_id": "e2e_doc_income",
            "to_node_type": "prerequisite_service",
            "to_node_id": "e2e_svc_aaple_income",
            "relation": "ISSUED_BY",
            "source_version_id": "e2e_src_mh__v1",
            "is_synthetic": False,
        }),
        ("application_steps", "e2e_pen_step_1", {
            "parent_type": "scheme_version",
            "parent_id": "e2e_pension_shravan__v1",
            "step_number": 1,
            "title": {"mr-IN": "कागदपत्रे तपासा", "hi-IN": "दस्तावेज़ जांचें", "en-IN": "Verify Income Certificate Readiness"},
            "description": {"mr-IN": "तहसीलदार उत्पन्न दाखला तयार ठेवा.", "hi-IN": "आय प्रमाणपत्र तैयार रखें।", "en-IN": "Confirm Tahsildar Income Certificate before opening portal."},
            "completion_criteria": {"mr-IN": "उत्पन्न दाखला सज्ज", "hi-IN": "आय प्रमाणपत्र तैयार", "en-IN": "Income certificate verified"},
            "depends_on_step_ids": [],
            "expected_input_type": "document_check",
            "source_version_id": "e2e_src_mh__v1",
            "is_synthetic": False,
        }),
        ("application_steps", "e2e_pen_step_2", {
            "parent_type": "scheme_version",
            "parent_id": "e2e_pension_shravan__v1",
            "step_number": 2,
            "title": {"mr-IN": "आपले सरकारवर पेन्शन अर्ज भरा", "hi-IN": "आपले सरकार पर आवेदन करें", "en-IN": "Submit Senior Pension Form on Aaple Sarkar"},
            "description": {"mr-IN": "पोर्टलवर अर्ज भरून टोकन नंबर जतन करा.", "hi-IN": "पोर्टल पर फॉर्म जमा करें।", "en-IN": "Submit Shravan Bal application on Aaple Sarkar portal."},
            "completion_criteria": {"mr-IN": "अर्ज क्रमांक मिळाला", "hi-IN": "आवेदन संख्या मिली", "en-IN": "Acknowledgement ID recorded"},
            "depends_on_step_ids": ["e2e_pen_step_1"],
            "expected_input_type": "portal_action",
            "official_deep_link": "https://aaplesarkar.mahaonline.gov.in/",
            "source_version_id": "e2e_src_mh__v1",
            "is_synthetic": False,
        }),
        # --- Unreviewed DRAFT scheme that MUST NEVER appear in discovery ---
        ("schemes", "e2e_pension_draft_hidden", {
            "canonical_slug": "e2e-draft-hidden-pension",
            "primary_domain_id": "social_welfare",
            "secondary_tags": ["pension", "senior_citizen"],
            "beneficiary_type": "senior_citizen",
            "active_version_id": "e2e_pension_draft_hidden__v1",
            "is_synthetic": False,
        }),
        ("scheme_versions", "e2e_pension_draft_hidden__v1", {
            "scheme_id": "e2e_pension_draft_hidden",
            "revision": 1,
            "official_name": "E2E HIDDEN UNREVIEWED DRAFT PENSION",
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "beneficiary_type": "senior_citizen",
            "coverage_status": "DRAFT",
            "coverage_level": "incomplete",
            "application_channel": "official_portal",
            "benefit": {"benefit_type": "monthly_pension", "recurring": True},
            "issuing_authority": "Draft Authority",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_immutable": False,
            "is_synthetic": False,
        }),
        # --- Journey 2: Student Scholarship + Adaptive Eligibility + Document Alternatives ---
        ("schemes", "e2e_edu_shahu", {
            "canonical_slug": "e2e-edu-shahu-scholarship",
            "primary_domain_id": "education",
            "secondary_tags": ["scholarship", "tuition", "mahadbt", "student"],
            "beneficiary_type": "student",
            "active_version_id": "e2e_edu_shahu__v1",
            "is_synthetic": False,
        }),
        ("scheme_versions", "e2e_edu_shahu__v1", {
            "scheme_id": "e2e_edu_shahu",
            "revision": 1,
            "official_name": "E2E Rajarshi Shahu Tuition Scholarship",
            "aliases": {"en-IN": ["tuition fee scholarship"], "mr-IN": ["शिक्षण शुल्क शिष्यवृत्ती"], "hi-IN": ["शिक्षण शुल्क छात्रवृत्ति"]},
            "jurisdiction": {"level": "state", "state_codes": ["MH"], "district_codes": []},
            "beneficiary_type": "student",
            "coverage_status": "WORKFLOW_READY",
            "coverage_level": "complete",
            "application_channel": "official_portal",
            "official_url": "https://aaplesarkar.mahaonline.gov.in/",
            "benefit": {"benefit_type": "tuition_reimbursement", "amount_inr": 25000.0, "amount_description": {"en-IN": "50-100% tuition fee reimbursement", "mr-IN": "५०-१००% शुल्क प्रतिपूर्ती", "hi-IN": "50-100% शुल्क प्रतिपूर्ति"}, "recurring": True},
            "processing_time_text": {"mr-IN": "४५ दिवस", "hi-IN": "45 दिन", "en-IN": "45 days"},
            "issuing_authority": "Directorate of Higher Education MH",
            "source_version_ids": ["e2e_src_mh__v1"],
            "effective_from": today_iso,
            "effective_to": exp_iso,
            "published_at": now_iso,
            "is_immutable": True,
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__mr-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "mr-IN",
            "title": "ई२ई राजर्षी शाहू शिक्षण शुल्क शिष्यवृत्ती",
            "summary": "तांत्रिक व उच्च शिक्षणासाठी शिक्षण शुल्क प्रतिपूर्ती",
            "eligibility_overview": "वार्षिक उत्पन्न <= ₹८ लाख व पात्र अभ्यासक्रम",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__hi-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "hi-IN",
            "title": "ई2ई राजर्षि शाहू शुल्क छात्रवृत्ति",
            "summary": "उच्च एवं तकनीकी शिक्षा हेतु शुल्क प्रतिपूर्ति",
            "eligibility_overview": "वार्षिक आय <= ₹8 लाख",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__en-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "en-IN",
            "title": "E2E Rajarshi Shahu Tuition Scholarship",
            "summary": "Tuition fee reimbursement up to 100% for eligible Maharashtra students",
            "eligibility_overview": "Annual income <= INR 8,00,000 and approved stream",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__bn-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "bn-IN",
            "title": "ই২ই রাজর্ষি শাহু টিউশন বৃত্তি [মেশিন অনুবাদ]",
            "summary": "মহারাষ্ট্রের যোগ্য শিক্ষার্থীদের জন্য ১০০% পর্যন্ত টিউশন ফি প্রতিদান",
            "eligibility_overview": "বার্ষিক আয় <= ₹8,00,000 এবং অনুমোদিত ধারা",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__te-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "te-IN",
            "title": "ఈ2ఈ రాజర్షి శాహు ట్యూషన్ స్కాలర్‌షిప్ [యాంత్రిక అనువాదం]",
            "summary": "మహారాష్ట్ర అర్హత గల విద్యార్థులకు 100% వరకు ట్యూషన్ ఫీజు రీయింబర్స్‌మెంట్",
            "eligibility_overview": "వార్షిక ఆదాయం <= ₹8,00,000 మరియు ఆమోదిత విభాగం",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__ta-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "ta-IN",
            "title": "இ2இ ராஜர்ஷி ஷாஹு கல்வி கட்டண உதவித்தொகை [இயந்திர மொழிபெயர்ப்பு]",
            "summary": "மகாராஷ்டிரா தகுதியுள்ள மாணவர்களுக்கு 100% வரை கல்வி கட்டணத் திருப்பிச் செலுத்துதல்",
            "eligibility_overview": "ஆண்டு வருமானம் <= ₹8,00,000 மற்றும் அங்கீகரிக்கப்பட்ட பிரிவு",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("scheme_localizations", "e2e_edu_shahu__v1__gu-IN", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "locale": "gu-IN",
            "title": "ઈ2ઈ રાજર્ષિ શાહુ ટ્યુશન શિષ્યવૃત્તિ [મશીન અનુવાદ]",
            "summary": "મહારાષ્ટ્રના પાત્ર વિદ્યાર્થીઓ માટે 100% સુધી ટ્યુશન ફી ભરપાઈ",
            "eligibility_overview": "વાર્ષિક આવક <= ₹8,00,000 અને માન્ય પ્રવાહ",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("eligibility_rules", "e2e_rule_edu", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "expression": {
                "node_type": "logical",
                "op": "AND",
                "children": [
                    {
                        "node_type": "comparison",
                        "rule_id": "e2e_edu_inc",
                        "field_key": "e2e_income",
                        "op": "LTE",
                        "value": 800000,
                        "max_value": None,
                        "units": "INR",
                        "source_version_id": "e2e_src_mh__v1",
                        "reason_code": "INCOME_WITHIN_8L",
                    },
                    {
                        "node_type": "comparison",
                        "rule_id": "e2e_edu_stream",
                        "field_key": "e2e_stream",
                        "op": "IN",
                        "value": ["technical", "arts_science"],
                        "max_value": None,
                        "source_version_id": "e2e_src_mh__v1",
                        "reason_code": "APPROVED_STREAM",
                    },
                ],
            },
            "coverage_level": "complete",
            "source_version_id": "e2e_src_mh__v1",
            "reason_code": "EDU_SCHOLARSHIP_ELIGIBLE",
            "is_synthetic": False,
        }),
        ("document_types", "e2e_doc_domicile", {
            "code": "mh_domicile_e2e",
            "labels": {"mr-IN": "अधिवास प्रमाणपत्र", "hi-IN": "अधिवास प्रमाणपत्र", "en-IN": "Maharashtra Domicile Certificate"},
            "issuer": "Tahsildar MH",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("document_types", "e2e_doc_ration", {
            "code": "mh_ration_e2e",
            "labels": {"mr-IN": "महाराष्ट्र रेशन कार्ड", "hi-IN": "महाराष्ट्र राशन कार्ड", "en-IN": "Maharashtra Ration Card"},
            "issuer": "Food & Civil Supplies Dept",
            "source_version_ids": ["e2e_src_mh__v1"],
            "is_synthetic": False,
        }),
        ("document_groups", "e2e_grp_edu_residency", {
            "scheme_version_id": "e2e_edu_shahu__v1",
            "title": {
                "mr-IN": "निवासी पुरावा (दोन पैकी एक पर्याय)",
                "hi-IN": "निवास प्रमाण (2 में से 1 विकल्प)",
                "en-IN": "Residency Proof (Domicile OR Ration Card)",
            },
            "min_required": 1,
            "source_version_id": "e2e_src_mh__v1",
            "is_mandatory": True,
            "is_synthetic": False,
        }),
        ("document_group_members", "e2e_gm_edu_dom", {
            "group_id": "e2e_grp_edu_residency",
            "document_type_id": "e2e_doc_domicile",
            "is_preferred": True,
            "is_synthetic": False,
        }),
        ("document_group_members", "e2e_gm_edu_rat", {
            "group_id": "e2e_grp_edu_residency",
            "document_type_id": "e2e_doc_ration",
            "is_preferred": False,
            "is_synthetic": False,
        }),
        ("application_steps", "e2e_edu_step_1", {
            "parent_type": "scheme_version",
            "parent_id": "e2e_edu_shahu__v1",
            "step_number": 1,
            "title": {"mr-IN": "शिष्यवृत्ती अर्ज सबमिट करा", "hi-IN": "छात्रवृत्ति आवेदन जमा करें", "en-IN": "Submit Tuition Scholarship Form"},
            "description": {"mr-IN": "अधिकृत पोर्टलवर अर्ज पूर्ण करा.", "hi-IN": "आधिकारिक पोर्टल पर आवेदन पूरा करें।", "en-IN": "Submit scholarship application online."},
            "completion_criteria": {"mr-IN": "अर्ज क्रमांक मिळाला", "hi-IN": "आवेदन संख्या मिली", "en-IN": "Application reference saved"},
            "depends_on_step_ids": [],
            "expected_input_type": "portal_action",
            "official_deep_link": "https://aaplesarkar.mahaonline.gov.in/",
            "source_version_id": "e2e_src_mh__v1",
            "is_synthetic": False,
        }),
        ("application_steps", "e2e_edu_step_2", {
            "parent_type": "scheme_version",
            "parent_id": "e2e_edu_shahu__v1",
            "step_number": 2,
            "title": {"mr-IN": "ऐच्छिक: महाविद्यालय वेळापत्रक पहा", "hi-IN": "वैकल्पिक: कॉलेज सूचना पढ़ें", "en-IN": "Optional: Review College Verification Notice"},
            "description": {"mr-IN": "सूचना वाचा.", "hi-IN": "निर्देश पढ़ें।", "en-IN": "Optional verification note."},
            "completion_criteria": {"mr-IN": "वाचले", "hi-IN": "पढ़ा गया", "en-IN": "Reviewed notice"},
            "depends_on_step_ids": ["e2e_edu_step_1"],
            "expected_input_type": "info_read",
            "source_version_id": "e2e_src_mh__v1",
            "is_synthetic": False,
        }),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed/cleanup E2E fixtures in Firestore Emulator ONLY.")
    parser.add_argument("--cleanup", action="store_true", help="Remove E2E fixture records.")
    args = parser.parse_args()

    emulator_host = os.getenv("FIRESTORE_EMULATOR_HOST", "").strip()
    if not emulator_host:
        print("REFUSED: FIRESTORE_EMULATOR_HOST must be set for E2E seeding.", file=sys.stderr)
        return 2
    project_id = os.getenv("FIREBASE_PROJECT_ID", "demo-jansetu-ai").strip() or "demo-jansetu-ai"
    if project_id == "jansetu-ai-6bbcb":
        print("REFUSED: Refusing to run E2E emulator seed against live project jansetu-ai-6bbcb.", file=sys.stderr)
        return 2

    settings = Settings(
        _env_file=None,
        app_env="test",
        demo_mode=True,
        firebase_project_id=project_id,
        google_application_credentials=None,
        firestore_emulator_host=emulator_host,
    )
    mgr = FirestoreClientManager(settings)
    repo = FirestoreRepository(mgr)
    ctx = AccessContext(actor_role="system")

    recs = _records()
    for col, did, data in recs:
        if args.cleanup:
            repo.delete(col, did, ctx)
        else:
            existing = repo.get(col, did, ctx)
            if existing is None:
                repo.create(col, did, data, ctx)
            else:
                repo.update(col, did, data, ctx)
    mgr.reset()
    print(f"E2E emulator fixtures {'cleaned' if args.cleanup else 'seeded'}: {len(recs)} records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
