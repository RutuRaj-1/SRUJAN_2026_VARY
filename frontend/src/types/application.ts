import type { SchemeSourceReference } from "./discovery";
import type { DocumentGroupReadiness, DocumentReadinessSummary } from "./documentChecks";
import type {
  ApplicationChannel,
  PlanStatus,
  StatusProvenance,
  SupportedLocale,
  TriStateResult,
} from "./enums";

export type ReadinessCategory = "ready" | "action_required" | "unable_to_assess";
export type FreshnessCheckStatus =
  | "fresh"
  | "expiring_soon"
  | "unverified_date"
  | "stale"
  | "expired";

export interface ReadinessIssue {
  issue_id: string;
  category: "selection" | "freshness" | "eligibility" | "documents" | "prerequisites" | "tasks";
  severity: "blocker" | "warning";
  message: string;
  recommended_route: "/need" | "/eligibility" | "/schemes" | "/apply" | "/documents";
  recommended_action_label: string;
}

export interface SubmissionChannelInstructions {
  channel: ApplicationChannel;
  issuing_authority: string;
  official_url?: string | null;
  application_deadline?: string | null;
  processing_timeline_text?: string | null;
  grievance_channels: string[];
  official_tracking_links: string[];
  submission_notes: string[];
}

export interface ApplicationReadinessResponse {
  session_id: string;
  locale: SupportedLocale;
  readiness_category: ReadinessCategory;
  reasons: string[];
  issues: ReadinessIssue[];
  scheme_id?: string | null;
  scheme_version_id?: string | null;
  scheme_title?: string | null;
  source_freshness?: FreshnessCheckStatus | null;
  source_references: SchemeSourceReference[];
  eligibility_status?: TriStateResult | null;
  missing_eligibility_fields: string[];
  unmet_reason_codes: string[];
  document_summary?: DocumentReadinessSummary | null;
  document_groups: DocumentGroupReadiness[];
  unresolved_prerequisite_count: number;
  plan_id?: string | null;
  plan_revision?: number | null;
  plan_status?: PlanStatus | null;
  mandatory_tasks_completed: number;
  mandatory_tasks_total: number;
  completed_task_titles: string[];
  pending_or_blocked_task_titles: string[];
  submission_instructions?: SubmissionChannelInstructions | null;
  can_record_submission: boolean;
  voice_summary_text: string;
  disclaimer: string;
}

export interface SubmissionConfirmRequest {
  explicit_confirmation: boolean;
  expected_plan_revision?: number | null;
  submission_channel?: ApplicationChannel | null;
  reference_number?: string | null;
  locale?: SupportedLocale;
}

export interface StatusEventCreateRequest {
  event_type: "SUBMISSION_REPORTED" | "CORRECTION_REPORTED" | "OUTCOME_REPORTED";
  status: "SUBMISSION_REPORTED" | "CORRECTION_REPORTED" | "OUTCOME_REPORTED" | "CLOSED";
  provenance: StatusProvenance;
  reference_number?: string | null;
  locale?: SupportedLocale;
}

export interface StatusEventView {
  id: string;
  plan_id: string;
  session_id: string;
  event_type: string;
  status: PlanStatus;
  provenance: StatusProvenance;
  provenance_label: string;
  is_official_verified: boolean;
  masked_reference?: string | null;
  scheme_id: string;
  scheme_version_id: string;
  recorded_at: string;
}

export interface ApplicationStatusResponse {
  session_id: string;
  locale: SupportedLocale;
  scheme_id: string;
  scheme_version_id: string;
  scheme_title: string;
  plan_id: string;
  plan_revision: number;
  plan_status: PlanStatus;
  submitted_at?: string | null;
  masked_reference?: string | null;
  latest_provenance?: StatusProvenance | null;
  events: StatusEventView[];
  follow_up_instructions: string[];
  processing_timeline_text?: string | null;
  grievance_channels: string[];
  official_tracking_links: string[];
  source_references: SchemeSourceReference[];
  voice_summary_text: string;
  disclaimer: string;
}
