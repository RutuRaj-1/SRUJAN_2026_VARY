import type { QuestionOption } from "./catalogue";
import type { SchemeSourceReference } from "./discovery";
import type {
  FactProvenance,
  FactValueType,
  RuleCoverageLevel,
  SensitivityLevel,
  SupportedLocale,
  TriStateResult,
} from "./enums";
import type { RuleEvaluationDetail } from "./session";

export type QuestionInputKind =
  | "multiple_choice"
  | "boolean"
  | "numeric"
  | "date"
  | "text";

export type QuestionCategory =
  | "personal"
  | "residence"
  | "income"
  | "social_family"
  | "education"
  | "employment_domain";

export type QuestionUiControl =
  | "cards"
  | "radio"
  | "select"
  | "boolean"
  | "numeric"
  | "date"
  | "text";

export interface ConditionEvaluationDetail {
  rule_id: string;
  field_key: string;
  result: TriStateResult;
  reason_code: string;
  source_version_id: string;
  source_url?: string | null;
  publisher?: string | null;
}

export interface MissingFactDetail {
  field_key: string;
  reason_code: string;
  source_version_id: string;
  contradictory: boolean;
}

export interface SchemeEligibilityAssessment {
  evaluation_id: string;
  scheme_id: string;
  scheme_version_id: string;
  revision: number;
  official_name: string;
  overall_status: TriStateResult;
  coverage_level: RuleCoverageLevel;
  satisfied_conditions: ConditionEvaluationDetail[];
  failed_conditions: ConditionEvaluationDetail[];
  missing_facts: MissingFactDetail[];
  contradictory_fields: string[];
  reason_codes: string[];
  rule_details: RuleEvaluationDetail[];
  source_references: SchemeSourceReference[];
  fact_ids_used: string[];
  unconfirmed_facts_ignored_count: number;
  evaluated_at: string;
  document_readiness_separate_note: string;
}

export interface SkippedCandidateReason {
  scheme_id: string;
  scheme_version_id?: string | null;
  reason:
    | "not_found"
    | "not_workflow_ready"
    | "stale_or_unpublished"
    | "expired"
    | "unapproved_source"
    | "synthetic_blocked"
    | "no_complete_rules";
  detail: string;
}

export interface EligibilityEvaluateResponse {
  session_id: string;
  evaluated_at: string;
  assessments: SchemeEligibilityAssessment[];
  skipped_candidates: SkippedCandidateReason[];
  invalidated_evaluation_ids: string[];
  facts_fingerprint: string;
  unconfirmed_facts_ignored: string[];
  contradictory_fact_keys: string[];
  disclaimer: string;
}

export interface EligibilitySummaryCounts {
  eligible: number;
  potentially_eligible: number;
  unmet: number;
  skipped_gate: number;
}

export interface PrioritizedQuestionItem {
  fact_key: string;
  value_type: FactValueType;
  input_kind: QuestionInputKind;
  category?: QuestionCategory;
  ui_control?: QuestionUiControl;
  units?: string | null;
  sensitivity: SensitivityLevel;
  prompt: string;
  help_text?: string | null;
  prompts: Partial<Record<SupportedLocale, string>>;
  help_texts: Partial<Record<SupportedLocale, string>>;
  options: QuestionOption[];
  min_value?: number | null;
  max_value?: number | null;
  schemes_resolved_count: number;
  scheme_ids: string[];
  is_contradictory: boolean;
  is_skipped: boolean;
  is_conditional_followup?: boolean;
  source_version_ids: string[];
}

export interface AnsweredFactItem {
  fact_id: string;
  fact_key: string;
  value: string | number | boolean;
  value_type: FactValueType;
  units?: string | null;
  provenance: FactProvenance;
  confirmed: boolean;
  confirmed_at?: string | null;
  updated_at: string;
  prompt?: string | null;
  category?: QuestionCategory;
  input_kind: QuestionInputKind;
  options: QuestionOption[];
  min_value?: number | null;
  max_value?: number | null;
}

export interface SubmitAnswerRequest {
  fact_key: string;
  action: "confirm" | "skip";
  value?: string | number | boolean | null;
  provenance: FactProvenance;
  explicit_confirmation: boolean;
  locale?: SupportedLocale;
}

export interface QuestionnaireStateResponse {
  session_id: string;
  locale: SupportedLocale;
  questions: PrioritizedQuestionItem[];
  answered_facts: AnsweredFactItem[];
  skipped_fact_keys: string[];
  total_active_questions: number;
  remaining_questions: number;
  assessment_complete: boolean;
  can_proceed_to_schemes: boolean;
  summary_counts: EligibilitySummaryCounts;
  evaluation: EligibilityEvaluateResponse;
  disclaimer: string;
}
