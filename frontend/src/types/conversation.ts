import type {
  DiscoveryCandidateItem,
  InferredFactItem,
  SchemeSourceReference,
} from "./discovery";
import type { DomainSlug, SupportedLocale, WorkflowStage } from "./enums";

export type ConversationActionType =
  | "confirm_fact"
  | "select_scheme"
  | "confirm_document"
  | "complete_task"
  | "navigate";

export interface ConversationHistoryTurn {
  role: "citizen" | "assistant";
  text: string;
}

export interface ConversationMessageRequest {
  message: string;
  stage: WorkflowStage;
  locale?: SupportedLocale;
  input_mode?: "text" | "voice";
  recent_turns?: ConversationHistoryTurn[];
  client_message_id?: string | null;
  persist?: boolean;
  include_discovery?: boolean;
  domain_hint?: DomainSlug | null;
  state_code?: string | null;
}

export interface ConversationSuggestedAction {
  action_id: string;
  action_type: ConversationActionType;
  label: string;
  description: string;
  route?: string | null;
  requires_explicit_confirmation: true;
  payload: Record<string, unknown>;
}

export interface NavigationRecommendation {
  route:
    | "/"
    | "/need"
    | "/eligibility"
    | "/schemes"
    | "/apply"
    | "/documents"
    | "/review"
    | "/follow-up";
  stage: WorkflowStage;
  label: string;
  reason: string;
}

export interface ConversationMessageResponse {
  session_id: string;
  stage: WorkflowStage;
  locale: SupportedLocale;
  reply_text: string;
  source_references: SchemeSourceReference[];
  suggested_actions: ConversationSuggestedAction[];
  clarifying_questions: string[];
  navigation_recommendation?: NavigationRecommendation | null;
  refusal_reason?: string | null;
  provider_used: "sarvam" | "gemini" | "grounded_fallback";
  model_used?: string | null;
  fallback_used: boolean;
  grounded: boolean;
  disclaimer: string;
  client_message_id?: string | null;
  idempotent_replay?: boolean;
  discovery_candidates?: DiscoveryCandidateItem[];
  discovery_ambiguous?: boolean;
  discovery_no_match?: boolean;
  discovery_catalogue_empty?: boolean;
  discovery_disclaimer?: string | null;
  inferred_facts?: InferredFactItem[];
}

export interface PersistedConversationTurn {
  id: string;
  role: "citizen" | "assistant";
  stage: WorkflowStage;
  locale: SupportedLocale;
  input_mode: "text" | "voice";
  text: string;
  client_message_id?: string | null;
  provider_used?: "sarvam" | "gemini" | "grounded_fallback" | null;
  fallback_used: boolean;
  source_references: SchemeSourceReference[];
  suggested_actions: ConversationSuggestedAction[];
  clarifying_questions: string[];
  navigation_recommendation?: NavigationRecommendation | null;
  refusal_reason?: string | null;
  discovery_candidates: DiscoveryCandidateItem[];
  discovery_ambiguous: boolean;
  discovery_no_match: boolean;
  discovery_catalogue_empty: boolean;
  discovery_disclaimer?: string | null;
  inferred_facts: InferredFactItem[];
  created_at: string;
}

export interface ConversationHistoryResponse {
  session_id: string;
  turns: PersistedConversationTurn[];
  total_count: number;
  max_persisted_turns: number;
}
