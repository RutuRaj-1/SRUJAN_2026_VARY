import type { DocumentStatus, SupportedLocale } from "./enums";
import type { DocumentApplicability } from "./schemeDetails";

export interface DocumentMemberReadiness {
  document_type_id: string;
  code: string;
  label: string;
  issuer: string;
  validity_days?: number | null;
  is_preferred: boolean;
  generated_during_application: boolean;
  note?: string | null;
  status: DocumentStatus;
  reported_available?: boolean | null;
  expiry_date?: string | null;
  confirmed_fields: Record<string, unknown>;
  ocr_confidence?: number | null;
  mismatch_notes: string[];
  is_synthetic_sample: boolean;
  group_satisfied_by_this: boolean;
  updated_at?: string | null;
}

export interface DocumentGroupReadiness {
  group_id: string;
  title: string;
  min_required: number;
  is_mandatory: boolean;
  applicability: DocumentApplicability;
  condition_description?: string | null;
  group_status: DocumentStatus;
  satisfied_count: number;
  is_group_satisfied: boolean;
  counts_toward_readiness: boolean;
  selected_alternative_id?: string | null;
  source_version_id: string;
  members: DocumentMemberReadiness[];
}

export interface DocumentReadinessSummary {
  applicable_groups_total: number;
  satisfied_groups_count: number;
  missing_or_incomplete_groups: number;
  conditional_unconfirmed_groups: number;
  not_applicable_groups: number;
  readiness_percent: number;
  overall_ready: boolean;
  separate_from_eligibility_note: string;
}

export interface DocumentRequirementsResponse {
  session_id: string;
  locale: SupportedLocale;
  scheme_id: string;
  scheme_version_id: string;
  scheme_title: string;
  groups: DocumentGroupReadiness[];
  summary: DocumentReadinessSummary;
  ocr_enabled: boolean;
  image_ocr_available: boolean;
  max_upload_bytes: number;
  voice_summary_text: string;
  disclaimer: string;
}

export interface DocumentCheckSubmitRequest {
  scheme_id?: string | null;
  document_type_id: string;
  action:
    | "confirm_available"
    | "mark_missing"
    | "report_incomplete"
    | "confirm_ocr"
    | "reset";
  reported_available?: boolean | null;
  expiry_date?: string | null;
  confirmed_fields?: Record<string, unknown>;
  ocr_confidence?: number | null;
  mismatch_notes?: string[];
  explicit_confirmation: boolean;
  is_synthetic_sample?: boolean;
  locale?: SupportedLocale;
}

export interface OcrExtractionPreviewResponse {
  session_id: string;
  document_type_id: string;
  filename: string;
  content_type: string;
  extraction_engine: "pypdf_local" | "tesseract_local" | "unavailable";
  status: "extracted_unconfirmed" | "ocr_uncertain" | "ocr_unavailable";
  confidence: number;
  extracted_fields: Record<string, unknown>;
  detected_expiry_date?: string | null;
  warnings: string[];
  persisted_file: false;
  transmitted_to_external_ai: false;
  requires_explicit_confirmation: true;
  disclaimer: string;
}
