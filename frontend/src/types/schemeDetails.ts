import type { BenefitSummary, JurisdictionSpec } from "./catalogue";
import type { ConditionEvaluationDetail, MissingFactDetail } from "./eligibility";
import type {
  ApplicationChannel,
  ApprovalState,
  BeneficiaryType,
  DomainSlug,
  RuleCoverageLevel,
  SupportedLocale,
  TriStateResult,
} from "./enums";

export type FreshnessState = "fresh" | "expiring_soon" | "unverified_date";

export interface SourceEvidenceDetail {
  source_version_id: string;
  source_id: string;
  version: number;
  url?: string | null;
  publisher: string;
  document_title: string;
  evidence_locator: string;
  retrieved_at: string;
  reviewed_at?: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
  approval_state: ApprovalState;
  freshness_state: FreshnessState;
}

export interface EligibilityCriterionSummary {
  rule_id: string;
  field_key: string;
  operator: string;
  expected_summary: string;
  reason_code: string;
  source_version_id: string;
  is_exclusion: boolean;
}

export interface DocumentAlternativeMemberDetail {
  document_type_id: string;
  code: string;
  label: string;
  issuer?: string | null;
  validity_days?: number | null;
  is_preferred: boolean;
  note?: string | null;
}

export type DocumentApplicability =
  | "required"
  | "applicable_confirmed"
  | "conditional_unconfirmed"
  | "not_applicable";

export interface ConditionalDocumentGroupDetail {
  group_id: string;
  title: string;
  min_required: number;
  is_mandatory: boolean;
  applicability: DocumentApplicability;
  condition_description?: string | null;
  source_version_id: string;
  availability_assumed: false;
  members: DocumentAlternativeMemberDetail[];
}

export interface PersonalizedAssessmentSnapshot {
  overall_status: TriStateResult;
  evaluation_id?: string | null;
  satisfied_conditions: ConditionEvaluationDetail[];
  failed_conditions: ConditionEvaluationDetail[];
  missing_facts: MissingFactDetail[];
  contradictory_fields: string[];
  evaluated_at?: string | null;
}

export interface SchemeFieldAvailability {
  has_amount_inr: boolean;
  has_application_deadline: boolean;
  has_processing_timeline: boolean;
  has_official_contact: boolean;
  has_document_requirements: boolean;
  has_important_notes: boolean;
}

export interface SchemeDetailsResponse {
  session_id: string;
  locale: SupportedLocale;
  scheme_id: string;
  scheme_version_id: string;
  revision: number;
  primary_domain_id: DomainSlug;
  official_name: string;
  localized_title: string;
  aliases: string[];
  overview_summary: string;
  eligibility_overview: string;
  important_notes: string[];
  benefit_summary: BenefitSummary;
  beneficiary_type: BeneficiaryType;
  jurisdiction: JurisdictionSpec;
  coverage_status: "REVIEWED_DISCOVERY" | "WORKFLOW_READY";
  coverage_level: RuleCoverageLevel;
  criteria: EligibilityCriterionSummary[];
  exclusions: EligibilityCriterionSummary[];
  personalized_assessment?: PersonalizedAssessmentSnapshot | null;
  document_groups: ConditionalDocumentGroupDetail[];
  application_channel: ApplicationChannel;
  official_url?: string | null;
  portal_deep_links: string[];
  effective_from?: string | null;
  effective_to?: string | null;
  application_deadline?: string | null;
  processing_timeline?: string | null;
  official_contact_info?: string | null;
  issuing_authority: string;
  published_at?: string | null;
  last_reviewed_at?: string | null;
  freshness_status: FreshnessState;
  source_references: SourceEvidenceDetail[];
  availability: SchemeFieldAvailability;
  spoken_explanation: string;
  disclaimer: string;
}
