import type {
  ApplicationChannel,
  ApprovalState,
  BeneficiaryType,
  CoverageStatus,
  DomainSlug,
  FactValueType,
  JurisdictionLevel,
  RuleCoverageLevel,
  SensitivityLevel,
  SupportedLocale,
} from "./enums";

export type LocalizedText = Partial<Record<SupportedLocale, string>>;

export interface JurisdictionSpec {
  level: JurisdictionLevel;
  state_codes: string[];
  district_codes: string[];
}

export interface BenefitSummary {
  benefit_type: string;
  amount_inr?: number | null;
  amount_description: Partial<LocalizedText>;
  recurring: boolean;
}

export interface DomainDoc {
  id: DomainSlug;
  slug: DomainSlug;
  name: LocalizedText;
  display_order: number;
}

export interface SourceVersionDoc {
  id: string;
  source_id: string;
  version: number;
  url: string;
  publisher: string;
  document_title: string;
  evidence_locator: string;
  checksum: string;
  retrieved_at: string;
  reviewed_at?: string | null;
  reviewer_id?: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
  approval_state: ApprovalState;
  supersedes_id?: string | null;
  is_synthetic: boolean;
}

export interface SchemeDoc {
  id: string;
  canonical_slug: string;
  primary_domain_id: DomainSlug;
  secondary_tags: string[];
  beneficiary_type: BeneficiaryType;
  active_version_id?: string | null;
  is_synthetic: boolean;
}

export interface SchemeVersionDoc {
  id: string;
  scheme_id: string;
  revision: number;
  official_name: string;
  aliases: Partial<Record<SupportedLocale, string[]>>;
  jurisdiction: JurisdictionSpec;
  beneficiary_type: BeneficiaryType;
  coverage_status: CoverageStatus;
  coverage_level: RuleCoverageLevel;
  application_channel: ApplicationChannel;
  official_url?: string | null;
  benefit: BenefitSummary;
  effective_from?: string | null;
  effective_to?: string | null;
  application_deadline?: string | null;
  processing_time_text: Partial<LocalizedText>;
  issuing_authority: string;
  source_version_ids: string[];
  published_at?: string | null;
  is_immutable: boolean;
  is_synthetic: boolean;
}

export interface SchemeLocalizationDoc {
  id: string;
  scheme_version_id: string;
  locale: SupportedLocale;
  title: string;
  summary: string;
  eligibility_overview: string;
  important_notes: string[];
  source_version_ids: string[];
  reviewed_at?: string | null;
  is_synthetic: boolean;
}

export interface QuestionOption {
  value: string;
  labels: LocalizedText;
}

export interface QuestionFieldDoc {
  id: string;
  fact_key: string;
  value_type: FactValueType;
  units?: string | null;
  sensitivity: SensitivityLevel;
  prompts: LocalizedText;
  help_text: Partial<LocalizedText>;
  options: QuestionOption[];
  min_value?: number | null;
  max_value?: number | null;
  source_version_ids: string[];
  is_synthetic: boolean;
}
