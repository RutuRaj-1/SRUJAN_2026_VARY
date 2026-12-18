"""Canonical enumerations and shared domain constants for JANSETU AI."""

from typing import Literal

DomainSlug = Literal[
    "social_welfare",
    "energy_ev",
    "finance_banking",
    "education",
    "women_empowerment",
]
ALL_DOMAIN_SLUGS: tuple[DomainSlug, ...] = (
    "social_welfare",
    "energy_ev",
    "finance_banking",
    "education",
    "women_empowerment",
)

SupportedLocale = Literal[
    "mr-IN",
    "hi-IN",
    "en-IN",
    "bn-IN",
    "te-IN",
    "ta-IN",
    "gu-IN",
]
ALL_LOCALES: tuple[SupportedLocale, ...] = (
    "mr-IN",
    "hi-IN",
    "en-IN",
    "bn-IN",
    "te-IN",
    "ta-IN",
    "gu-IN",
)

JurisdictionLevel = Literal["central", "state", "district"]

BeneficiaryType = Literal[
    "individual",
    "household",
    "student",
    "senior_citizen",
    "woman",
    "farmer",
    "business",
]

CoverageStatus = Literal[
    "DRAFT",
    "REVIEWED_DISCOVERY",
    "WORKFLOW_READY",
    "STALE",
    "ARCHIVED",
]

ApprovalState = Literal["DRAFT", "APPROVED", "REJECTED", "SUPERSEDED"]

ApplicationChannel = Literal[
    "official_portal",
    "institutional",
    "bank",
    "dealer",
    "service_centre",
    "offline",
    "hybrid",
]

RuleCoverageLevel = Literal["complete", "partial", "incomplete", "disputed"]
TriStateResult = Literal["PASS", "FAIL", "UNKNOWN"]
LogicalOperator = Literal["AND", "OR", "NOT"]
ComparisonOperator = Literal[
    "EQ",
    "NEQ",
    "IN",
    "NOT_IN",
    "LT",
    "LTE",
    "GT",
    "GTE",
    "BETWEEN",
]

FactValueType = Literal["string", "integer", "number", "boolean", "date", "enum"]
SensitivityLevel = Literal["low", "medium", "high"]
FactProvenance = Literal[
    "user_text",
    "user_mcq",
    "user_voice_confirmed",
    "ocr_confirmed",
    "system_inferred",
]

DocumentStatus = Literal[
    "NOT_PROVIDED",
    "REPORTED_AVAILABLE",
    "OCR_UNCERTAIN",
    "CONFIRMED_PRESENT",
    "POSSIBLY_EXPIRED",
    "POSSIBLE_MISMATCH",
    "NOT_APPLICABLE",
    "HUMAN_REVIEW_NEEDED",
]

DependencyRelation = Literal[
    "REQUIRES",
    "ISSUED_BY",
    "CORRECTED_BY",
    "RENEWED_BY",
    "ALTERNATIVE_TO",
]

WorkflowStage = Literal[
    "locale",
    "need_intake",
    "discovery",
    "eligibility",
    "scheme_detail",
    "application_guide",
    "document_resolution",
    "readiness_review",
    "follow_up",
]

PlanStatus = Literal[
    "DRAFT",
    "SCREENING",
    "BLOCKED",
    "READY_FOR_REVIEW",
    "HANDED_OFF",
    "SUBMISSION_REPORTED",
    "CORRECTION_REPORTED",
    "OUTCOME_REPORTED",
    "CLOSED",
]

TaskStatus = Literal[
    "PENDING",
    "IN_PROGRESS",
    "BLOCKED",
    "COMPLETED_BY_USER",
    "SKIPPED",
]

StatusProvenance = Literal["user_reported", "system_derived", "official_verified"]
