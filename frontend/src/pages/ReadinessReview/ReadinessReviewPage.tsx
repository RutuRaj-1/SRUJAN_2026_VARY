import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  ApplicationApiError,
  fetchApplicationReadiness,
  submitApplicationConfirmation,
} from "../../api/application";
import { AudioPlayer } from "../../components/AudioPlayer/AudioPlayer";
import { EvidenceLink } from "../../components/EvidenceLink/EvidenceLink";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge, type StatusTone } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type {
  ApplicationReadinessResponse,
  ReadinessCategory,
} from "../../types/application";
import { safeExternalHttpUrl } from "../../utils/safeUrl";

function categoryTone(cat: ReadinessCategory): StatusTone {
  if (cat === "ready") return "active";
  if (cat === "action_required") return "prototype";
  return "error";
}

export function ReadinessReviewPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const {
    session,
    guestToken,
    locale,
    initializing,
    syncing,
    startSession,
    refreshSession,
    syncSessionPreferences,
  } = useSession();

  const [readiness, setReadiness] = useState<ApplicationReadinessResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [confirmedCheck, setConfirmedCheck] = useState<boolean>(false);
  const [referenceInput, setReferenceInput] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const syncedStageRef = useRef<string | null>(null);

  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage !== "readiness_review" &&
      syncedStageRef.current !== session.id
    ) {
      syncedStageRef.current = session.id;
      void syncSessionPreferences({ activeStage: "readiness_review" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  const sessionId = session?.id ?? null;
  const selectedSchemeId = session?.selected_scheme_id ?? null;

  const loadReadiness = useCallback(async () => {
    if (!sessionId || !guestToken) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchApplicationReadiness({
        sessionId,
        guestToken,
        schemeId: selectedSchemeId ?? undefined,
        locale,
      });
      setReadiness(res);
    } catch (err) {
      if (err instanceof ApplicationApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setLoading(false);
    }
  }, [guestToken, locale, selectedSchemeId, sessionId, t]);

  useEffect(() => {
    if (initializing) return;
    if (!sessionId || !guestToken) {
      setReadiness(null);
      return;
    }
    void loadReadiness();
  }, [guestToken, initializing, loadReadiness, sessionId]);

  const handleConfirmSubmission = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!session || !guestToken || !readiness || !confirmedCheck) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await submitApplicationConfirmation({
        sessionId: session.id,
        guestToken,
        payload: {
          explicit_confirmation: true,
          expected_plan_revision: readiness.plan_revision ?? undefined,
          submission_channel: readiness.submission_instructions?.channel ?? undefined,
          reference_number: referenceInput.trim() || null,
          locale,
        },
      });
      await refreshSession();
      navigate("/follow-up");
    } catch (err) {
      if (err instanceof ApplicationApiError) {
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
      initialStage: "readiness_review",
    });
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.readiness_review.nav")]}
        badge={t("readinessScreen.badge")}
        title={t("nav.stages.readiness_review.title")}
        description={t("nav.stages.readiness_review.description")}
        action={
          readiness ? (
            <StatusBadge tone={categoryTone(readiness.readiness_category)} size="md">
              {t(`readinessScreen.categories.${readiness.readiness_category}`)}
            </StatusBadge>
          ) : (
            <StatusBadge tone="prototype" size="md">
              {`${t("nav.stages.readiness_review.code")} // ${t("common.active")}`}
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
            {t("readinessScreen.sessionRequiredNotice")}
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
          onRetry={() => void loadReadiness()}
          retryLabel={t("common.retry")}
        />
      ) : null}

      {loading && !readiness ? <LoadingState label={t("common.loading")} /> : null}

      {readiness && session && guestToken ? (
        <>
          {/* Spoken Readiness Summary */}
          <Card variant="cream" padding="md" className="rounded-[12px] space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-sans text-sm font-bold text-[#1B365D]">
                {t("readinessScreen.voiceSummaryHeading")}
              </p>
              {readiness.scheme_title ? (
                <span className="font-mono text-xs font-bold text-[#0D6862]">
                  {readiness.scheme_title} · {readiness.scheme_version_id}
                </span>
              ) : null}
            </div>
            <p className="font-sans text-sm sm:text-base text-[#1B365D]">
              {readiness.voice_summary_text}
            </p>
            <AudioPlayer
              text={readiness.voice_summary_text}
              locale={locale}
              autoPlay={Boolean(session.voice_output_enabled)}
            />
          </Card>

          {/* Corrective Issues List (preserves all progress cleanly) */}
          {readiness.issues.length > 0 ? (
            <Card variant="surface" padding="md" className="border-red-800 space-y-3">
              <h2 className="font-mono text-sm font-black uppercase text-[#991B1B]">
                ! {t("readinessScreen.issuesHeading")}
              </h2>
              <div className="space-y-2">
                {readiness.issues.map((issue) => (
                  <div
                    key={issue.issue_id}
                    className="bg-[#FFF4B5] border border-[#CAD9E4] p-3 flex flex-wrap items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <span className="font-mono text-xs font-black uppercase bg-white border border-[#CAD9E4] px-1.5 py-0.5 mr-2">
                        {issue.category}
                      </span>
                      <span className="font-sans text-sm font-medium text-[#1B365D]">
                        {issue.message}
                      </span>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => navigate(issue.recommended_route)}
                    >
                      {issue.recommended_action_label}
                    </Button>
                  </div>
                ))}
              </div>
            </Card>
          ) : null}

          {/* Four Consolidated Verification Panels */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card variant="surface" padding="md" className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-mono text-xs font-black uppercase text-[#1B365D]">
                  {t("readinessScreen.eligibilityPanelTitle")}
                </h3>
                <StatusBadge
                  tone={
                    readiness.eligibility_status === "PASS"
                      ? "active"
                      : readiness.eligibility_status === "FAIL"
                        ? "error"
                        : "prototype"
                  }
                  size="sm"
                >
                  {readiness.eligibility_status ?? "UNASSESSED"}
                </StatusBadge>
              </div>
              {readiness.missing_eligibility_fields.length > 0 ? (
                <p className="font-mono text-xs text-[#991B1B]">
                  Missing: {readiness.missing_eligibility_fields.join(", ")}
                </p>
              ) : null}
              <Button variant="outline" size="sm" onClick={() => navigate("/eligibility")}>
                Edit Eligibility (/eligibility)
              </Button>
            </Card>

            <Card variant="surface" padding="md" className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-mono text-xs font-black uppercase text-[#1B365D]">
                  {t("readinessScreen.docsPanelTitle")}
                </h3>
                <StatusBadge
                  tone={readiness.document_summary?.overall_ready ? "active" : "prototype"}
                  size="sm"
                >
                  {readiness.document_summary
                    ? `${Math.round(readiness.document_summary.readiness_percent)}% (${readiness.document_summary.satisfied_groups_count}/${readiness.document_summary.applicable_groups_total})`
                    : "N/A"}
                </StatusBadge>
              </div>
              <p className="font-mono text-xs text-[#475569]">
                Unresolved Prerequisites: {readiness.unresolved_prerequisite_count}
              </p>
              <Button variant="outline" size="sm" onClick={() => navigate("/documents")}>
                Update Documents (/documents)
              </Button>
            </Card>

            <Card variant="surface" padding="md" className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-mono text-xs font-black uppercase text-[#1B365D]">
                  {t("readinessScreen.tasksPanelTitle")}
                </h3>
                <StatusBadge
                  tone={
                    readiness.mandatory_tasks_completed >= readiness.mandatory_tasks_total &&
                    readiness.mandatory_tasks_total > 0
                      ? "active"
                      : "prototype"
                  }
                  size="sm"
                >
                  {readiness.mandatory_tasks_completed}/{readiness.mandatory_tasks_total}
                </StatusBadge>
              </div>
              {readiness.completed_task_titles.length > 0 ? (
                <p className="font-mono text-xs text-[#0D6862]">
                  {t("readinessScreen.completedLabel")}:{" "}
                  {readiness.completed_task_titles.join(" · ")}
                </p>
              ) : null}
              {readiness.pending_or_blocked_task_titles.length > 0 ? (
                <p className="font-mono text-xs text-[#991B1B]">
                  {t("readinessScreen.pendingLabel")}:{" "}
                  {readiness.pending_or_blocked_task_titles.join(" · ")}
                </p>
              ) : null}
              <Button variant="outline" size="sm" onClick={() => navigate("/apply")}>
                {t("readinessScreen.backToApply")}
              </Button>
            </Card>

            <Card variant="surface" padding="md" className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-mono text-xs font-black uppercase text-[#1B365D]">
                  {t("readinessScreen.freshnessPanelTitle")}
                </h3>
                <StatusBadge
                  tone={
                    readiness.source_freshness === "fresh" ||
                    readiness.source_freshness === "unverified_date"
                      ? "active"
                      : readiness.source_freshness === "expiring_soon"
                        ? "prototype"
                        : "error"
                  }
                  size="sm"
                >
                  {readiness.source_freshness ?? "UNKNOWN"}
                </StatusBadge>
              </div>
              {readiness.source_references.slice(0, 2).map((src) => (
                <EvidenceLink
                  key={src.source_version_id}
                  sourceVersionId={src.source_version_id}
                  publisher={src.publisher}
                  url={src.source_url}
                  retrievedAt={src.retrieved_at ?? undefined}
                />
              ))}
            </Card>
          </div>

          {/* Official Submission Handoff & Explicit Citizen Confirmation */}
          <Card variant="surface" padding="lg" className="rounded-[16px] space-y-4">
            <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
              {t("readinessScreen.submissionPanelTitle")}
            </h2>

            {readiness.submission_instructions ? (
              <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-2.5 font-sans text-xs sm:text-sm">
                <p>
                  <span className="font-semibold text-[#475569]">Authority:</span>{" "}
                  {readiness.submission_instructions.issuing_authority} (
                  {readiness.submission_instructions.channel})
                </p>
                {readiness.submission_instructions.processing_timeline_text ? (
                  <p>
                    <span className="font-semibold text-[#475569]">Timeline:</span>{" "}
                    {readiness.submission_instructions.processing_timeline_text}
                  </p>
                ) : null}
                {safeExternalHttpUrl(readiness.submission_instructions.official_url) ? (
                  <a
                    href={safeExternalHttpUrl(readiness.submission_instructions.official_url)!}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-civic px-3.5 py-2 bg-[#1B365D] text-white font-sans text-sm font-semibold rounded-[10px] hover:bg-[#075A92]"
                  >
                    {t("readinessScreen.openOfficialPortal")} ↗
                  </a>
                ) : null}
              </div>
            ) : null}

            <form onSubmit={(e) => void handleConfirmSubmission(e)} className="space-y-3">
              <div>
                <label
                  htmlFor="submission-ref-input"
                  className="block font-sans text-xs sm:text-sm font-semibold text-[#1B365D] mb-1.5"
                >
                  {t("readinessScreen.refInputLabel")}
                </label>
                <input
                  id="submission-ref-input"
                  type="text"
                  value={referenceInput}
                  onChange={(e) => setReferenceInput(e.target.value)}
                  disabled={!readiness.can_record_submission || submitting}
                  placeholder={t("readinessScreen.refInputPlaceholder")}
                  className="w-full px-3.5 py-2.5 border border-[#CAD9E4] bg-[#F5F9FC] focus:bg-white focus:border-[#075A92] text-[#1B365D] font-mono text-sm rounded-[10px] disabled:opacity-60"
                />
              </div>

              <label className="flex items-start gap-2.5 cursor-pointer bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3.5">
                <input
                  type="checkbox"
                  checked={confirmedCheck}
                  disabled={!readiness.can_record_submission || submitting}
                  onChange={(e) => setConfirmedCheck(e.target.checked)}
                  className="mt-1 w-4 h-4 accent-[#075A92] rounded-[4px]"
                />
                <span className="font-sans text-sm font-medium text-[#1B365D]">
                  {t("readinessScreen.confirmCheckboxLabel")}
                </span>
              </label>

              {!readiness.can_record_submission ? (
                <p className="font-sans text-xs sm:text-sm font-semibold text-[#B91C1C]">
                  ! {t("readinessScreen.lockedNotice")}
                </p>
              ) : null}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="outline" size="md" onClick={() => navigate("/documents")}>
                    {t("readinessScreen.backToDocs")}
                  </Button>
                  <Button variant="outline" size="md" onClick={() => navigate("/follow-up")}>
                    {t("readinessScreen.goToFollowUp")}
                  </Button>
                </div>

                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  isLoading={submitting}
                  disabled={!readiness.can_record_submission || !confirmedCheck || submitting}
                >
                  {t("readinessScreen.recordSubmissionBtn")}
                </Button>
              </div>
            </form>
          </Card>

          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {readiness.disclaimer}
          </p>
        </>
      ) : null}
    </div>
  );
}
