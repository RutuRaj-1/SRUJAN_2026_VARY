export type FirestoreState = "unconfigured" | "configured" | "connected" | "unavailable";
export type FirestoreAuthMode = "none" | "emulator" | "service_account" | "adc";

export interface DependencyReadiness {
  firestore_configured: boolean;
  firestore_emulator: boolean;
  firestore_connected: boolean;
  firestore_state: FirestoreState;
  firestore_auth_mode: FirestoreAuthMode;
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
