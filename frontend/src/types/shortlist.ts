import type { BenefitSummary, JurisdictionSpec } from "./catalogue";
import type { SchemeSourceReference } from "./discovery";
import type {
  ConditionEvaluationDetail,
  MissingFactDetail,
  SkippedCandidateReason,
} from "./eligibility";
import type {
  ApplicationChannel,
  BeneficiaryType,
  DomainSlug,
  RuleCoverageLevel,
  SupportedLocale,
  TriStateResult,
} from "./enums";

export interface DocumentGroupSummaryItem {
  group_id: string;
  title: string;
  min_required: number;
  is_mandatory: boolean;
  document_labels: string[];
}

export interface ShortlistedSchemeItem {
  evaluation_id: string;
  scheme_id: string;
  scheme_version_id: string;
  revision: number;
  primary_domain_id: DomainSlug;
  official_name: string;
  localized_title: string;
  localized_summary: string;
  eligibility_overview: string;
  beneficiary_type: BeneficiaryType;
  jurisdiction: JurisdictionSpec;
  application_channel: ApplicationChannel;
  coverage_status: "REVIEWED_DISCOVERY" | "WORKFLOW_READY";
  coverage_level: RuleCoverageLevel;
  official_url?: string | null;
  benefit_summary: BenefitSummary;
  overall_status: TriStateResult;
  relevance_score: number;
  satisfied_conditions: ConditionEvaluationDetail[];
  failed_conditions: ConditionEvaluationDetail[];
  missing_facts: MissingFactDetail[];
  contradictory_fields: string[];
  reason_codes: string[];
  source_references: SchemeSourceReference[];
  document_requirements: DocumentGroupSummaryItem[];
  evaluated_at: string;
}

export interface ShortlistGroupCounts {
  eligible: number;
  potentially_eligible: number;
  unmet: number;
  total: number;
}

export interface SchemeShortlistResponse {
  session_id: string;
  locale: SupportedLocale;
  eligible: ShortlistedSchemeItem[];
  potentially_eligible: ShortlistedSchemeItem[];
  unmet: ShortlistedSchemeItem[];
  skipped_candidates: SkippedCandidateReason[];
  counts: ShortlistGroupCounts;
  selected_scheme_id?: string | null;
  selected_scheme_version_id?: string | null;
  invalidated_evaluation_ids: string[];
  refreshed_due_to_stale: boolean;
  voice_summary_text: string;
  disclaimer: string;
}

export interface SelectSchemeResponse {
  session_id: string;
  selected_scheme_id: string;
  selected_scheme_version_id: string;
  overall_status: TriStateResult;
  can_proceed_to_apply: boolean;
  requires_eligibility_clarification: boolean;
  next_recommended_route: "/apply" | "/eligibility" | "/schemes";
  message: string;
  disclaimer: string;
}
