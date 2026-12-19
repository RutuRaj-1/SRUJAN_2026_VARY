import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  ConversationApiError,
  fetchConversationHistory,
  sendConversationMessage,
} from "../../api/conversation";
import { submitEligibilityAnswer } from "../../api/eligibility";
import { selectShortlistedScheme } from "../../api/shortlist";
import { Button } from "../../components/ui/Button";
import {
  ConversationLayout,
  type ConversationTurn,
} from "../../components/ui/ConversationLayout";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import type { VoiceInteractionMode } from "../../components/VoiceRecorder/VoiceRecorder";
import { getStageByKey } from "../../state/routes";
import { SESSION_STORAGE_KEY, useSession } from "../../state/SessionContext";
import type {
  ConversationSuggestedAction,
  PersistedConversationTurn,
} from "../../types/conversation";
import type { DiscoveryCandidateItem } from "../../types/discovery";
import type { DomainSlug } from "../../types/enums";

const FEATURED_EXAMPLE_DOMAINS: readonly DomainSlug[] = [
  "social_welfare",
  "education",
  "energy_ev",
  "women_empowerment",
];

function mapPersistedTurn(item: PersistedConversationTurn): ConversationTurn {
  return {
    id: item.id,
    role: item.role,
    text: item.text,
    inputMode: item.input_mode,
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
  const [searchParams, setSearchParams] = useSearchParams();
  const {
    session,
    guestToken,
    locale,
    initializing,
    syncing,
    startSession,
    syncSessionPreferences,
    refreshSession,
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
  const [resumeDismissed, setResumeDismissed] = useState<boolean>(false);
  const [lastAttempt, setLastAttempt] = useState<{
    query: string;
    inputMode: "text" | "voice";
    clientMessageId: string;
  } | null>(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [disclaimerText, setDisclaimerText] = useState<string | null>(null);

  const hydratedSessionRef = useRef<string | null>(null);
  const syncedStageForSessionRef = useRef<string | null>(null);

  // Allow How It Works modal to hand off an example prompt cleanly onto /
  useEffect(() => {
    const exampleDomain = searchParams.get("example") as DomainSlug | null;
    if (exampleDomain && FEATURED_EXAMPLE_DOMAINS.concat(["finance_banking"]).includes(exampleDomain)) {
      setSelectedDomain(exampleDomain);
      setComposerText(t(`domains.${exampleDomain}.exampleQuery`));
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams, t]);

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
      setResumeDismissed(false);
      hydratedSessionRef.current = null;
      syncedStageForSessionRef.current = null;
    }
  }, [session]);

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

  const sessionId = session?.id ?? null;

  useEffect(() => {
    if (!sessionId || !guestToken) return;
    const loadKey = `${sessionId}::${locale}`;
    if (hydratedSessionRef.current === loadKey) return;
    hydratedSessionRef.current = loadKey;

    const controller = new AbortController();
    setHistoryLoading(true);
    void fetchConversationHistory({
      sessionId,
      guestToken,
      locale,
      signal: controller.signal,
    })
      .then((res) => {
        if (!controller.signal.aborted && res.turns && res.turns.length > 0) {
          setTurns(res.turns.map(mapPersistedTurn));
        }
      })
      .catch(() => {
        // Optional offline fallback: keep composer ready
      })
      .finally(() => {
        if (controller.signal.aborted && hydratedSessionRef.current === loadKey) {
          hydratedSessionRef.current = null;
        }
        setHistoryLoading(false);
      });

    return () => controller.abort();
  }, [guestToken, locale, sessionId]);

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
            text: resp.reply_text,
            autoPlayVoice: shouldAutoSpeak,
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

  const showResumptionBanner =
    !resumeDismissed &&
    Boolean(session) &&
    session!.active_stage !== "need_intake" &&
    session!.active_stage !== "locale" &&
    session!.active_stage !== "discovery";

  return (
    <div className="space-y-4 min-w-0">
      {/* Compact Dismissible Resume Notification (Zero Raw Session IDs) */}
      {showResumptionBanner && session ? (
        <div
          role="status"
          className="rounded-[14px] border border-[#94CAF0] bg-[#E3F2FD] px-4 py-3 flex flex-wrap items-center justify-between gap-2.5"
        >
          <p className="font-sans text-sm font-medium text-[#1B365D] min-w-0">
            {t("languageScreen.resumingTitle")} —{" "}
            <strong>{t(`nav.stages.${getStageByKey(session.active_stage).i18nKey}.nav`)}</strong>
          </p>
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <Button variant="primary" size="sm" onClick={handleResumeSavedStage}>
              {t("languageScreen.resumeButton")} →
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setResumeDismissed(true)}
            >
              {t("civicUi.dismissResumeBtn")}
            </Button>
          </div>
        </div>
      ) : null}

      {/* Next-Stage Progression Strip (Surfaced Only When Verified Candidates Exist) */}
      {canProceedEligibility ? (
        <div className="rounded-[14px] border border-[#0D6862]/30 bg-[#F2FAF8] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <span className="font-sans text-sm font-semibold text-[#0D6862]">
            ✓ {t("needIntake.candidatesCount", { count: savedCandidateCount })}
          </span>
          <Button
            variant="primary"
            size="sm"
            isLoading={syncing}
            onClick={() => void handleProceedToEligibility()}
          >
            {t("needIntake.proceedEligibility")}
          </Button>
        </div>
      ) : null}

      {/* Primary Conversation Workspace & Unified Composer */}
      <ConversationLayout
        hideRail
        showVoiceModeSelector
        allowRecorderWithoutSession
        allowSubmitWithoutSession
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
        submitLabel={t("civicUi.composerSendBtn")}
        isSubmitting={searching}
        selectedSchemeId={selectedCandidate?.scheme_id ?? null}
        onSelectCandidate={handleSelectCandidate}
        onClarificationPick={(q) => setComposerText(q)}
        onSuggestedActionClick={(action) => void handleSuggestedAction(action)}
        onNavigateRecommendation={(route) => navigate(route)}
        composerFooterPre={
          !session || !guestToken ? (
            <div className="space-y-2">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <label
                  htmlFor={consentCheckboxId}
                  className="flex items-start gap-2.5 cursor-pointer py-1.5 min-h-[44px] flex-1"
                >
                  <input
                    id={consentCheckboxId}
                    type="checkbox"
                    checked={consentAccepted}
                    onChange={(e) => {
                      setConsentAccepted(e.target.checked);
                      if (e.target.checked) setConsentError(null);
                    }}
                    className="mt-0.5 w-5 h-5 rounded accent-[#075A92] cursor-pointer shrink-0"
                  />
                  <span className="font-sans text-xs sm:text-sm font-medium text-[#1B365D] leading-snug">
                    {t("languageScreen.consentLabel")}{" "}
                    <span className="text-[#B91C1C] font-semibold">
                      ({t("common.required")})
                    </span>
                  </span>
                </label>

                <label
                  htmlFor={voiceCheckboxId}
                  className="flex items-center gap-2 cursor-pointer shrink-0 bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[12px] px-3 py-2 min-h-[44px]"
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
        {/* Spacious Conversation-First Welcome Screen (Shown Before First Message) */}
        {turns.length === 0 && !historyLoading ? (
          <div className="py-1 sm:py-3 space-y-4">
            <div className="space-y-1.5 text-center sm:text-left">
              <h1 className="font-sans text-xl sm:text-3xl font-bold tracking-tight text-[#1B365D] leading-snug">
                {t("locales.samplePhrase." + locale)}
              </h1>
              <p className="font-sans text-sm sm:text-base text-[#475569] leading-relaxed">
                {t("unifiedHome.heroSubtitle")}
              </p>
            </div>

            {/* Region Scope Toggle */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-sans text-xs font-semibold text-[#475569] mr-1">
                {t("civicUi.residencyLabel")}:
              </span>
              <button
                type="button"
                aria-pressed={volunteeredState === null}
                onClick={() => setVolunteeredState(null)}
                className={`min-h-[44px] px-3.5 py-2 rounded-[12px] border font-sans text-xs sm:text-sm font-semibold transition-colors ${
                  volunteeredState === null
                    ? "bg-[#E3F2FD] border-[#075A92] text-[#1B365D]"
                    : "bg-[#F5F9FC] border-[#CAD9E4] text-[#475569] hover:bg-[#E3F2FD]/60"
                }`}
              >
                {t("civicUi.residencyAll")}
              </button>
              <button
                type="button"
                aria-pressed={volunteeredState === "MH"}
                onClick={() => setVolunteeredState("MH")}
                className={`min-h-[44px] px-3.5 py-2 rounded-[12px] border font-sans text-xs sm:text-sm font-semibold transition-colors ${
                  volunteeredState === "MH"
                    ? "bg-[#E3F2FD] border-[#075A92] text-[#1B365D]"
                    : "bg-[#F5F9FC] border-[#CAD9E4] text-[#475569] hover:bg-[#E3F2FD]/60"
                }`}
              >
                {t("civicUi.residencyMH")}
              </button>
            </div>

            {/* Calm Example Prompts */}
            <div className="space-y-2.5">
              <p className="font-sans text-xs font-semibold text-[#475569]">
                {t("civicUi.examplesHeading")}
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {FEATURED_EXAMPLE_DOMAINS.map((slug) => (
                  <button
                    key={slug}
                    type="button"
                    onClick={() => {
                      setSelectedDomain(slug);
                      setComposerText(t(`domains.${slug}.exampleQuery`));
                    }}
                    className={`min-h-[52px] text-left p-3.5 sm:p-4 rounded-[14px] border font-sans text-sm leading-snug transition-colors ${
                      selectedDomain === slug
                        ? "bg-[#E3F2FD] border-[#075A92] text-[#1B365D] font-medium"
                        : "bg-[#F5F9FC] border-[#CAD9E4]/80 text-[#1B365D] hover:bg-[#E3F2FD]/60"
                    }`}
                  >
                    <span className="block text-xs font-medium text-[#075A92] mb-1">
                      {t(`domains.${slug}.label`)}
                    </span>
                    <span className="block text-[#475569]">
                      “{t(`domains.${slug}.exampleQuery`)}”
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : null}

        {historyLoading ? <LoadingState label={t("common.loading")} /> : null}
        {session?.confirmed_need_query && turns.length === 0 && !historyLoading && !resumeDismissed ? (
          <div
            role="status"
            className="rounded-[14px] border border-[#94CAF0] bg-[#E3F2FD] px-4 py-3 flex flex-wrap items-center justify-between gap-2.5"
          >
            <div className="min-w-0 space-y-0.5">
              <p className="font-sans text-sm font-bold text-[#1B365D]">
                {t("needIntake.resumedBannerTitle")}
              </p>
              <p className="font-sans text-xs sm:text-sm text-[#1B365D] wrap-anywhere">
                {t("needIntake.resumedBannerBody", {
                  query: session.confirmed_need_query,
                  count: session.candidate_scheme_ids?.length ?? 0,
                })}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  void runUnifiedConversationTurn(session.confirmed_need_query!, "text")
                }
                isLoading={searching}
              >
                {t("needIntake.restoreSearchBtn")}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setResumeDismissed(true)}
              >
                {t("civicUi.dismissResumeBtn")}
              </Button>
            </div>
          </div>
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
        <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3">
          ℹ {disclaimerText}
        </p>
      ) : null}
    </div>
  );
}
