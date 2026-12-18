import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { DiscoveryApiError, searchDiscoverySchemes } from "../../api/discovery";
import { SchemeCard } from "../../components/SchemeCard/SchemeCard";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import {
  ConversationLayout,
  type ConversationTurn,
} from "../../components/ui/ConversationLayout";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type {
  DiscoveryCandidateItem,
  DiscoverySearchResponse,
} from "../../types/discovery";
import type { DomainSlug } from "../../types/enums";

const DOMAIN_SLUGS: readonly DomainSlug[] = [
  "social_welfare",
  "energy_ev",
  "finance_banking",
  "education",
  "women_empowerment",
];

function getDiscoveryCacheKey(sessionId: string): string {
  return `jansetu.discovery.${sessionId}`;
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
  } = useSession();

  const [selectedDomain, setSelectedDomain] = useState<DomainSlug | null>(null);
  const [volunteeredState, setVolunteeredState] = useState<"MH" | null>(null);
  const [composerText, setComposerText] = useState<string>("");
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [searching, setSearching] = useState<boolean>(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [lastQuery, setLastQuery] = useState<string | null>(null);
  const [discoveryResult, setDiscoveryResult] = useState<DiscoverySearchResponse | null>(
    null
  );
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);

  const syncedStageForSessionRef = useRef<string | null>(null);
  const hydratedSessionRef = useRef<string | null>(null);

  // Sync active_stage to need_intake when arriving with an authenticated session
  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage !== "need_intake" &&
      syncedStageForSessionRef.current !== session.id
    ) {
      syncedStageForSessionRef.current = session.id;
      void syncSessionPreferences({ activeStage: "need_intake" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  // Restore cached session context & confirmed need requirements on resume
  useEffect(() => {
    if (!session) {
      hydratedSessionRef.current = null;
      return;
    }
    if (hydratedSessionRef.current === session.id) return;
    hydratedSessionRef.current = session.id;

    if (session.confirmed_domain_id) {
      setSelectedDomain(session.confirmed_domain_id);
    }
    if (session.confirmed_state_code === "MH") {
      setVolunteeredState("MH");
    }
    if (session.selected_scheme_id) {
      setSelectedCandidateId(session.selected_scheme_id);
    }
    if (session.confirmed_need_query) {
      setComposerText((prev) => (prev ? prev : session.confirmed_need_query ?? ""));
    }

    try {
      const cached = window.sessionStorage.getItem(getDiscoveryCacheKey(session.id));
      if (cached) {
        const parsed = JSON.parse(cached) as DiscoverySearchResponse;
        if (parsed && parsed.session_id === session.id) {
          setDiscoveryResult(parsed);
        }
      }
    } catch {
      // Ignore storage parsing errors cleanly
    }
  }, [session]);

  const safeCandidates = useMemo<DiscoveryCandidateItem[]>(() => {
    if (!discoveryResult) return [];
    return discoveryResult.candidates.filter(
      (c) =>
        c.coverage_status === "WORKFLOW_READY" ||
        c.coverage_status === "REVIEWED_DISCOVERY"
    );
  }, [discoveryResult]);

  const workflowReadyCandidates = useMemo<DiscoveryCandidateItem[]>(
    () => safeCandidates.filter((c) => c.coverage_status === "WORKFLOW_READY"),
    [safeCandidates]
  );

  const selectedCandidate = useMemo<DiscoveryCandidateItem | null>(() => {
    if (workflowReadyCandidates.length === 0) return null;
    if (selectedCandidateId) {
      const found = safeCandidates.find((c) => c.scheme_id === selectedCandidateId);
      if (found) return found;
    }
    return workflowReadyCandidates[0] ?? null;
  }, [safeCandidates, selectedCandidateId, workflowReadyCandidates]);

  const handleQuickStartGuest = async () => {
    await startSession({
      locale,
      voiceOutputEnabled: false,
      consentAccepted: true,
      initialStage: "need_intake",
    });
  };

  const runDiscoverySearch = useCallback(
    async (rawQuery: string, domainOverride?: DomainSlug | null) => {
      const cleaned = rawQuery.trim();
      if (!cleaned) return;

      if (!session || !guestToken) {
        setSearchError(t("needIntake.sessionRequiredNotice"));
        return;
      }

      const activeDomain =
        domainOverride !== undefined ? domainOverride : selectedDomain;
      const turnId = String(Date.now());

      setSearchError(null);
      setLastQuery(cleaned);
      setSearching(true);
      setTurns((prev) => [
        ...prev,
        { id: `u_${turnId}`, role: "citizen", text: cleaned },
      ]);
      setComposerText("");

      try {
        const resp = await searchDiscoverySchemes({
          sessionId: session.id,
          guestToken,
          query: cleaned,
          languageCode: locale,
          domainHint: activeDomain,
          stateCode: volunteeredState,
          limit: 10,
        });

        const verifiedList = resp.candidates.filter(
          (c) =>
            c.coverage_status === "WORKFLOW_READY" ||
            c.coverage_status === "REVIEWED_DISCOVERY"
        );
        const readyCount = verifiedList.filter(
          (c) => c.coverage_status === "WORKFLOW_READY"
        ).length;

        setDiscoveryResult(resp);

        try {
          window.sessionStorage.setItem(
            getDiscoveryCacheKey(session.id),
            JSON.stringify(resp)
          );
        } catch {
          // Ignore storage quota issues
        }

        let assistantText: string;
        if (resp.intent.ambiguous) {
          assistantText = resp.intent.clarifying_prompt || t("needIntake.clarifyHint");
        } else if (resp.catalogue_empty) {
          assistantText = resp.notice || t("needIntake.emptyCatalogueBody");
        } else if (resp.no_match || verifiedList.length === 0) {
          assistantText = resp.notice || t("needIntake.noMatchBody");
        } else {
          assistantText = t("needIntake.foundResultsSummary", {
            total: verifiedList.length,
            workflowReady: readyCount,
          });
        }

        setTurns((prev) => [
          ...prev,
          {
            id: `a_${turnId}`,
            role: "assistant",
            text: assistantText,
            autoPlayVoice: Boolean(session.voice_output_enabled),
            badgeText: `${resp.intent.provider_used.toUpperCase()}`,
          },
        ]);

        // Persist confirmed requirements + candidate scheme IDs in Firestore session.
        // Inferred personal attributes (`resp.intent.inferred_facts`) stay unconfirmed!
        if (!resp.intent.ambiguous) {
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
            confirmedDomainId: activeDomain ?? resp.intent.primary_domain ?? null,
            confirmedStateCode: volunteeredState ?? null,
            candidateSchemeIds: schemeIds,
            candidateSchemeVersionIds: versionIds,
            selectedSchemeId: defaultSelected?.scheme_id ?? null,
            selectedSchemeVersionId: defaultSelected?.scheme_version_id ?? null,
          });
        }
      } catch (err) {
        if (err instanceof DiscoveryApiError) {
          if (err.status === 429) {
            setSearchError(
              t("needIntake.rateLimitedError", {
                seconds: err.retryAfterSeconds ?? 30,
              })
            );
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
      guestToken,
      locale,
      selectedDomain,
      session,
      syncSessionPreferences,
      t,
      volunteeredState,
    ]
  );

  const handleUseExample = (slug: DomainSlug) => {
    setSelectedDomain(slug);
    setComposerText(t(`domains.${slug}.exampleQuery`));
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

  const handleProceedToEligibility = async () => {
    if (workflowReadyCandidates.length === 0) return;
    if (session && guestToken) {
      const targetCandidate = selectedCandidate ?? workflowReadyCandidates[0] ?? null;
      await syncSessionPreferences({
        activeStage: "eligibility",
        selectedSchemeId: targetCandidate?.scheme_id ?? null,
        selectedSchemeVersionId: targetCandidate?.scheme_version_id ?? null,
      });
    }
    navigate("/eligibility");
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  const savedCandidateCount =
    discoveryResult !== null
      ? safeCandidates.length
      : session?.candidate_scheme_ids?.length ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.need_intake.nav")]}
        badge={t("needIntake.badge")}
        title={t("nav.stages.need_intake.title")}
        description={t("nav.stages.need_intake.description")}
        action={
          <StatusBadge
            tone={workflowReadyCandidates.length > 0 ? "active" : "prototype"}
            size="md"
          >
            {t("nav.stages.need_intake.code")} //{" "}
            {t("needIntake.candidatesCount", { count: savedCandidateCount })}
          </StatusBadge>
        }
      />

      {/* Active Session Required Notice */}
      {!session || !guestToken ? (
        <Card variant="cream" padding="md" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-sans text-base font-bold text-[#1B365D]">
              {t("session.requiredNoticeTitle")}
            </h2>
            <StatusBadge tone="prototype" size="sm">
              {t("session.badgeNone")}
            </StatusBadge>
          </div>
          <p className="font-sans text-sm text-[#1B365D]">
            {t("needIntake.sessionRequiredNotice")}
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button
              variant="primary"
              size="sm"
              onClick={() => void handleQuickStartGuest()}
              isLoading={syncing}
            >
              {t("session.quickStartButton")}
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate("/")}>
              {t("session.goToLanguageButton")}
            </Button>
          </div>
        </Card>
      ) : null}

      {/* Same-Browser Resumed Session Context Banner */}
      {session?.confirmed_need_query && discoveryResult === null ? (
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
            onClick={() => void runDiscoverySearch(session.confirmed_need_query!)}
            isLoading={searching}
            className="shrink-0"
          >
            {t("needIntake.restoreSearchBtn")}
          </Button>
        </Card>
      ) : null}

      {/* Five Scheme Domain Cards with Localized Example Queries */}
      <section aria-labelledby="domains-heading" className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
          <div>
            <h2
              id="domains-heading"
              className="font-sans text-lg font-bold text-[#1B365D]"
            >
              {t("needIntake.domainsHeading")}
            </h2>
            <p className="font-sans text-sm text-[#475569]">
              {t("needIntake.domainsSubheading")}
            </p>
          </div>

          {/* Explicit Residency Scope Toggle */}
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
            const label = t(`domains.${slug}.label`);
            const example = t(`domains.${slug}.exampleQuery`);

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
                    {label}
                  </h3>
                  <p className="font-sans text-xs text-[#1B365D] leading-relaxed">
                    {t(`domains.${slug}.description`)}
                  </p>
                </div>

                <div className="pt-2 border-t border-[#CAD9E4] space-y-2">
                  <p className="font-sans text-xs italic text-[#1B365D] bg-[#F5F9FC] border border-[#CAD9E4] p-2">
                    “{example}”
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

        {selectedDomain ? (
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="active" size="sm">
              {t("needIntake.selectedDomainHint", {
                domain: t(`domains.${selectedDomain}.label`),
              })}
            </StatusBadge>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setSelectedDomain(null)}
            >
              × {t("needIntake.clearFilter")}
            </Button>
          </div>
        ) : null}
      </section>

      {/* Shared Conversation Workspace (Text + Sarvam VoiceRecorder + AudioPlayer) */}
      <ConversationLayout
        contextTitle={t("nav.stages.need_intake.nav")}
        contextSubtitle={t("nav.stages.need_intake.description")}
        initialPromptText={t("needIntake.assistantPrompt")}
        modeLabel={t("needIntake.modeLabel")}
        turns={turns}
        composerText={composerText}
        onComposerTextChange={setComposerText}
        onSendMessage={runDiscoverySearch}
        submitLabel={t("needIntake.submitSearch")}
        isSubmitting={searching}
        extraRailContent={
          <div className="bg-white border border-[#CAD9E4] p-3 shadow-sm space-y-1.5 font-mono text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#475569] uppercase">
                {t("needIntake.railNeedsCount")}:
              </span>
              <span className="font-black text-[#1B365D]">{savedCandidateCount}</span>
            </div>
            {session?.confirmed_domain_id ? (
              <p className="text-xs font-bold text-[#0D6862] uppercase">
                {t(`domains.${session.confirmed_domain_id}.shortLabel`)}
              </p>
            ) : null}
          </div>
        }
      >
        {searching ? <LoadingState label={t("needIntake.searching")} /> : null}

        {searchError ? (
          <ErrorBanner
            message={searchError}
            onRetry={lastQuery ? () => void runDiscoverySearch(lastQuery) : undefined}
            retryLabel={t("needIntake.retrySearch")}
          />
        ) : null}

        {/* Ambiguous Request Clarification Box */}
        {discoveryResult?.intent.ambiguous ? (
          <Card variant="cream" padding="md" className="space-y-2 border border-[#CAD9E4]">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone="prototype" size="sm">
                {t("needIntake.ambiguousHeading")}
              </StatusBadge>
            </div>
            <p className="font-sans text-sm font-medium text-[#1B365D]">
              {discoveryResult.intent.clarifying_prompt || t("needIntake.clarifyHint")}
            </p>
            <p className="font-sans text-xs text-[#1B365D]">{t("needIntake.clarifyHint")}</p>
          </Card>
        ) : null}

        {/* Fallback Notice */}
        {discoveryResult?.fallback_used ? (
          <div
            role="status"
            className="bg-[#E3F2FD] border border-[#CAD9E4] rounded-[10px] p-3 font-sans text-xs sm:text-sm text-[#1B365D]"
          >
            ℹ{" "}
            {t("needIntake.fallbackNotice", {
              provider: discoveryResult.intent.provider_used,
            })}
          </div>
        ) : null}
      </ConversationLayout>

      {/* Extracted Intent & Session Persistence Summary */}
      {discoveryResult || session?.confirmed_need_query ? (
        <section aria-labelledby="context-persistence-heading" className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* Confirmed Session Requirements */}
          <Card variant="surface" padding="md" className="rounded-[12px] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
              <h2
                id="context-persistence-heading"
                className="font-sans text-sm sm:text-base font-bold text-[#1B365D]"
              >
                {t("needIntake.confirmedSavedLabel")}
              </h2>
              <StatusBadge tone="active" size="sm">
                ✓ {t("common.active")}
              </StatusBadge>
            </div>

            <dl className="space-y-2 text-sm">
              <div className="flex flex-col sm:flex-row sm:justify-between gap-1 bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-2.5">
                <dt className="font-sans text-xs font-semibold text-[#475569]">
                  {t("needIntake.confirmedQueryLabel")}
                </dt>
                <dd className="font-sans font-medium text-[#1B365D]">
                  {session?.confirmed_need_query ||
                    discoveryResult?.intent.normalized_query ||
                    "—"}
                </dd>
              </div>
              <div className="flex flex-col sm:flex-row sm:justify-between gap-1 bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-2.5">
                <dt className="font-sans text-xs font-semibold text-[#475569]">
                  {t("needIntake.confirmedDomainLabel")}
                </dt>
                <dd className="font-sans text-xs sm:text-sm font-semibold text-[#1B365D]">
                  {session?.confirmed_domain_id
                    ? t(`domains.${session.confirmed_domain_id}.shortLabel`)
                    : discoveryResult?.intent.primary_domain
                    ? t(`domains.${discoveryResult.intent.primary_domain}.shortLabel`)
                    : "—"}
                </dd>
              </div>
              <div className="flex flex-col sm:flex-row sm:justify-between gap-1 bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-2.5">
                <dt className="font-sans text-xs font-semibold text-[#475569]">
                  {t("needIntake.confirmedStateLabel")}
                </dt>
                <dd className="font-sans text-xs sm:text-sm font-semibold text-[#1B365D]">
                  {session?.confirmed_state_code ||
                    discoveryResult?.intent.state_code ||
                    t("needIntake.stateAny")}
                </dd>
              </div>
              <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-2.5 space-y-1">
                <dt className="font-sans text-xs font-semibold text-[#475569]">
                  {t("needIntake.confirmedCandidatesLabel")}
                </dt>
                <dd className="font-mono text-xs text-[#1B365D] break-words">
                  {(session?.candidate_scheme_ids && session.candidate_scheme_ids.length > 0
                    ? session.candidate_scheme_ids
                    : safeCandidates.map((c) => c.scheme_id)
                  ).join(", ") || "—"}
                </dd>
              </div>
            </dl>
          </Card>

          {/* Unconfirmed Inferred Attributes */}
          <Card variant="cream" padding="md" className="rounded-[12px] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
              <h2 className="font-sans text-sm sm:text-base font-bold text-[#1B365D]">
                {t("needIntake.inferredHeading")}
              </h2>
              <StatusBadge tone="prototype" size="sm">
                {t("needIntake.inferredBadge")}
              </StatusBadge>
            </div>
            <p className="font-sans text-xs sm:text-sm text-[#1B365D]">
              {t("needIntake.inferredNotice")}
            </p>
            {discoveryResult?.intent.inferred_facts.length ? (
              <ul className="space-y-2">
                {discoveryResult.intent.inferred_facts.map((fact) => (
                  <li
                    key={`${fact.fact_key}_${String(fact.value)}`}
                    className="bg-white border border-[#CAD9E4] rounded-[10px] p-3 flex flex-wrap items-center justify-between gap-2 text-xs"
                  >
                    <div className="space-y-0.5">
                      <span className="font-mono font-bold text-[#1B365D]">
                        {fact.fact_key}: {String(fact.value)}
                      </span>
                      {fact.source_phrase ? (
                        <p className="font-sans text-[#475569]">“{fact.source_phrase}”</p>
                      ) : null}
                    </div>
                    <StatusBadge tone="prototype" size="sm">
                      {t("needIntake.inferredBadge")}
                    </StatusBadge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="font-sans text-xs sm:text-sm text-[#475569] bg-white border border-[#CAD9E4] rounded-[10px] p-3">
                {t("needIntake.confirmedFactsEmpty")}
              </p>
            )}
          </Card>
        </section>
      ) : null}

      {/* Retrieved Reviewed Candidate Schemes or Empty / No-Match States */}
      {discoveryResult ? (
        <section aria-labelledby="candidates-heading" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
            <h2
              id="candidates-heading"
              className="font-sans text-base sm:text-lg font-bold text-[#1B365D]"
            >
              {t("needIntake.candidatesHeading")}
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone="neutral" size="sm">
                {t("needIntake.candidatesCount", { count: safeCandidates.length })}
              </StatusBadge>
              <StatusBadge
                tone={workflowReadyCandidates.length > 0 ? "active" : "prototype"}
                size="sm"
              >
                {t("needIntake.workflowReadyCount", {
                  count: workflowReadyCandidates.length,
                })}
              </StatusBadge>
            </div>
          </div>

          {discoveryResult.catalogue_empty ? (
            <div className="border border-dashed border-[#CAD9E4] rounded-[12px] bg-white p-6 sm:p-8 text-center shadow-sm space-y-2">
              <StatusBadge tone="prototype" size="sm">
                {t("needIntake.emptyCatalogueHeading")}
              </StatusBadge>
              <p className="font-sans text-sm sm:text-base text-[#1B365D] max-w-2xl mx-auto">
                {discoveryResult.notice || t("needIntake.emptyCatalogueBody")}
              </p>
            </div>
          ) : safeCandidates.length === 0 ? (
            <div className="border border-dashed border-[#CAD9E4] rounded-[12px] bg-white p-6 sm:p-8 text-center shadow-sm space-y-3">
              <StatusBadge tone="prototype" size="sm">
                {t("needIntake.noMatchHeading")}
              </StatusBadge>
              <p className="font-sans text-sm sm:text-base text-[#1B365D] max-w-2xl mx-auto">
                {discoveryResult.notice || t("needIntake.noMatchBody")}
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
              {safeCandidates.map((candidate) => (
                <SchemeCard
                  key={candidate.scheme_version_id}
                  candidate={candidate}
                  locale={locale}
                  selected={selectedCandidate?.scheme_id === candidate.scheme_id}
                  onSelectCandidate={handleSelectCandidate}
                />
              ))}
            </div>
          )}

          {/* Honest discovery disclaimer from backend */}
          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {discoveryResult.disclaimer}
          </p>
        </section>
      ) : null}

      {/* Progression Footer to Screen 2 (/eligibility) */}
      <Card variant="surface" padding="md" className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="outline" size="md" onClick={() => navigate("/")}>
            ← {t("common.back")}
          </Button>
          {workflowReadyCandidates.length === 0 ? (
            <p className="font-sans text-xs sm:text-sm text-[#475569]">
              {t("needIntake.proceedDisabledHint")}
            </p>
          ) : null}
        </div>

        <Button
          variant="primary"
          size="lg"
          disabled={workflowReadyCandidates.length === 0}
          isLoading={syncing}
          onClick={() => void handleProceedToEligibility()}
        >
          {workflowReadyCandidates.length > 0
            ? t("needIntake.proceedEligibility")
            : t("needIntake.proceedNeedsWorkflowReady")}
        </Button>
      </Card>
    </div>
  );
}
