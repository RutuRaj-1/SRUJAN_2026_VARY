export type DomainSlug =
  | "social_welfare"
  | "energy_ev"
  | "finance_banking"
  | "education"
  | "women_empowerment";

export type SupportedLocale =
  | "mr-IN"
  | "hi-IN"
  | "en-IN"
  | "bn-IN"
  | "te-IN"
  | "ta-IN"
  | "gu-IN";

export type JurisdictionLevel = "central" | "state" | "district";

export type BeneficiaryType =
  | "individual"
  | "household"
  | "student"
  | "senior_citizen"
  | "woman"
  | "farmer"
  | "business";

export type CoverageStatus =
  | "DRAFT"
  | "REVIEWED_DISCOVERY"
  | "WORKFLOW_READY"
  | "STALE"
  | "ARCHIVED";

export type ApprovalState = "DRAFT" | "APPROVED" | "REJECTED" | "SUPERSEDED";

export type ApplicationChannel =
  | "official_portal"
  | "institutional"
  | "bank"
  | "dealer"
  | "service_centre"
  | "offline"
  | "hybrid";

export type RuleCoverageLevel = "complete" | "partial" | "incomplete" | "disputed";
export type TriStateResult = "PASS" | "FAIL" | "UNKNOWN";
export type LogicalOperator = "AND" | "OR" | "NOT";
export type ComparisonOperator =
  | "EQ"
  | "NEQ"
  | "IN"
  | "NOT_IN"
  | "LT"
  | "LTE"
  | "GT"
  | "GTE"
  | "BETWEEN";

export type FactValueType = "string" | "integer" | "number" | "boolean" | "date" | "enum";
export type SensitivityLevel = "low" | "medium" | "high";
export type FactProvenance =
  | "user_text"
  | "user_mcq"
  | "user_voice_confirmed"
  | "ocr_confirmed"
  | "system_inferred";

export type DocumentStatus =
  | "NOT_PROVIDED"
  | "REPORTED_AVAILABLE"
  | "OCR_UNCERTAIN"
  | "CONFIRMED_PRESENT"
  | "POSSIBLY_EXPIRED"
  | "POSSIBLE_MISMATCH"
  | "NOT_APPLICABLE"
  | "HUMAN_REVIEW_NEEDED";

export type DependencyRelation =
  | "REQUIRES"
  | "ISSUED_BY"
  | "CORRECTED_BY"
  | "RENEWED_BY"
  | "ALTERNATIVE_TO";

export type WorkflowStage =
  | "locale"
  | "need_intake"
  | "discovery"
  | "eligibility"
  | "scheme_detail"
  | "application_guide"
  | "document_resolution"
  | "readiness_review"
  | "follow_up";

export type PlanStatus =
  | "DRAFT"
  | "SCREENING"
  | "BLOCKED"
  | "READY_FOR_REVIEW"
  | "HANDED_OFF"
  | "SUBMISSION_REPORTED"
  | "CORRECTION_REPORTED"
  | "OUTCOME_REPORTED"
  | "CLOSED";

export type TaskStatus =
  | "PENDING"
  | "IN_PROGRESS"
  | "BLOCKED"
  | "COMPLETED_BY_USER"
  | "SKIPPED";

export type StatusProvenance = "user_reported" | "system_derived" | "official_verified";
