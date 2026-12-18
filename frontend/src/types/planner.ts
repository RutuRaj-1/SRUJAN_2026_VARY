import type { LocalizedText } from "./catalogue";
import type { SchemeSourceReference } from "./discovery";
import type { DocumentReadinessSummary } from "./documentChecks";
import type {
  ApplicationChannel,
  StatusProvenance,
  SupportedLocale,
  TaskStatus,
  TriStateResult,
} from "./enums";
import type { PlanDoc } from "./session";

export interface PlanTaskStepDetail {
  step_number?: number | null;
  description?: string | null;
  completion_criteria?: string | null;
  expected_input_type?:
    | "info_read"
    | "portal_action"
    | "document_check"
    | "self_confirm"
    | null;
  official_deep_link?: string | null;
  illustration_ref?: string | null;
  issuing_authority?: string | null;
  offline_channel?: string | null;
  known_fee_inr?: number | null;
  known_timeline_text?: string | null;
  required_document_ids: string[];
  required_document_labels: string[];
}

export interface PlanTaskView {
  id: string;
  plan_id: string;
  session_id: string;
  owner_id?: string | null;
  order: number;
  task_type: "application_step" | "prerequisite_service" | "document_group";
  source_ref_id: string;
  source_version_id: string;
  title: LocalizedText;
  localized_title: string;
  status: TaskStatus;
  is_mandatory: boolean;
  depends_on_task_ids: string[];
  blocker_reason?: string | null;
  completion_provenance?: StatusProvenance | null;
  completed_at?: string | null;
  step_detail: PlanTaskStepDetail;
  voice_explanation: string;
  source_references: SchemeSourceReference[];
}

export interface EligibilitySnapshotSummary {
  evaluation_id?: string | null;
  overall_result?: TriStateResult | null;
  missing_fields: string[];
  unmet_reason_codes: string[];
}

export interface PlanResponse {
  plan: PlanDoc;
  locale: SupportedLocale;
  scheme_id: string;
  scheme_version_id: string;
  scheme_title: string;
  application_portal_url?: string | null;
  application_channel: ApplicationChannel;
  eligibility_summary: EligibilitySnapshotSummary;
  readiness_summary: DocumentReadinessSummary;
  tasks: PlanTaskView[];
  mandatory_total: number;
  mandatory_completed: number;
  optional_total: number;
  optional_completed: number;
  unresolved_prerequisite_count: number;
  can_proceed_to_review: boolean;
  recomputed: boolean;
  recompute_reasons: string[];
  preserved_completed_count: number;
  steps_published: boolean;
  voice_summary_text: string;
  disclaimer: string;
}

export interface PlanTaskUpdateRequest {
  expected_revision: number;
  status: TaskStatus;
  explicit_confirmation: boolean;
  locale?: SupportedLocale;
}
