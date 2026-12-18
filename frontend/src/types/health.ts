export interface DependencyReadiness {
  firestore_configured: boolean;
  firestore_emulator: boolean;
  sarvam_configured: boolean;
  gemini_configured: boolean;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  default_locale: string;
  supported_locales: string[];
  demo_mode: boolean;
  dependencies: DependencyReadiness;
  timestamp_utc: string;
  request_id: string;
}
