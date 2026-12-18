import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  ConversationApiError,
  fetchConversationHistory,
  sendConversationMessage,
} from "../../api/conversation";
import { submitEligibilityAnswer } from "../../api/eligibility";
import { selectShortlistedScheme } from "../../api/shortlist";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import {
  ConversationLayout,
  type ConversationTurn,
} from "../../components/ui/ConversationLayout";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PwaInstallGuide } from "../../components/pwa/PwaInstallGuide";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { VoiceInteractionMode } from "../../components/VoiceRecorder/VoiceRecorder";
import { getStageByKey, JOURNEY_STAGES } from "../../state/routes";
import { SESSION_STORAGE_KEY, useSession } from "../../state/SessionContext";
import type {
  ConversationSuggestedAction,
  PersistedConversationTurn,
} from "../../types/conversation";
import type { DiscoveryCandidateItem } from "../../types/discovery";
import type { DomainSlug } from "../../types/enums";

const DOMAIN_SLUGS: readonly DomainSlug[] = [
  "social_welfare",
  "energy_ev",
  "finance_banking",
  "education",
  "women_empowerment",
];

function mapPersistedTurn(item: PersistedConversationTurn): ConversationTurn {
  return {
    id: item.id,
    role: item.role,
    text: item.text,
    inputMode: item.input_mode,
    badgeText: item.provider_used ? item.provider_used.toUpperCase() : undefined,
    schemeCards: item.discovery_candidates,
    clarifyingQuestions: item.clarifying_questions,
    suggestedActions: item.suggested_actions,
    navigationRecommendation: item.navigation_recommendation,
    sourceReferences: item.source_references,
    inferredFacts: item.inferred_facts,
  };
}

