import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  EligibilityApiError,
  fetchEligibilityQuestions,
  submitEligibilityAnswer,
} from "../../api/eligibility";
import {
  QuestionCard,
  type QuestionDraftValue,
} from "../../components/QuestionCard/QuestionCard";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type {
  AnsweredFactItem,
  PrioritizedQuestionItem,
  QuestionnaireStateResponse,
} from "../../types/eligibility";
import type { FactProvenance, SupportedLocale } from "../../types/enums";

function formatFactValue(
  fact: AnsweredFactItem,
  locale: SupportedLocale,
  yesLabel: string,
  noLabel: string
): string {
  if (typeof fact.value === "boolean") {
    return fact.value ? yesLabel : noLabel;
  }
  const match = fact.options.find((opt) => opt.value === String(fact.value));
  if (match) {
    return match.labels[locale] || match.labels["en-IN"] || String(fact.value);
  }
  if (fact.units) {
    return `${String(fact.value)} ${fact.units}`;
  }
  return String(fact.value);
}

export function EligibilityPage() {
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
  } = useSession();

  const [qState, setQState] = useState<QuestionnaireStateResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState<number>(0);
  const [editingFact, setEditingFact] = useState<AnsweredFactItem | null>(null);

  const syncedStageRef = useRef<string | null>(null);

  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage !== "eligibility" &&
      syncedStageRef.current !== session.id
    ) {
      syncedStageRef.current = session.id;
      void syncSessionPreferences({ activeStage: "eligibility" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  const sessionId = session?.id ?? null;

  const loadQuestionnaire = useCallback(async () => {
    if (!sessionId || !guestToken) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await fetchEligibilityQuestions({
        sessionId,
        guestToken,
        locale,
      });
      setQState(data);
      setActiveIndex((prev) =>
        data.questions.length === 0 ? 0 : Math.min(prev, data.questions.length - 1)
      );
    } catch (err) {
      if (err instanceof EligibilityApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setLoading(false);
    }
  }, [guestToken, locale, sessionId, t]);

  useEffect(() => {
    if (initializing) return;
    if (!sessionId || !guestToken) {
      setQState(null);
      return;
    }
    void loadQuestionnaire();
  }, [guestToken, initializing, loadQuestionnaire, sessionId]);

  const handleQuickStartGuest = async () => {
    await startSession({
      locale,
      voiceOutputEnabled: false,
      consentAccepted: true,
      initialStage: "eligibility",
    });
  };

  const handleConfirmAnswer = async (args: {
    factKey: string;
    value: QuestionDraftValue;
    provenance: FactProvenance;
  }) => {
    if (!session || !guestToken) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updated = await submitEligibilityAnswer({
        sessionId: session.id,
        guestToken,
        payload: {
          fact_key: args.factKey,
          action: "confirm",
          value: args.value,
          provenance: args.provenance,
          explicit_confirmation: true,
          locale,
        },
      });
      setQState(updated);
      setEditingFact(null);
      setActiveIndex((prev) =>
        updated.questions.length === 0
          ? 0
          : Math.min(prev, updated.questions.length - 1)
      );
      await refreshSession();
    } catch (err) {
      if (err instanceof EligibilityApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleSkipQuestion = async (factKey: string) => {
    if (!session || !guestToken) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updated = await submitEligibilityAnswer({
        sessionId: session.id,
        guestToken,
        payload: {
          fact_key: factKey,
          action: "skip",
          provenance: "user_mcq",
          explicit_confirmation: false,
          locale,
        },
      });
      setQState(updated);
      setActiveIndex((prev) =>
        updated.questions.length === 0
          ? 0
          : Math.min(prev, updated.questions.length - 1)
      );
      await refreshSession();
    } catch (err) {
      if (err instanceof EligibilityApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleUnskipQuestion = async (factKey: string) => {
    if (!session || !guestToken) return;
    const remainingSkips = (qState?.skipped_fact_keys ?? []).filter(
      (k) => k !== factKey
    );
    await syncSessionPreferences({ skippedFactKeys: remainingSkips });
    await loadQuestionnaire();
    setActiveIndex(0);
  };

  const handleProceedToSchemes = async () => {
    if (session && guestToken) {
      await syncSessionPreferences({ activeStage: "scheme_detail" });
    }
    navigate("/schemes");
  };

  const editQuestionModel = useMemo<PrioritizedQuestionItem | null>(() => {
    if (!editingFact) return null;
    const promptText = editingFact.prompt || editingFact.fact_key;
    return {
      fact_key: editingFact.fact_key,
      value_type: editingFact.value_type,
      input_kind: editingFact.input_kind,
      units: editingFact.units ?? null,
      sensitivity: "low",
      prompt: promptText,
      help_text: null,
      prompts: {
        "mr-IN": promptText,
        "hi-IN": promptText,
        "en-IN": promptText,
        "bn-IN": promptText,
        "te-IN": promptText,
        "ta-IN": promptText,
        "gu-IN": promptText,
      },
      help_texts: {},
      options: editingFact.options,
      min_value: editingFact.min_value ?? null,
      max_value: editingFact.max_value ?? null,
      schemes_resolved_count: 1,
      scheme_ids: [],
      is_contradictory: false,
      is_skipped: false,
      source_version_ids: [],
    };
  }, [editingFact]);

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  const activeQuestion = qState?.questions[activeIndex] ?? null;
  const answeredCount = qState?.answered_facts.length ?? 0;
  const remainingCount = qState?.questions.length ?? 0;
  const skippedCount = qState?.skipped_fact_keys.length ?? 0;
  const totalObserved = Math.max(1, answeredCount + remainingCount + skippedCount);
  const confirmedShare = Math.round((answeredCount / totalObserved) * 100);
  const skippedShare = Math.round((skippedCount / totalObserved) * 100);
  const lastAnsweredFact =
    qState && qState.answered_facts.length > 0
      ? [...qState.answered_facts].sort((a, b) =>
          b.updated_at.localeCompare(a.updated_at)
        )[0]
      : null;

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.eligibility.nav")]}
        badge={t("eligibilityScreen.badge")}
        title={t("nav.stages.eligibility.title")}
        description={t("nav.stages.eligibility.description")}
        action={
          <StatusBadge
            tone={qState?.assessment_complete ? "active" : "prototype"}
            size="md"
          >
            {qState
              ? qState.assessment_complete
                ? t("eligibilityScreen.allResolvedBadge")
                : t("eligibilityScreen.remainingLabel", {
                    remaining: qState.remaining_questions,
                  })
              : `${t("nav.stages.eligibility.code")} // ${t("common.active")}`}
          </StatusBadge>
        }
      />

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
            {t("eligibilityScreen.sessionRequiredNotice")}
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

      {errorMsg ? (
        <ErrorBanner
          message={errorMsg}
          onRetry={() => void loadQuestionnaire()}
          retryLabel={t("common.retry")}
        />
      ) : null}

      {loading && !qState ? (
        <LoadingState label={t("common.loading")} />
      ) : null}

      {qState &&
      qState.evaluation.assessments.length === 0 &&
      qState.evaluation.skipped_candidates.length === 0 ? (
        <Card variant="cream" padding="lg" className="space-y-4">
          <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
            {t("eligibilityScreen.noCandidatesTitle")}
          </h2>
          <p className="font-sans text-sm sm:text-base text-[#1B365D]">
            {t("eligibilityScreen.noCandidatesBody")}
          </p>
          <Button variant="primary" size="md" onClick={() => navigate("/need")}>
            {t("eligibilityScreen.goToNeedBtn")}
          </Button>
        </Card>
      ) : null}

      {qState && (qState.evaluation.assessments.length > 0 || qState.evaluation.skipped_candidates.length > 0) ? (
        <>
          {/* Honest Adaptive Progress & Live Summary Strip */}
          {qState.evaluation.assessments.length > 0 ? (
            <>
              <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[14px] p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="space-y-0.5">
                    <span className="block font-sans text-xs sm:text-sm font-semibold text-[#1B365D]">
                      {t("eligibilityScreen.adaptiveProgressSummary", {
                        answered: answeredCount,
                        remaining: remainingCount,
                      })}
                    </span>
                    <span className="block font-sans text-xs text-[#475569]">
                      {t("eligibilityScreen.adaptiveProgressNote")}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <StatusBadge tone="active" size="sm">
                      {t("eligibilityScreen.eligibleCountLabel")}: {qState.summary_counts.eligible}
                    </StatusBadge>
                    <StatusBadge tone="prototype" size="sm">
                      {t("eligibilityScreen.potentialCountLabel")}: {qState.summary_counts.potentially_eligible}
                    </StatusBadge>
                    {qState.summary_counts.unmet > 0 ? (
                      <StatusBadge tone="error" size="sm">
                        {t("eligibilityScreen.unmetCountLabel")}: {qState.summary_counts.unmet}
                      </StatusBadge>
                    ) : null}
                  </div>
                </div>
                <div
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={confirmedShare}
                  aria-label={t("eligibilityScreen.progressHeading")}
                  className="w-full h-2.5 rounded-full bg-white border border-[#CAD9E4] overflow-hidden flex"
                >
                  {confirmedShare > 0 ? (
                    <div
                      className="h-full bg-[#0D6862] transition-all duration-200"
                      style={{ width: `${confirmedShare}%` }}
                    />
                  ) : null}
                  {skippedShare > 0 ? (
                    <div
                      className="h-full bg-[#94CAF0] transition-all duration-200"
                      style={{ width: `${skippedShare}%` }}
                    />
                  ) : null}
                </div>
              </div>

              {/* Primary Single Question Focus (or Completion Summary) */}
              {editingFact && editQuestionModel ? (
                <QuestionCard
                  question={editQuestionModel}
                  locale={locale}
                  questionIndex={0}
                  totalQuestions={1}
                  isSubmitting={submitting}
                  isEditing
                  initialValue={editingFact.value}
                  onConfirm={handleConfirmAnswer}
                  onCancelEdit={() => setEditingFact(null)}
                />
              ) : activeQuestion ? (
                <QuestionCard
                  question={activeQuestion}
                  locale={locale}
                  questionIndex={activeIndex}
                  totalQuestions={qState.questions.length}
                  isSubmitting={submitting}
                  autoPlayVoice={Boolean(session?.voice_output_enabled)}
                  onConfirm={handleConfirmAnswer}
                  onSkip={handleSkipQuestion}
                  onPrev={() => {
                    if (activeIndex > 0) {
                      setActiveIndex((prev) => Math.max(0, prev - 1));
                    } else if (lastAnsweredFact) {
                      setEditingFact(lastAnsweredFact);
                    }
                  }}
                  onNext={() =>
                    setActiveIndex((prev) =>
                      Math.min(qState.questions.length - 1, prev + 1)
                    )
                  }
                  hasPrev={activeIndex > 0 || Boolean(lastAnsweredFact)}
                  hasNext={activeIndex < qState.questions.length - 1}
                />
              ) : (
                <Card variant="cream" padding="md" className="rounded-[14px] space-y-2 border border-[#94CAF0]">
                  <StatusBadge tone="active" size="sm">
                    {t("eligibilityScreen.allResolvedBadge")}
                  </StatusBadge>
                  <h2 className="font-sans text-lg font-bold text-[#1B365D]">
                    {t("eligibilityScreen.completedTitle")}
                  </h2>
                  <p className="font-sans text-sm sm:text-base text-[#475569]">
                    {t("eligibilityScreen.completedBody")}
                  </p>
                </Card>
              )}
            </>
          ) : null}

          {/* Discovery-Only Schemes Notice (Never Falsely Declared Eligible) */}
          {qState.evaluation.skipped_candidates.length > 0 ? (
            <Card variant="surface" padding="md" className="rounded-[14px] border border-[#CAD9E4] space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("eligibilityScreen.discoveryOnlyHeading", {
                    count: qState.evaluation.skipped_candidates.length,
                  })}
                </h2>
                <StatusBadge tone="neutral" size="sm">
                  {t("eligibilityScreen.discoveryOnlyBadge")}
                </StatusBadge>
              </div>
              <p className="font-sans text-xs sm:text-sm text-[#475569] leading-relaxed">
                {t("eligibilityScreen.discoveryOnlyNote")}
              </p>
            </Card>
          ) : null}

          {/* Progressive Disclosure: Saved Answers & Per-Scheme Preliminary Status */}
          <details className="group bg-[#F5F9FC] border border-[#CAD9E4] rounded-[14px] p-4">
            <summary className="cursor-pointer list-none flex items-center justify-between gap-2 font-sans text-sm font-semibold text-[#075A92] min-h-[44px]">
              <span>
                {t("civicUi.reviewPastAnswersBtn", {
                  count: qState.answered_facts.length + qState.skipped_fact_keys.length,
                })}
              </span>
              <span aria-hidden="true" className="transition-transform group-open:rotate-180">
                ▾
              </span>
            </summary>

            <div className="pt-4 mt-3 border-t border-[#CAD9E4] grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-3 min-w-0">
                <h2 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("eligibilityScreen.answeredHeading")}
                </h2>

                {qState.answered_facts.length === 0 &&
                qState.skipped_fact_keys.length === 0 ? (
                  <p className="font-sans text-sm text-[#475569]">
                    {t("eligibilityScreen.answeredEmpty")}
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {qState.answered_facts.map((fact) => (
                      <li
                        key={fact.fact_id}
                        className="bg-white border border-[#CAD9E4] rounded-[12px] p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                      >
                        <div className="space-y-0.5 min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-sans text-xs font-medium text-[#475569] wrap-anywhere">
                              {fact.prompt || fact.fact_key}
                            </span>
                            <StatusBadge tone="active" size="sm">
                              {fact.provenance === "user_voice_confirmed"
                                ? t("eligibilityScreen.provenanceVoice")
                                : t("eligibilityScreen.provenanceManual")}
                            </StatusBadge>
                          </div>
                          <p className="font-sans text-sm font-bold text-[#0D6862]">
                            {formatFactValue(
                              fact,
                              locale,
                              t("questionCard.booleanYes"),
                              t("questionCard.booleanNo")
                            )}
                          </p>
                        </div>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={submitting}
                          onClick={() => setEditingFact(fact)}
                          className="shrink-0"
                        >
                          {t("eligibilityScreen.editAnswerBtn")}
                        </Button>
                      </li>
                    ))}

                    {qState.skipped_fact_keys.map((skippedKey) => (
                      <li
                        key={`skip_${skippedKey}`}
                        className="bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3 flex flex-wrap items-center justify-between gap-2"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-sans text-xs font-semibold text-[#1B365D]">
                            {skippedKey}
                          </span>
                          <StatusBadge tone="prototype" size="sm">
                            {t("eligibilityScreen.skippedTag")}
                          </StatusBadge>
                        </div>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={submitting}
                          onClick={() => void handleUnskipQuestion(skippedKey)}
                        >
                          {t("eligibilityScreen.answerQuestionBtn")}
                        </Button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="space-y-3 min-w-0">
                <h2 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("eligibilityScreen.liveResultsHeading")}
                </h2>
                <ul className="space-y-2">
                  {qState.evaluation.assessments.map((ev) => {
                    const tone =
                      ev.overall_status === "PASS"
                        ? "active"
                        : ev.overall_status === "FAIL"
                        ? "error"
                        : "prototype";
                    return (
                      <li
                        key={ev.evaluation_id}
                        className="bg-white border border-[#CAD9E4] rounded-[12px] p-3 flex flex-wrap items-center justify-between gap-2"
                      >
                        <span className="font-sans text-sm font-semibold text-[#1B365D] wrap-anywhere min-w-0">
                          {ev.official_name}
                        </span>
                        <StatusBadge tone={tone} size="sm">
                          {t(`eligibilityScreen.status${ev.overall_status}`)}
                        </StatusBadge>
                      </li>
                    );
                  })}
                </ul>
                <p className="font-sans text-xs text-[#475569] leading-relaxed">
                  ℹ {qState.disclaimer}
                </p>
              </div>
            </div>
          </details>
        </>
      ) : null}

      {/* Navigation & /schemes Progression Bar */}
      <Card
        variant="surface"
        padding="md"
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <Button variant="outline" size="md" onClick={() => navigate("/need")}>
          {t("eligibilityScreen.backToNeed")}
        </Button>

        <Button
          variant="primary"
          size="lg"
          disabled={!qState || !qState.can_proceed_to_schemes || syncing}
          isLoading={syncing}
          onClick={() => void handleProceedToSchemes()}
        >
          {qState?.assessment_complete
            ? t("eligibilityScreen.proceedSchemesComplete")
            : t("eligibilityScreen.proceedSchemesSkip")}
        </Button>
      </Card>
    </div>
  );
}
