import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useTranslation } from "react-i18next";

import { fetchHealth } from "../api/health";
import {
  createGuestSession,
  deleteGuestSession,
  getGuestSession,
  SessionApiError,
  updateGuestSession,
  type SessionPublicView,
} from "../api/sessions";
import {
  isSupportedLocale,
  persistLocalePreference,
  type SupportedLocale,
} from "../i18n";
import type { DomainSlug, WorkflowStage } from "../types/enums";
import type { HealthResponse } from "../types/health";

export const SESSION_STORAGE_KEY = "jansetu.session.v1";

interface StoredSessionCredentials {
  sessionId: string;
  guestToken: string;
}

export type SessionErrorKind = "unauthorized" | "expired" | "unavailable" | "generic" | null;

interface SessionContextValue {
  session: SessionPublicView | null;
  guestToken: string | null;
  locale: SupportedLocale;
  initializing: boolean;
  syncing: boolean;
  resumedOnLoad: boolean;
  localePreservedNotice: boolean;
  sessionError: SessionErrorKind;
  health: HealthResponse | null;
  healthLoading: boolean;
  healthError: string | null;
  refreshHealth: (signal?: AbortSignal) => Promise<void>;
  changeLocale: (nextLocale: SupportedLocale) => Promise<void>;
  startSession: (options: {
    locale: SupportedLocale;
    voiceOutputEnabled: boolean;
    consentAccepted: boolean;
    initialStage?: WorkflowStage;
  }) => Promise<SessionPublicView>;
  syncSessionPreferences: (updates: {
    locale?: SupportedLocale;
    voiceOutputEnabled?: boolean;
    consentAccepted?: boolean;
    activeStage?: WorkflowStage;
    confirmedNeedQuery?: string | null;
    confirmedDomainId?: DomainSlug | null;
    confirmedStateCode?: string | null;
    candidateSchemeIds?: string[];
    candidateSchemeVersionIds?: string[];
    skippedFactKeys?: string[];
    selectedSchemeId?: string | null;
    selectedSchemeVersionId?: string | null;
  }) => Promise<SessionPublicView | null>;
  clearSession: () => Promise<void>;
  refreshSession: () => Promise<SessionPublicView | null>;
  dismissNotices: () => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

function readStoredCredentials(): StoredSessionCredentials | null {
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredSessionCredentials>;
    if (
      typeof parsed.sessionId === "string" &&
      parsed.sessionId.trim().length > 0 &&
      typeof parsed.guestToken === "string" &&
      parsed.guestToken.trim().length > 0
    ) {
      return { sessionId: parsed.sessionId, guestToken: parsed.guestToken };
    }
    return null;
  } catch {
    return null;
  }
}

function writeStoredCredentials(creds: StoredSessionCredentials | null): void {
  try {
    if (creds === null) {
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
    } else {
      window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(creds));
    }
  } catch {
    // Ignore storage failures in locked-down browser sessions.
  }
}