export function NeedIntakePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const {
    session,
    guestToken,
    locale,
    initializing,
    syncing,
    startSession,
    syncSessionPreferences,
    refreshSession,
    clearSession,
  } = useSession();

  const consentCheckboxId = useId();
  const voiceCheckboxId = useId();

  const [selectedDomain, setSelectedDomain] = useState<DomainSlug | null>(null);
  const [volunteeredState, setVolunteeredState] = useState<"MH" | null>(null);
  const [composerText, setComposerText] = useState<string>("");
  const [voiceMode, setVoiceMode] = useState<VoiceInteractionMode>(() =>
    session?.voice_output_enabled ? "conversation" : "dictation"
  );
  const [consentAccepted, setConsentAccepted] = useState<boolean>(
    session?.consent_accepted ?? false
  );
  const [defaultVoiceOutput, setDefaultVoiceOutput] = useState<boolean>(
    session?.voice_output_enabled ?? false
  );
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [historyLoading, setHistoryLoading] = useState<boolean>(false);
  const [searching, setSearching] = useState<boolean>(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [consentError, setConsentError] = useState<string | null>(null);
  const [lastAttempt, setLastAttempt] = useState<{
    query: string;
    inputMode: "text" | "voice";
    clientMessageId: string;
  } | null>(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [disclaimerText, setDisclaimerText] = useState<string | null>(null);

  const hydratedSessionRef = useRef<string | null>(null);
  const syncedStageForSessionRef = useRef<string | null>(null);

  // Sync voice/consent toggles cleanly when session hydrates or resets
  useEffect(() => {
    if (session) {
      setConsentAccepted(session.consent_accepted);
      setDefaultVoiceOutput(session.voice_output_enabled);
      if (session.voice_output_enabled) {
        setVoiceMode("conversation");
      }
      if (session.confirmed_domain_id) {
        setSelectedDomain(session.confirmed_domain_id);
      }
      if (session.confirmed_state_code === "MH") {
        setVolunteeredState("MH");
      }
      if (session.selected_scheme_id) {
        setSelectedCandidateId(session.selected_scheme_id);
      }
    } else {
      setTurns([]);
      setConsentAccepted(false);
      setDefaultVoiceOutput(false);
      setSelectedCandidateId(null);
      setDisclaimerText(null);
      hydratedSessionRef.current = null;
      syncedStageForSessionRef.current = null;
    }
  }, [session]);

  // Keep active_stage synced on arrival when citizen intentionally visits / or /need
  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage === "locale" &&
      syncedStageForSessionRef.current !== session.id
    ) {
      syncedStageForSessionRef.current = session.id;
      void syncSessionPreferences({ activeStage: "need_intake" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  // Restore persisted privacy-filtered conversation history on reload or locale change
  useEffect(() => {
    if (!session || !guestToken) return;
    const loadKey = `${session.id}::${locale}`;
    if (hydratedSessionRef.current === loadKey) return;
    hydratedSessionRef.current = loadKey;

    const controller = new AbortController();
    setHistoryLoading(true);
    void fetchConversationHistory({
      sessionId: session.id,
      guestToken,
      locale,
      signal: controller.signal,
    })
      .then((res) => {
        if (res.turns && res.turns.length > 0) {
          setTurns(res.turns.map(mapPersistedTurn));
        }
      })
      .catch(() => {
        // Optional empty or offline fallback: do not block composer
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setHistoryLoading(false);
        }
      });

    return () => controller.abort();
  }, [guestToken, locale, session]);

  const handleVoiceModeChange = (nextMode: VoiceInteractionMode) => {
    setVoiceMode(nextMode);
    const speakEnabled = nextMode === "conversation";
    setDefaultVoiceOutput(speakEnabled);
    if (session && guestToken) {
      void syncSessionPreferences({ voiceOutputEnabled: speakEnabled });
    }
  };

  const handleDefaultVoiceToggle = (checked: boolean) => {
    setDefaultVoiceOutput(checked);
    setVoiceMode(checked ? "conversation" : "dictation");
    if (session && guestToken) {
      void syncSessionPreferences({ voiceOutputEnabled: checked });
    }
  };

  const ensureConsentedSession = useCallback(async (): Promise<{
    sessionId: string;
    guestToken: string;
    voiceEnabled: boolean;
  } | null> => {
    if (session && guestToken) {
      return {
        sessionId: session.id,
        guestToken,
        voiceEnabled: session.voice_output_enabled || voiceMode === "conversation",
      };
    }

    if (!consentAccepted) {
      setConsentError(t("languageScreen.consentRequiredError"));
      return null;
    }

    setConsentError(null);
    const speakEnabled = defaultVoiceOutput || voiceMode === "conversation";
    const created = await startSession({
      locale,
      voiceOutputEnabled: speakEnabled,
      consentAccepted: true,
      initialStage: "need_intake",
    });
    return {
      sessionId: created.id,
      guestToken: window.localStorage.getItem(SESSION_STORAGE_KEY)
        ? (JSON.parse(
            window.localStorage.getItem(SESSION_STORAGE_KEY) || "{}"
          ) as { guestToken?: string }).guestToken ?? ""
        : "",
      voiceEnabled: created.voice_output_enabled,
    };
  }, [
    consentAccepted,
    defaultVoiceOutput,
    guestToken,
    locale,
    session,
    startSession,
    t,
    voiceMode,
  ]);

  const handleBeforeStartRecording = useCallback(async (): Promise<{
    sessionId: string;
    guestToken: string;
  } | null> => {
    const auth = await ensureConsentedSession();
    if (!auth || !auth.guestToken) return null;
    return { sessionId: auth.sessionId, guestToken: auth.guestToken };
  }, [ensureConsentedSession]);

  const latestDiscoveryCards = useMemo<DiscoveryCandidateItem[]>(() => {
    for (let i = turns.length - 1; i >= 0; i -= 1) {
      const cards = turns[i]?.schemeCards ?? [];
      const safe = cards.filter(
        (c) =>
          c.coverage_status === "WORKFLOW_READY" ||
          c.coverage_status === "REVIEWED_DISCOVERY"
      );
      if (safe.length > 0) return safe;
    }
    return [];
  }, [turns]);

  const workflowReadyCandidates = useMemo<DiscoveryCandidateItem[]>(
    () => latestDiscoveryCards.filter((c) => c.coverage_status === "WORKFLOW_READY"),
    [latestDiscoveryCards]
  );

  const selectedCandidate = useMemo<DiscoveryCandidateItem | null>(() => {
    if (workflowReadyCandidates.length === 0) return null;
    if (selectedCandidateId) {
      const found = latestDiscoveryCards.find(
        (c) => c.scheme_id === selectedCandidateId
      );
      if (found) return found;
    }
    return workflowReadyCandidates[0] ?? null;
  }, [latestDiscoveryCards, selectedCandidateId, workflowReadyCandidates]);

  const runUnifiedConversationTurn = useCallback(
    async (
      rawQuery: string,
      inputMode: "text" | "voice",
      reuseMessageId?: string,
      domainOverride?: DomainSlug | null
    ) => {
      const cleaned = rawQuery.trim();
      if (!cleaned) return;

      const auth = await ensureConsentedSession();
      if (!auth || !auth.guestToken) return;

      const activeDomain =
        domainOverride !== undefined ? domainOverride : selectedDomain;
      const clientMsgId =
        reuseMessageId ??
        `msg_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

      setSearchError(null);
      setConsentError(null);
      setLastAttempt({ query: cleaned, inputMode, clientMessageId: clientMsgId });
      setSearching(true);

      const recentTurns = turns.slice(-6).map((item) => ({
        role: item.role,
        text: item.text.slice(0, 500),
      }));

      try {
        const resp = await sendConversationMessage({
          sessionId: auth.sessionId,
          guestToken: auth.guestToken,
          payload: {
            message: cleaned,
            stage: "need_intake",
            locale,
            input_mode: inputMode,
            recent_turns: recentTurns,
            client_message_id: clientMsgId,
            persist: true,
            include_discovery: true,
            domain_hint: activeDomain,
            state_code: volunteeredState,
          },
        });

        const verifiedList = (resp.discovery_candidates ?? []).filter(
          (c) =>
            c.coverage_status === "WORKFLOW_READY" ||
            c.coverage_status === "REVIEWED_DISCOVERY"
        );
        const shouldAutoSpeak =
          inputMode === "voice" && voiceMode === "conversation"
            ? true
            : Boolean(auth.voiceEnabled);

        if (resp.discovery_disclaimer) {
          setDisclaimerText(resp.discovery_disclaimer);
        }

        // Compose cohesive localized response summarizing matches cleanly
        const assistantText = resp.reply_text;

        setTurns((prev) => [
          ...prev,
          {
            id: `u_${clientMsgId}`,
            role: "citizen",
            text: cleaned,
            inputMode,
          },
          {
            id: `a_${clientMsgId}`,
            role: "assistant",
            text: assistantText,
            autoPlayVoice: shouldAutoSpeak,
            badgeText: resp.provider_used.toUpperCase(),
            inputMode,
            schemeCards: verifiedList,
            clarifyingQuestions: resp.clarifying_questions,
            suggestedActions: resp.suggested_actions,
            navigationRecommendation: resp.navigation_recommendation,
            sourceReferences: resp.source_references,
            inferredFacts: resp.inferred_facts,
          },
        ]);
        setComposerText("");
        setLastAttempt(null);

        if (!resp.discovery_ambiguous && verifiedList.length > 0) {
          const schemeIds = verifiedList.map((c) => c.scheme_id);
          const versionIds = verifiedList.map((c) => c.scheme_version_id);
          const defaultSelected =
            verifiedList.find((c) => c.coverage_status === "WORKFLOW_READY") ??
            verifiedList[0] ??
            null;
          setSelectedCandidateId(defaultSelected?.scheme_id ?? null);

          await syncSessionPreferences({
            activeStage: "need_intake",
            confirmedNeedQuery: cleaned,
            confirmedDomainId: activeDomain ?? verifiedList[0]?.primary_domain_id ?? null,
            confirmedStateCode: volunteeredState ?? null,
            candidateSchemeIds: schemeIds,
            candidateSchemeVersionIds: versionIds,
            selectedSchemeId: defaultSelected?.scheme_id ?? null,
            selectedSchemeVersionId: defaultSelected?.scheme_version_id ?? null,
          });
        }
      } catch (err) {
        if (err instanceof ConversationApiError) {
          if (err.status === 429) {
            setSearchError(t("needIntake.rateLimitedError", { seconds: 30 }));
          } else {
            setSearchError(err.message);
          }
        } else {
          setSearchError(t("session.errors.unavailable"));
        }
      } finally {
        setSearching(false);
      }
    },
    [
      ensureConsentedSession,
      locale,
      selectedDomain,
      syncSessionPreferences,
      t,
      turns,
      voiceMode,
      volunteeredState,
    ]
  );

  const handleUseExample = (slug: DomainSlug) => {
    setSelectedDomain(slug);
    setComposerText(t(`domains.${slug}.exampleQuery`));
    try {
      if (typeof window !== "undefined" && typeof window.scrollTo === "function") {
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    } catch {
      // Ignore in test environments like jsdom
    }
  };

  const handleSelectCandidate = (candidate: DiscoveryCandidateItem) => {
    setSelectedCandidateId(candidate.scheme_id);
    if (session && guestToken) {
      void syncSessionPreferences({
        selectedSchemeId: candidate.scheme_id,
        selectedSchemeVersionId: candidate.scheme_version_id,
      });
    }
  };

  const handleSuggestedAction = async (action: ConversationSuggestedAction) => {
    if (!session || !guestToken) return;
    try {
      if (action.action_type === "confirm_fact") {
        await submitEligibilityAnswer({
          sessionId: session.id,
          guestToken,
          payload: {
            fact_key: String(action.payload.field_key),
            action: "confirm",
            value: action.payload.value as string | number | boolean,
            provenance: "user_text",
            explicit_confirmation: true,
            locale,
          },
        });
        await refreshSession();
      } else if (action.action_type === "select_scheme") {
        await selectShortlistedScheme({
          sessionId: session.id,
          guestToken,
          schemeId: String(action.payload.scheme_id),
          schemeVersionId: action.payload.scheme_version_id
            ? String(action.payload.scheme_version_id)
            : null,
        });
        setSelectedCandidateId(String(action.payload.scheme_id));
        await refreshSession();
      } else if (action.action_type === "navigate" && action.route) {
        navigate(action.route);
      }
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : t("session.errors.unavailable"));
    }
  };

  const handleProceedToEligibility = async () => {
    if (workflowReadyCandidates.length === 0 && (session?.candidate_scheme_ids?.length ?? 0) === 0) {
      return;
    }
    if (session && guestToken) {
      const targetCandidate = selectedCandidate ?? workflowReadyCandidates[0] ?? null;
      await syncSessionPreferences({
        activeStage: "eligibility",
        selectedSchemeId: targetCandidate?.scheme_id ?? session.selected_scheme_id ?? null,
        selectedSchemeVersionId:
          targetCandidate?.scheme_version_id ?? session.selected_scheme_version_id ?? null,
      });
    }
    navigate("/eligibility");
  };

  const handleResumeSavedStage = () => {
    if (!session) return;
    const targetRoute = getStageByKey(session.active_stage);
    navigate(targetRoute.path === "/" ? "/eligibility" : targetRoute.path);
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  const savedCandidateCount =
    latestDiscoveryCards.length > 0
      ? latestDiscoveryCards.length
      : session?.candidate_scheme_ids?.length ?? 0;

  const canProceedEligibility =
    workflowReadyCandidates.length > 0 || (session?.candidate_scheme_ids?.length ?? 0) > 0;

  const showResumptionCard =
    Boolean(session) &&
    session!.active_stage !== "need_intake" &&
    session!.active_stage !== "locale" &&
    session!.active_stage !== "discovery";

  return (
    <div className="space-y-8">
      {/* Resumed Multi-Stage Session Card when returning to / mid-journey */}
      {showResumptionCard && session ? (
        <Card
          variant="surface"
          padding="lg"
          className="rounded-[16px] border border-[#94CAF0] bg-[#E3F2FD]/45 space-y-3 max-w-[1380px] mx-auto"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusBadge tone="active" size="md">
              {t("languageScreen.resumingBadge")}
            </StatusBadge>
            <span className="font-mono text-xs font-semibold text-[#475569]">
              {t("session.sessionIdLabel")}: {session.id}
            </span>
          </div>
          <div className="space-y-1">
            <h2 className="font-sans text-lg sm:text-xl font-bold text-[#1B365D]">
              {t("languageScreen.resumingTitle")}
            </h2>
            <p className="font-sans text-sm sm:text-base text-[#1B365D]">
              {t("languageScreen.resumingSummary", {
                id: session.id,
                stage: t(`nav.stages.${getStageByKey(session.active_stage).i18nKey}.nav`),
                facts: session.confirmed_facts_count,
              })}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary" size="md" onClick={handleResumeSavedStage}>
              {t("languageScreen.resumeButton")}
            </Button>
            <Button
              variant="outline"
              size="md"
              onClick={() => void clearSession()}
              isLoading={syncing}
            >
              {t("languageScreen.startFreshButton")}
            </Button>
          </div>
        </Card>
      ) : null}

      {/* Prominent Unified Voice-First Conversational Workspace */}
      <div className="space-y-3 max-w-[1380px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <h1 className="font-sans text-2xl sm:text-3xl font-extrabold tracking-tight text-[#1B365D]">
              {t("unifiedHome.heroTitle")}
            </h1>
            <p className="font-sans text-sm sm:text-base text-[#475569]">
              {t("unifiedHome.heroSubtitle")}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              tone={canProceedEligibility ? "active" : "neutral"}
              size="md"
            >
              {t("needIntake.candidatesCount", { count: savedCandidateCount })}
            </StatusBadge>
            {canProceedEligibility ? (
              <Button
                variant="primary"
                size="md"
                isLoading={syncing}
                onClick={() => void handleProceedToEligibility()}
              >
                {t("needIntake.proceedEligibility")}
              </Button>
            ) : null}
          </div>
        </div>

        <ConversationLayout
          hideRail
          showVoiceModeSelector
          allowRecorderWithoutSession
          allowSubmitWithoutSession
          contextTitle={t("nav.stages.need_intake.title")}
          contextSubtitle={t("nav.stages.need_intake.description")}
          initialPromptText={t("needIntake.assistantPrompt")}
          modeLabel={t("needIntake.modeLabel")}
          turns={turns}
          composerText={composerText}
          onComposerTextChange={setComposerText}
          onSendMessage={(msg) => runUnifiedConversationTurn(msg, "text")}
          onVoiceConversationSubmit={(transcript) =>
            runUnifiedConversationTurn(transcript, "voice")
          }
          onBeforeStartRecording={handleBeforeStartRecording}
          voiceMode={voiceMode}
          onVoiceModeChange={handleVoiceModeChange}
          submitLabel={t("needIntake.submitSearch")}
          isSubmitting={searching}
          selectedSchemeId={selectedCandidate?.scheme_id ?? null}
          onSelectCandidate={handleSelectCandidate}
          onClarificationPick={(q) => setComposerText(q)}
          onSuggestedActionClick={(action) => void handleSuggestedAction(action)}
          onNavigateRecommendation={(route) => navigate(route)}
          composerFooterPre={
            !session || !guestToken ? (
              <div className="space-y-3">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <label
                    htmlFor={consentCheckboxId}
                    className="flex items-start gap-2.5 cursor-pointer flex-1"
                  >
                    <input
                      id={consentCheckboxId}
                      type="checkbox"
                      checked={consentAccepted}
                      onChange={(e) => {
                        setConsentAccepted(e.target.checked);
                        if (e.target.checked) setConsentError(null);
                      }}
                      className="mt-1 w-4 h-4 rounded accent-[#075A92] cursor-pointer shrink-0"
                    />
                    <span className="font-sans text-xs sm:text-sm font-medium text-[#1B365D]">
                      {t("languageScreen.consentLabel")}{" "}
                      <span className="text-[#B91C1C] font-semibold">
                        ({t("common.required")})
                      </span>
                    </span>
                  </label>

                  <label
                    htmlFor={voiceCheckboxId}
                    className="flex items-center gap-2 cursor-pointer shrink-0 bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[10px] px-3 py-1.5"
                  >
                    <input
                      id={voiceCheckboxId}
                      type="checkbox"
                      checked={defaultVoiceOutput}
                      onChange={(e) => handleDefaultVoiceToggle(e.target.checked)}
                      className="w-4 h-4 rounded accent-[#0D6862] cursor-pointer"
                    />
                    <span className="font-sans text-xs font-semibold text-[#0D6862]">
                      {t("languageScreen.voiceToggleLabel")}
                    </span>
                  </label>
                </div>

                {consentError ? (
                  <ErrorBanner
                    message={consentError}
                    onDismiss={() => setConsentError(null)}
                    dismissLabel={t("common.close")}
                  />
                ) : null}
              </div>
            ) : null
          }
        >
          {historyLoading ? <LoadingState label={t("common.loading")} /> : null}
          {session?.confirmed_need_query && turns.length === 0 && !historyLoading ? (
            <Card variant="cream" padding="sm" className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-1">
                <p className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("needIntake.resumedBannerTitle")}
                </p>
                <p className="font-sans text-xs sm:text-sm text-[#1B365D]">
                  {t("needIntake.resumedBannerBody", {
                    query: session.confirmed_need_query,
                    count: session.candidate_scheme_ids?.length ?? 0,
                  })}
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  void runUnifiedConversationTurn(session.confirmed_need_query!, "text")
                }
                isLoading={searching}
                className="shrink-0"
              >
                {t("needIntake.restoreSearchBtn")}
              </Button>
            </Card>
          ) : null}
          {searching ? <LoadingState label={t("needIntake.searching")} /> : null}
          {searchError ? (
            <ErrorBanner
              message={searchError}
              onRetry={
                lastAttempt
                  ? () =>
                      void runUnifiedConversationTurn(
                        lastAttempt.query,
                        lastAttempt.inputMode,
                        lastAttempt.clientMessageId
                      )
                  : undefined
              }
              retryLabel={t("needIntake.retrySearch")}
            />
          ) : null}
        </ConversationLayout>

        {disclaimerText ? (
          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {disclaimerText}
          </p>
        ) : null}
      </div>

      {/* Explanatory Sections Below the Conversational Workspace (Requirement 8) */}
      <div className="space-y-8 max-w-[1380px] mx-auto pt-4 border-t border-[#CAD9E4]">
        {/* Section 1: About JANSETU AI */}
        <section aria-labelledby="about-jansetu-heading">
          <Card variant="surface" padding="lg" className="rounded-[16px] space-y-2.5">
            <h2
              id="about-jansetu-heading"
              className="font-sans text-lg sm:text-xl font-bold text-[#1B365D]"
            >
              {t("unifiedHome.aboutHeading")}
            </h2>
            <p className="font-sans text-sm sm:text-base text-[#475569] leading-relaxed">
              {t("unifiedHome.aboutBody")}
            </p>
          </Card>
        </section>

        {/* Section 2: Five Scheme Domains + State Filter */}
        <section aria-labelledby="domains-heading" className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
            <div>
              <h2
                id="domains-heading"
                className="font-sans text-lg sm:text-xl font-bold text-[#1B365D]"
              >
                {t("needIntake.domainsHeading")}
              </h2>
              <p className="font-sans text-sm text-[#475569]">
                {t("needIntake.domainsSubheading")}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="font-sans text-xs font-semibold text-[#475569]">
                {t("needIntake.stateToggleLabel")}:
              </span>
              <Button
                size="sm"
                variant={volunteeredState === null ? "primary" : "outline"}
                onClick={() => setVolunteeredState(null)}
              >
                {t("needIntake.stateAny")}
              </Button>
              <Button
                size="sm"
                variant={volunteeredState === "MH" ? "primary" : "outline"}
                onClick={() => setVolunteeredState("MH")}
              >
                {t("needIntake.stateMH")}
              </Button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4">
            {DOMAIN_SLUGS.map((slug, index) => {
              const isSelected = selectedDomain === slug;
              return (
                <Card
                  key={slug}
                  variant={isSelected ? "cream" : "surface"}
                  padding="sm"
                  className={`rounded-[12px] flex flex-col justify-between gap-3 ${
                    isSelected
                      ? "border-2 border-[#075A92] shadow-md ring-2 ring-[#94CAF0]/40"
                      : ""
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-[8px] bg-[#E3F2FD] text-[#075A92] border border-[#CAD9E4]">
                        0{index + 1}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          setSelectedDomain((prev) => (prev === slug ? null : slug))
                        }
                        aria-pressed={isSelected}
                        className="font-sans text-xs font-semibold underline text-[#075A92] hover:text-[#1B365D]"
                      >
                        {t(`domains.${slug}.shortLabel`)}
                      </button>
                    </div>
                    <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D] leading-snug">
                      {t(`domains.${slug}.label`)}
                    </h3>
                    <p className="font-sans text-xs text-[#475569] leading-relaxed">
                      {t(`domains.${slug}.description`)}
                    </p>
                  </div>

                  <div className="pt-2 border-t border-[#CAD9E4] space-y-2">
                    <p className="font-sans text-xs italic text-[#1B365D] bg-[#F5F9FC] border border-[#CAD9E4] rounded-[8px] p-2">
                      “{t(`domains.${slug}.exampleQuery`)}”
                    </p>
                    <Button
                      variant={isSelected ? "primary" : "outline"}
                      size="sm"
                      onClick={() => handleUseExample(slug)}
                      className="w-full"
                    >
                      {t("needIntake.useExampleBtn")}
                    </Button>
                  </div>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Section 3: Seven-Step Citizen Process */}
        <section aria-labelledby="seven-step-process-heading" className="space-y-3">
          <div>
            <h2
              id="seven-step-process-heading"
              className="font-sans text-lg sm:text-xl font-bold text-[#1B365D]"
            >
              {t("unifiedHome.processHeading")}
            </h2>
            <p className="font-sans text-sm text-[#475569]">
              {t("unifiedHome.processSubheading")}
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-3">
            {JOURNEY_STAGES.map((item) => (
              <Card
                key={item.stage}
                variant="surface"
                padding="sm"
                className="rounded-[12px] space-y-1.5"
              >
                <span className="inline-block font-mono text-xs font-bold px-2 py-0.5 rounded-[6px] bg-[#E3F2FD] text-[#075A92] border border-[#CAD9E4]">
                  {t(`nav.stages.${item.i18nKey}.code`)}
                </span>
                <h3 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t(`nav.stages.${item.i18nKey}.nav`)}
                </h3>
                <p className="font-sans text-xs text-[#475569] leading-relaxed">
                  {t(`nav.stages.${item.i18nKey}.description`)}
                </p>
              </Card>
            ))}
          </div>
        </section>

        {/* Section 4 & 5: Voice Accessibility + Privacy Practices */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <section aria-labelledby="voice-accessibility-heading">
            <Card variant="flat" padding="lg" className="rounded-[16px] border border-[#0D6862]/25 bg-[#F2FAF8] space-y-2.5 h-full">
              <h2
                id="voice-accessibility-heading"
                className="font-sans text-lg font-bold text-[#0D6862]"
              >
                {t("unifiedHome.voiceHeading")}
              </h2>
              <p className="font-sans text-sm text-[#1B365D] leading-relaxed">
                {t("unifiedHome.voiceBody")}
              </p>
            </Card>
          </section>

          <section aria-labelledby="privacy-practices-heading">
            <Card variant="surface" padding="lg" className="rounded-[16px] space-y-2.5 h-full">
              <h2
                id="privacy-practices-heading"
                className="font-sans text-lg font-bold text-[#1B365D]"
              >
                {t("unifiedHome.privacyHeading")}
              </h2>
              <p className="font-sans text-sm text-[#475569] leading-relaxed">
                {t("unifiedHome.privacyBody")}
              </p>
            </Card>
          </section>
        </div>

        {/* Mobile App Install Instructions & Verified HTTPS QR Code */}
        <section aria-label={t("pwa.installSectionTitle")}>
          <PwaInstallGuide />
        </section>
      </div>
    </div>
  );
}
