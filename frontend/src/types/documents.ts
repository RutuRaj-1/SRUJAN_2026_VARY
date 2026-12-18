import type { JurisdictionSpec, LocalizedText } from "./catalogue";
import type { DependencyRelation } from "./enums";
import type { RuleExpression } from "./rules";

export interface DocumentTypeDoc {
  id: string;
  code: string;
  labels: LocalizedText;
  issuer: string;
  validity_days?: number | null;
  metadata_fields: string[];
  source_version_ids: string[];
  is_synthetic: boolean;
}

export interface DocumentGroupDoc {
  id: string;
  scheme_version_id: string;
  title: LocalizedText;
  min_required: number;
  condition_expression?: RuleExpression | null;
  source_version_id: string;
  is_mandatory: boolean;
  is_synthetic: boolean;
}

export interface DocumentGroupMemberDoc {
  id: string;
  group_id: string;
  document_type_id: string;
  is_preferred: boolean;
  notes: Partial<LocalizedText>;
  is_synthetic: boolean;
}

export interface PrerequisiteServiceDoc {
  id: string;
  title: LocalizedText;
  jurisdiction: JurisdictionSpec;
  issuer: string;
  official_url?: string | null;
  offline_channel: Partial<LocalizedText>;
  known_fee_inr?: number | null;
  known_timeline_text: Partial<LocalizedText>;
  active_version: number;
  source_version_ids: string[];
  is_synthetic: boolean;
}

export type DependencyFromNodeType =
  | "document_type"
  | "document_group"
  | "prerequisite_service"
  | "scheme_version";

export type DependencyToNodeType =
  | "prerequisite_service"
  | "document_type"
  | "application_step";

export interface DependencyEdgeDoc {
  id: string;
  from_node_type: DependencyFromNodeType;
  from_node_id: string;
  to_node_type: DependencyToNodeType;
  to_node_id: string;
  relation: DependencyRelation;
  condition_expression?: RuleExpression | null;
  source_version_id: string;
  is_synthetic: boolean;
}

export interface ApplicationStepDoc {
  id: string;
  parent_type: "scheme_version" | "prerequisite_service";
  parent_id: string;
  step_number: number;
  title: LocalizedText;
  description: LocalizedText;
  completion_criteria: LocalizedText;
  depends_on_step_ids: string[];
  expected_input_type: "info_read" | "portal_action" | "document_check" | "self_confirm";
  official_deep_link?: string | null;
  illustration_ref?: string | null;
  source_version_id: string;
  is_synthetic: boolean;
}