function classifyError(err: unknown): SessionErrorKind {
  if (err instanceof SessionApiError) {
    if (err.status === 401) {
      return err.message.toLowerCase().includes("expired") ? "expired" : "unauthorized";
    }
    if (err.status === 403 || err.status === 404) {
      return "unauthorized";
    }
    if (err.status >= 500) {
      return "unavailable";
    }
    return "generic";
  }
  return "unavailable";
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const { i18n } = useTranslation();

  const initialLocale: SupportedLocale = isSupportedLocale(i18n.language)
    ? i18n.language
    : "mr-IN";

  const [locale, setLocale] = useState<SupportedLocale>(initialLocale);
  const [session, setSession] = useState<SessionPublicView | null>(null);
  const [guestToken, setGuestToken] = useState<string | null>(null);
  const [initializing, setInitializing] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [resumedOnLoad, setResumedOnLoad] = useState<boolean>(false);
  const [localePreservedNotice, setLocalePreservedNotice] = useState<boolean>(false);
  const [sessionError, setSessionError] = useState<SessionErrorKind>(null);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState<boolean>(true);
  const [healthError, setHealthError] = useState<string | null>(null);
  const credentialsRef = useRef<StoredSessionCredentials | null>(null);

  const applyLocaleLocally = useCallback(
    (nextLocale: SupportedLocale) => {
      setLocale(nextLocale);
      persistLocalePreference(nextLocale);
      document.documentElement.lang = nextLocale;
      void i18n.changeLanguage(nextLocale);
    },
    [i18n]
  );

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const refreshHealth = useCallback(async (signal?: AbortSignal) => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const data = await fetchHealth(signal);
      setHealth(data);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setHealth(null);
      setHealthError(err instanceof Error ? err.message : "Health check failed");
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void refreshHealth(controller.signal);
    return () => controller.abort();
  }, [refreshHealth]);

  useEffect(() => {
    const stored = readStoredCredentials();
    if (!stored) {
      setInitializing(false);
      return;
    }

    const controller = new AbortController();
    void (async () => {
      try {
        const restored = await getGuestSession(
          stored.sessionId,
          stored.guestToken,
          controller.signal
        );
        credentialsRef.current = { sessionId: restored.id, guestToken: stored.guestToken };
        setSession(restored);
        setGuestToken(stored.guestToken);
        setResumedOnLoad(true);
        setSessionError(null);
        applyLocaleLocally(restored.locale);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const kind = classifyError(err);
        if (kind === "unauthorized" || kind === "expired") {
          writeStoredCredentials(null);
          setSession(null);
          setGuestToken(null);
        }
        setSessionError(kind);
      } finally {
        setInitializing(false);
      }
    })();

    return () => controller.abort();
  }, [applyLocaleLocally]);

  const changeLocale = useCallback(
    async (nextLocale: SupportedLocale) => {
      applyLocaleLocally(nextLocale);
      if (!session || !guestToken) {
        return;
      }
      setSyncing(true);
      setSessionError(null);
      try {
        const updated = await updateGuestSession(session.id, guestToken, {
          locale: nextLocale,
        });
        setSession(updated);
        setLocalePreservedNotice(true);
      } catch (err) {
        const kind = classifyError(err);
        if (kind === "unauthorized" || kind === "expired") {
          writeStoredCredentials(null);
          setSession(null);
          setGuestToken(null);
        }
        setSessionError(kind);
      } finally {
        setSyncing(false);
      }
    },
    [applyLocaleLocally, guestToken, session]
  );

  const startSession = useCallback(
    async ({
      locale: chosenLocale,
      voiceOutputEnabled,
      consentAccepted,
      initialStage = "need_intake",
    }: {
      locale: SupportedLocale;
      voiceOutputEnabled: boolean;
      consentAccepted: boolean;
      initialStage?: WorkflowStage;
    }): Promise<SessionPublicView> => {
      setSyncing(true);
      setSessionError(null);
      try {
        const created = await createGuestSession({
          locale: chosenLocale,
          voice_output_enabled: voiceOutputEnabled,
          consent_accepted: consentAccepted,
          active_stage: initialStage,
        });
        writeStoredCredentials({
          sessionId: created.session.id,
          guestToken: created.guest_token,
        });
        credentialsRef.current = {
          sessionId: created.session.id,
          guestToken: created.guest_token,
        };
        setSession(created.session);
        setGuestToken(created.guest_token);
        setResumedOnLoad(false);
        setLocalePreservedNotice(false);
        applyLocaleLocally(created.session.locale);
        return created.session;
      } catch (err) {
        setSessionError(classifyError(err));
        throw err;
      } finally {
        setSyncing(false);
      }
    },
    [applyLocaleLocally]
  );

  const syncSessionPreferences = useCallback(
    async (updates: {
      locale?: SupportedLocale;
      voiceOutputEnabled?: boolean;
      consentAccepted?: boolean;
      activeStage?: WorkflowStage;
      confirmedNeedQuery?: string | null;
      confirmedDomainId?: DomainSlug | null;
      confirmedStateCode?: string | null;
      candidateSchemeIds?: string[];
      candidateSchemeVersionIds?: string[];
      skippedFactKeys?: string[];
      selectedSchemeId?: string | null;
      selectedSchemeVersionId?: string | null;
    }): Promise<SessionPublicView | null> => {
      const activeCreds =
        session && guestToken
          ? { sessionId: session.id, guestToken }
          : credentialsRef.current;
      if (!activeCreds) {
        return null;
      }
      setSyncing(true);
      setSessionError(null);
      try {
        const body: Parameters<typeof updateGuestSession>[2] = {};
        if (updates.locale !== undefined) body.locale = updates.locale;
        if (updates.voiceOutputEnabled !== undefined) {
          body.voice_output_enabled = updates.voiceOutputEnabled;
        }
        if (updates.consentAccepted !== undefined) {
          body.consent_accepted = updates.consentAccepted;
        }
        if (updates.activeStage !== undefined) body.active_stage = updates.activeStage;
        if ("confirmedNeedQuery" in updates) {
          body.confirmed_need_query = updates.confirmedNeedQuery ?? null;
        }
        if ("confirmedDomainId" in updates) {
          body.confirmed_domain_id = updates.confirmedDomainId ?? null;
        }
        if ("confirmedStateCode" in updates) {
          body.confirmed_state_code = updates.confirmedStateCode ?? null;
        }
        if (updates.candidateSchemeIds !== undefined) {
          body.candidate_scheme_ids = updates.candidateSchemeIds;
        }
        if (updates.candidateSchemeVersionIds !== undefined) {
          body.candidate_scheme_version_ids = updates.candidateSchemeVersionIds;
        }
        if (updates.skippedFactKeys !== undefined) {
          body.skipped_fact_keys = updates.skippedFactKeys;
        }
        if ("selectedSchemeId" in updates) {
          body.selected_scheme_id = updates.selectedSchemeId ?? null;
        }
        if ("selectedSchemeVersionId" in updates) {
          body.selected_scheme_version_id = updates.selectedSchemeVersionId ?? null;
        }

        const updated = await updateGuestSession(
          activeCreds.sessionId,
          activeCreds.guestToken,
          body
        );
        setSession(updated);
        if (updates.locale) {
          applyLocaleLocally(updated.locale);
        }
        return updated;
      } catch (err) {
        const kind = classifyError(err);
        if (kind === "unauthorized" || kind === "expired") {
          writeStoredCredentials(null);
          credentialsRef.current = null;
          setSession(null);
          setGuestToken(null);
        }
        setSessionError(kind);
        return null;
      } finally {
        setSyncing(false);
      }
    },
    [applyLocaleLocally, guestToken, session]
  );

  const clearSession = useCallback(async () => {
    setSyncing(true);
    setSessionError(null);
    try {
      if (session && guestToken) {
        await deleteGuestSession(session.id, guestToken);
      }
    } catch {
      // Clear local credentials even if server record was already expired/deleted.
    } finally {
      writeStoredCredentials(null);
      credentialsRef.current = null;
      setSession(null);
      setGuestToken(null);
      setResumedOnLoad(false);
      setLocalePreservedNotice(false);
      setSyncing(false);
    }
  }, [guestToken, session]);

  const refreshSession = useCallback(async (): Promise<SessionPublicView | null> => {
    const activeCreds =
      session && guestToken
        ? { sessionId: session.id, guestToken }
        : credentialsRef.current;
    if (!activeCreds) {
      return null;
    }
    try {
      const fresh = await getGuestSession(activeCreds.sessionId, activeCreds.guestToken);
      setSession(fresh);
      return fresh;
    } catch {
      return null;
    }
  }, [guestToken, session]);

  const dismissNotices = useCallback(() => {
    setLocalePreservedNotice(false);
    setSessionError(null);
  }, []);

  const value = useMemo<SessionContextValue>(
    () => ({
      session,
      guestToken,
      locale,
      initializing,
      syncing,
      resumedOnLoad,
      localePreservedNotice,
      sessionError,
      health,
      healthLoading,
      healthError,
      refreshHealth,
      changeLocale,
      startSession,
      syncSessionPreferences,
      clearSession,
      refreshSession,
      dismissNotices,
    }),
    [
      changeLocale,
      clearSession,
      dismissNotices,
      guestToken,
      health,
      healthError,
      healthLoading,
      initializing,
      locale,
      localePreservedNotice,
      refreshHealth,
      refreshSession,
      resumedOnLoad,
      session,
      sessionError,
      startSession,
      syncSessionPreferences,
      syncing,
    ]
  );

  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) {
    throw new Error("useSession must be used inside SessionProvider.");
  }
  return ctx;
}
