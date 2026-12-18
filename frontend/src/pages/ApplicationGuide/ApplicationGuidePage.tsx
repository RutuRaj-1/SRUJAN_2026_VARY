import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  fetchCurrentApplicationPlan,
  generateApplicationPlan,
  PlansApiError,
  updatePlanTaskProgress,
} from "../../api/plans";
import { AudioPlayer } from "../../components/AudioPlayer/AudioPlayer";
import { TaskChecklist } from "../../components/TaskChecklist/TaskChecklist";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type { TaskStatus } from "../../types/enums";
import type { PlanResponse } from "../../types/planner";
import { safeExternalHttpUrl } from "../../utils/safeUrl";

export function ApplicationGuidePage() {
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

  const [planData, setPlanData] = useState<PlanResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [conflictNotice, setConflictNotice] = useState<boolean>(false);
  const syncedStageRef = useRef<string | null>(null);

  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage !== "application_guide" &&
      syncedStageRef.current !== session.id
    ) {
      syncedStageRef.current = session.id;
      void syncSessionPreferences({ activeStage: "application_guide" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  const sessionId = session?.id ?? null;
  const selectedSchemeId = session?.selected_scheme_id ?? null;
  const activePlanId = session?.active_plan_id ?? null;

  const loadOrGeneratePlan = useCallback(async () => {
    if (!sessionId || !guestToken) return;
    if (!selectedSchemeId && !activePlanId) {
      setPlanData(null);
      return;
    }

    setLoading(true);
    setErrorMsg(null);
    try {
      const current = await fetchCurrentApplicationPlan({
        sessionId,
        guestToken,
        locale,
      });
      setPlanData(current);
    } catch (err) {
      if (err instanceof PlansApiError && err.status === 404 && selectedSchemeId) {
        try {
          const generated = await generateApplicationPlan({
            sessionId,
            guestToken,
            schemeId: selectedSchemeId,
            locale,
            idempotencyKey: `init_${sessionId}_${selectedSchemeId}`,
          });
          setPlanData(generated);
        } catch (genErr) {
          if (genErr instanceof PlansApiError && genErr.status === 404) {
            setPlanData(null);
          } else if (genErr instanceof PlansApiError) {
            setErrorMsg(genErr.message);
          } else {
            setErrorMsg(t("session.errors.unavailable"));
          }
        }
      } else if (err instanceof PlansApiError && err.status === 404) {
        setPlanData(null);
      } else if (err instanceof PlansApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setLoading(false);
    }
  }, [activePlanId, guestToken, locale, selectedSchemeId, sessionId, t]);

  useEffect(() => {
    if (initializing) return;
    if (!sessionId || !guestToken) {
      setPlanData(null);
      return;
    }
    void loadOrGeneratePlan();
  }, [guestToken, initializing, loadOrGeneratePlan, sessionId]);

  const handleUpdateTask = async (taskId: string, nextStatus: TaskStatus) => {
    if (!session || !guestToken || !planData) return;
    setSubmitting(true);
    setErrorMsg(null);
    setConflictNotice(false);
    try {
      const updated = await updatePlanTaskProgress({
        sessionId: session.id,
        guestToken,
        planId: planData.plan.id,
        taskId,
        payload: {
          expected_revision: planData.plan.revision,
          status: nextStatus,
          explicit_confirmation: true,
          locale,
        },
      });
      setPlanData(updated);
    } catch (err) {
      if (err instanceof PlansApiError && err.status === 409) {
        setConflictNotice(true);
        await loadOrGeneratePlan();
      } else if (err instanceof PlansApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickStartGuest = async () => {
    await startSession({
      locale,
      voiceOutputEnabled: false,
      consentAccepted: true,
      initialStage: "application_guide",
    });
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  const mandatoryPercent =
    planData && planData.mandatory_total > 0
      ? Math.round((planData.mandatory_completed / planData.mandatory_total) * 100)
      : planData?.readiness_summary.overall_ready
        ? 100
        : 0;

  const activeTask = planData?.tasks.find((item) => item.id === planData.plan.current_task_id) ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.application_guide.nav")]}
        badge={t("applyPlanner.badge")}
        title={t("nav.stages.application_guide.title")}
        description={t("nav.stages.application_guide.description")}
        action={
          planData ? (
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge
                tone={
                  planData.can_proceed_to_review
                    ? "active"
                    : planData.plan.status === "BLOCKED"
                      ? "error"
                      : "prototype"
                }
                size="md"
              >
                {planData.plan.status}
              </StatusBadge>
              <StatusBadge tone="neutral" size="sm">
                {t("applyPlanner.revisionTag", { rev: planData.plan.revision })}
              </StatusBadge>
            </div>
          ) : (
            <StatusBadge tone="prototype" size="md">
              {`${t("nav.stages.application_guide.code")} // ${t("common.active")}`}
            </StatusBadge>
          )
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
            {t("applyPlanner.sessionRequiredNotice")}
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
          onRetry={() => void loadOrGeneratePlan()}
          retryLabel={t("common.retry")}
        />
      ) : null}

      {conflictNotice ? (
        <div
          role="status"
          className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] p-3.5 font-sans text-xs sm:text-sm font-semibold text-[#785300]"
        >
          ! {t("applyPlanner.conflictNotice")}
        </div>
      ) : null}

      {loading && !planData ? <LoadingState label={t("common.loading")} /> : null}

      {session && guestToken && !loading && !planData ? (
        <Card variant="cream" padding="lg" className="rounded-[12px] space-y-4">
          <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
            {t("applyPlanner.noSchemeTitle")}
          </h2>
          <p className="font-sans text-sm sm:text-base text-[#1B365D]">
            {t("applyPlanner.noSchemeBody")}
          </p>
          <Button variant="primary" size="md" onClick={() => navigate("/schemes")}>
            {t("applyPlanner.goToSchemesBtn")}
          </Button>
        </Card>
      ) : null}

      {planData && session && guestToken ? (
        <>
          {planData.recomputed ? (
            <div
              role="status"
              className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] p-3.5 font-sans text-xs sm:text-sm font-semibold text-[#785300]"
            >
              ℹ{" "}
              {t("applyPlanner.recomputedNotice", {
                reasons: planData.recompute_reasons.join(", ") || "updated",
                preserved: planData.preserved_completed_count,
              })}
            </div>
          ) : null}

          {/* Roadmap Progress Summary */}
          <Card variant="surface" padding="md" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-mono text-xs font-bold uppercase text-[#475569]">
                  {planData.scheme_title} · {planData.scheme_version_id} ·{" "}
                  {planData.application_channel}
                </p>
                <h2 className="font-mono text-sm sm:text-base font-black uppercase text-[#1B365D]">
                  {t("applyPlanner.progressHeading")}
                </h2>
              </div>
              <div className="text-right space-y-0.5">
                <p className="font-mono text-sm font-black text-[#0D6862]">
                  {t("applyPlanner.mandatorySummary", {
                    completed: planData.mandatory_completed,
                    total: planData.mandatory_total,
                    percent: mandatoryPercent,
                  })}
                </p>
                {planData.optional_total > 0 ? (
                  <p className="font-mono text-xs text-[#475569]">
                    {t("applyPlanner.optionalSummary", {
                      completed: planData.optional_completed,
                      total: planData.optional_total,
                    })}
                  </p>
                ) : null}
              </div>
            </div>

            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={mandatoryPercent}
              aria-label={t("applyPlanner.progressHeading")}
              className="w-full h-3.5 bg-[#E3F2FD] border border-[#CAD9E4]"
            >
              <div
                className="h-full bg-[#0D6862] transition-all duration-200"
                style={{ width: `${mandatoryPercent}%` }}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-2.5 flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold uppercase text-[#475569]">
                  {t("applyPlanner.eligStatusLabel")}
                </span>
                <StatusBadge
                  tone={
                    planData.eligibility_summary.overall_result === "PASS"
                      ? "active"
                      : planData.eligibility_summary.overall_result === "FAIL"
                        ? "error"
                        : "prototype"
                  }
                  size="sm"
                >
                  {planData.eligibility_summary.overall_result ?? "UNKNOWN"}
                </StatusBadge>
              </div>
              <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-2.5 flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold uppercase text-[#475569]">
                  {t("applyPlanner.docReadinessLabel")}
                </span>
                <StatusBadge
                  tone={planData.readiness_summary.overall_ready ? "active" : "prototype"}
                  size="sm"
                >
                  {Math.round(planData.readiness_summary.readiness_percent)}% (
                  {planData.readiness_summary.satisfied_groups_count}/
                  {planData.readiness_summary.applicable_groups_total})
                </StatusBadge>
              </div>
            </div>

            {activeTask ? (
              <p className="font-mono text-xs font-bold text-[#1B365D] bg-[#E3F2FD] border border-[#CAD9E4] p-2">
                ▶{" "}
                {t("applyPlanner.resumeBanner", {
                  order: activeTask.order,
                  title: activeTask.localized_title,
                })}
              </p>
            ) : null}
          </Card>

          {/* Eligibility Fail Alert */}
          {planData.eligibility_summary.overall_result === "FAIL" ? (
            <Card variant="cream" padding="md" className="border-red-800 space-y-2">
              <h3 className="font-mono text-sm font-black uppercase text-[#991B1B]">
                ! {t("applyPlanner.eligBlockedBannerTitle")}
              </h3>
              <p className="font-sans text-sm text-[#1B365D]">
                {t("applyPlanner.eligBlockedBannerBody")}
              </p>
              <Button variant="outline" size="sm" onClick={() => navigate("/eligibility")}>
                {t("applyPlanner.goToEligibilityBtn")}
              </Button>
            </Card>
          ) : null}

          {/* Unresolved Prerequisites Alert -> Route to /documents */}
          {planData.unresolved_prerequisite_count > 0 ? (
            <Card variant="cream" padding="md" className="space-y-2">
              <h3 className="font-mono text-sm font-black uppercase text-[#1B365D]">
                ■{" "}
                {t("applyPlanner.prereqBannerTitle", {
                  count: planData.unresolved_prerequisite_count,
                })}
              </h3>
              <p className="font-sans text-sm text-[#1B365D]">
                {t("applyPlanner.prereqBannerBody")}
              </p>
              <Button variant="secondary" size="sm" onClick={() => navigate("/documents")}>
                {t("applyPlanner.goToDocumentsBtn")}
              </Button>
            </Card>
          ) : null}

          {/* Spoken Overview + Scheme Official Portal New Tab */}
          <Card variant="cream" padding="md" className="rounded-[12px] space-y-3">
            <p className="font-sans text-sm font-bold text-[#1B365D]">
              {t("applyPlanner.voiceSummaryHeading")}
            </p>
            <p className="font-sans text-sm sm:text-base text-[#1B365D]">
              {planData.voice_summary_text}
            </p>
            <AudioPlayer
              text={planData.voice_summary_text}
              locale={locale}
              autoPlay={Boolean(session.voice_output_enabled)}
            />
            {safeExternalHttpUrl(planData.application_portal_url) ? (
              <div className="pt-2.5 border-t border-[#CAD9E4] flex flex-wrap items-center justify-between gap-2">
                <span className="font-sans text-xs sm:text-sm text-[#475569]">
                  {t("applyPlanner.portalReturnNote")}
                </span>
                <a
                  href={safeExternalHttpUrl(planData.application_portal_url)!}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-civic px-3.5 py-2 bg-[#1B365D] text-white font-sans text-sm font-semibold rounded-[10px] hover:bg-[#075A92]"
                >
                  {t("applyPlanner.officialPortalBtn")} ↗
                </a>
              </div>
            ) : null}
          </Card>

          {!planData.steps_published ? (
            <div
              role="note"
              className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] p-3.5 font-sans text-sm text-[#1B365D]"
            >
              ! {t("applyPlanner.noStepsPublishedNotice")}
            </div>
          ) : null}

          {/* Ordered Step-by-Step Task Checklist */}
          <TaskChecklist
            tasks={planData.tasks}
            currentTaskId={planData.plan.current_task_id}
            locale={locale}
            submitting={submitting}
            onUpdateTask={handleUpdateTask}
            onGoToDocuments={() => navigate("/documents")}
          />

          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {planData.disclaimer}
          </p>
        </>
      ) : null}

      {/* Navigation Footer */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[#CAD9E4]">
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="md" onClick={() => navigate("/schemes")}>
            {t("applyPlanner.backToSchemes")}
          </Button>
          {planData ? (
            <Button
              variant="outline"
              size="md"
              onClick={() => void loadOrGeneratePlan()}
              disabled={loading || submitting}
            >
              {t("applyPlanner.refreshPlanBtn")}
            </Button>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="md" onClick={() => navigate("/documents")}>
            {t("applyPlanner.resolveInDocsBtn")}
          </Button>
          <Button
            variant="primary"
            size="md"
            disabled={!planData?.can_proceed_to_review}
            onClick={() => navigate("/review")}
            title={
              !planData?.can_proceed_to_review ? t("applyPlanner.reviewLockedHint") : undefined
            }
          >
            {t("applyPlanner.proceedReviewBtn")}
          </Button>
        </div>
      </div>
      {planData && !planData.can_proceed_to_review ? (
        <p className="font-sans text-xs sm:text-sm text-[#475569] text-right">
          ℹ {t("applyPlanner.reviewLockedHint")}
        </p>
      ) : null}
    </div>
  );
}
