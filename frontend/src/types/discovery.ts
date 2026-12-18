import type { BenefitSummary, JurisdictionSpec } from "./catalogue";
import type {
  ApplicationChannel,
  BeneficiaryType,
  DomainSlug,
  FactValueType,
  RuleCoverageLevel,
  SupportedLocale,
} from "./enums";

export interface InferredFactItem {
  fact_key: string;
  value: string | number | boolean;
  value_type: FactValueType;
  confidence: number;
  confirmed: false;
  needs_explicit_confirmation: boolean;
  source_phrase?: string | null;
}

export interface ExtractedIntent {
  normalized_query: string;
  detected_language: SupportedLocale;
  primary_domain: DomainSlug | null;
  candidate_domains: DomainSlug[];
  assistance_required: string | null;
  beneficiary_type: BeneficiaryType | null;
  state_code: string | null;
  keywords: string[];
  inferred_facts: InferredFactItem[];
  missing_context: string[];
  ambiguous: boolean;
  clarifying_prompt: string | null;
  provider_used: "sarvam" | "gemini" | "rule_fallback";
  model_used: string | null;
}

export interface DiscoverySearchRequest {
  query: string;
  language_code?: SupportedLocale | null;
  state_code?: string | null;
  domain_hint?: DomainSlug | null;
  limit?: number;
}

export interface SchemeSourceReference {
  source_version_id: string;
  source_url: string | null;
  publisher: string;
  retrieved_at: string | null;
}

export interface DiscoveryCandidateItem {
  scheme_id: string;
  canonical_slug: string;
  scheme_version_id: string;
  revision: number;
  primary_domain_id: DomainSlug;
  official_name: string;
  localized_title: string;
  localized_summary: string;
  beneficiary_type: BeneficiaryType;
  jurisdiction: JurisdictionSpec;
  application_channel: ApplicationChannel;
  coverage_status: "REVIEWED_DISCOVERY" | "WORKFLOW_READY";
  coverage_level: RuleCoverageLevel;
  official_url: string | null;
  benefit_summary: BenefitSummary;
  source_references: SchemeSourceReference[];
  match_score: number;
  match_reasons: string[];
}

export interface DiscoverySearchResponse {
  session_id: string;
  locale: SupportedLocale;
  intent: ExtractedIntent;
  candidates: DiscoveryCandidateItem[];
  total_matched: number;
  catalogue_empty: boolean;
  no_match: boolean;
  fallback_used: boolean;
  notice: string | null;
  disclaimer: string;
}
