import type { LocalizedText } from "./catalogue";
import type {
  DocumentStatus,
  DomainSlug,
  FactProvenance,
  FactValueType,
  PlanStatus,
  RuleCoverageLevel,
  StatusProvenance,
  SupportedLocale,
  TaskStatus,
  TriStateResult,
  WorkflowStage,
} from "./enums";

export interface SessionDoc {
  id: string;
  owner_id?: string | null;
  guest_token_hash?: string | null;
  locale: SupportedLocale;
  voice_output_enabled: boolean;
  consent_accepted: boolean;
  active_stage: WorkflowStage;
  confirmed_need_query?: string | null;
  confirmed_domain_id?: DomainSlug | null;
  confirmed_state_code?: string | null;
  candidate_scheme_ids?: string[];
  candidate_scheme_version_ids?: string[];
  skipped_fact_keys?: string[];
  selected_scheme_id?: string | null;
  selected_scheme_version_id?: string | null;
  active_plan_id?: string | null;
  created_at: string;
  updated_at: string;
  expires_at: string;
}

export interface FactDoc {
  id: string;
  session_id: string;
  owner_id?: string | null;
  fact_key: string;
  value: string | number | boolean;
  value_type: FactValueType;
  units?: string | null;
  provenance: FactProvenance;
  confirmed: boolean;
  confirmed_at?: string | null;
  updated_at: string;
}

export interface DocumentCheckDoc {
  id: string;
  session_id: string;
  owner_id?: string | null;
  document_type_id: string;
  status: DocumentStatus;
  reported_available?: boolean | null;
  extracted_fields: Record<string, unknown>;
  confirmed_fields: Record<string, unknown>;
  ocr_confidence?: number | null;
  expiry_date?: string | null;
  mismatch_notes: string[];
  is_synthetic_sample: boolean;
  updated_at: string;
}

export interface RuleEvaluationDetail {
  rule_id: string;
  result: TriStateResult;
  reason_code: string;
  source_version_id: string;
  satisfied_fields: string[];
  unmet_fields: string[];
  unknown_fields: string[];
}

export interface EvaluationDoc {
  id: string;
  session_id: string;
  owner_id?: string | null;
  scheme_id: string;
  scheme_version_id: string;
  overall_result: TriStateResult;
  coverage_level: RuleCoverageLevel;
  rule_details: RuleEvaluationDetail[];
  fact_ids_used: string[];
  evaluated_at: string;
}

export interface PlanDoc {
  id: string;
  session_id: string;
  owner_id?: string | null;
  scheme_id: string;
  scheme_version_id: string;
  evaluation_id?: string | null;
  revision: number;
  stage: WorkflowStage;
  status: PlanStatus;
  blocked_by_task_ids: string[];
  current_task_id?: string | null;
  readiness_percent?: number | null;
  created_at: string;
  updated_at: string;
}

export interface PlanTaskDoc {
  id: string;
  plan_id: string;
  session_id: string;
  owner_id?: string | null;
  order: number;
  task_type: "application_step" | "prerequisite_service" | "document_group";
  source_ref_id: string;
  source_version_id: string;
  title: LocalizedText;
  status: TaskStatus;
  depends_on_task_ids: string[];
  blocker_reason?: string | null;
  completion_provenance?: StatusProvenance | null;
  completed_at?: string | null;
}

export interface StatusEventDoc {
  id: string;
  plan_id: string;
  session_id: string;
  owner_id?: string | null;
  event_type:
    | "STAGE_CHANGED"
    | "PLAN_STATUS_CHANGED"
    | "TASK_CONFIRMED"
    | "SUBMISSION_REPORTED"
    | "CORRECTION_REPORTED"
    | "OUTCOME_REPORTED";
  status: PlanStatus;
  provenance: StatusProvenance;
  masked_reference?: string | null;
  recorded_at: string;
}
