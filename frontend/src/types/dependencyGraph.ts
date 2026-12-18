import type { JurisdictionSpec } from "./catalogue";
import type { SchemeSourceReference } from "./discovery";
import type { DocumentReadinessSummary } from "./documentChecks";
import type { DependencyRelation, SupportedLocale } from "./enums";

export type NodeVisualStatus = "resolved" | "available" | "missing" | "blocked";

export interface DependencyGraphNode {
  node_id: string;
  node_type: "document_group" | "document_type" | "prerequisite_service";
  ref_id: string;
  label: string;
  status: NodeVisualStatus;
  required_before_submission: boolean;
  generated_during_application: boolean;
  is_recommended_path: boolean;
  official_url?: string | null;
}

export interface DependencyGraphEdgeView {
  edge_id: string;
  from_node_id: string;
  to_node_id: string;
  relation: DependencyRelation;
  in_recommended_path: boolean;
  is_cycle_edge: boolean;
}

export interface ResolutionTaskItem {
  task_id: string;
  order: number;
  target_document_id: string;
  target_document_label: string;
  task_status: "resolved" | "available" | "blocked";
  action_relation: DependencyRelation | "GENERATED_IN_APP" | "NO_VERIFIED_SERVICE";
  required_before_submission: boolean;
  generated_during_application: boolean;
  service_available: boolean;
  service_id?: string | null;
  service_title?: string | null;
  jurisdiction?: JurisdictionSpec | null;
  issuing_authority: string;
  official_url?: string | null;
  offline_channel?: string | null;
  known_fee_inr?: number | null;
  known_timeline_text?: string | null;
  application_procedure: string[];
  prerequisite_document_ids: string[];
  prerequisite_document_labels: string[];
  unblocked_target_ids: string[];
  group_ids: string[];
  source_references: SchemeSourceReference[];
  voice_explanation: string;
}

export interface AlternativePathOption {
  document_type_id: string;
  label: string;
  current_doc_status: string;
  steps_required: number;
  is_recommended: boolean;
  service_available: boolean;
  generated_during_application: boolean;
  summary_reason: string;
}

export interface GroupAlternativeRecommendation {
  group_id: string;
  group_title: string;
  recommended_document_id?: string | null;
  recommended_document_label?: string | null;
  alternatives: AlternativePathOption[];
}

export interface DependencyResolutionResponse {
  session_id: string;
  locale: SupportedLocale;
  scheme_id: string;
  scheme_version_id: string;
  scheme_title: string;
  readiness_summary: DocumentReadinessSummary;
  tasks: ResolutionTaskItem[];
  completed_tasks_skipped_count: number;
  before_submission_doc_ids: string[];
  generated_in_app_doc_ids: string[];
  alternative_recommendations: GroupAlternativeRecommendation[];
  graph_nodes: DependencyGraphNode[];
  graph_edges: DependencyGraphEdgeView[];
  cycles_detected: string[][];
  unavailable_service_doc_ids: string[];
  voice_summary_text: string;
  disclaimer: string;
}
