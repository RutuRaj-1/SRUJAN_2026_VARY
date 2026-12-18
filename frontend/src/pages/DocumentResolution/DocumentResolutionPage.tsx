import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  DocumentsApiError,
  fetchDocumentDependencyResolution,
  fetchDocumentRequirements,
  submitDocumentCheck,
} from "../../api/documents";
import { AudioPlayer } from "../../components/AudioPlayer/AudioPlayer";
import { DependencyResolutionView } from "../../components/DocumentChecklist/DependencyResolutionView";
import { DocumentChecklist } from "../../components/DocumentChecklist/DocumentChecklist";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type { DependencyResolutionResponse } from "../../types/dependencyGraph";
import type {
  DocumentCheckSubmitRequest,
  DocumentRequirementsResponse,
} from "../../types/documentChecks";

export function DocumentResolutionPage() {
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

  const [reqs, setReqs] = useState<DocumentRequirementsResponse | null>(null);
  const [resolution, setResolution] = useState<DependencyResolutionResponse | null>(
    null
  );
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const syncedStageRef = useRef<string | null>(null);

  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage !== "document_resolution" &&
      syncedStageRef.current !== session.id
    ) {
      syncedStageRef.current = session.id;
      void syncSessionPreferences({ activeStage: "document_resolution" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  const sessionId = session?.id ?? null;
  const selectedSchemeId = session?.selected_scheme_id ?? null;

  const loadRequirementsAndResolution = useCallback(async () => {
    if (!sessionId || !guestToken) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const [reqResult, resResult] = await Promise.allSettled([
        fetchDocumentRequirements({
          sessionId,
          guestToken,
          schemeId: selectedSchemeId ?? undefined,
          locale,
        }),
        fetchDocumentDependencyResolution({
          sessionId,
          guestToken,
          schemeId: selectedSchemeId ?? undefined,
          locale,
        }),
      ]);

      if (reqResult.status === "rejected") {
        throw reqResult.reason;
      }
      setReqs(reqResult.value);

      if (resResult.status === "fulfilled") {
        setResolution(resResult.value);
      } else {
        setResolution(null);
      }
    } catch (err) {
      if (err instanceof DocumentsApiError && err.status === 404) {
        setErrorMsg(null);
        setReqs(null);
        setResolution(null);
      } else if (err instanceof DocumentsApiError) {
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
      setReqs(null);
      setResolution(null);
      return;
    }
    void loadRequirementsAndResolution();
  }, [guestToken, initializing, loadRequirementsAndResolution, sessionId]);

  const handleSubmitCheck = async (payload: DocumentCheckSubmitRequest) => {
    if (!session || !guestToken) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updatedReqs = await submitDocumentCheck({
        sessionId: session.id,
        guestToken,
        payload,
      });
      setReqs(updatedReqs);
      try {
        const updatedResolution = await fetchDocumentDependencyResolution({
          sessionId: session.id,
          guestToken,
          schemeId: updatedReqs.scheme_id,
          locale,
        });
        setResolution(updatedResolution);
      } catch (resErr) {
        if (!(resErr instanceof DocumentsApiError && resErr.status === 404)) {
          setErrorMsg(
            resErr instanceof DocumentsApiError
              ? resErr.message
              : t("session.errors.unavailable")
          );
        }
        setResolution(null);
      }
    } catch (err) {
      if (err instanceof DocumentsApiError) {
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
      initialStage: "document_resolution",
    });
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.document_resolution.nav")]}
        badge={t("docChecklist.badge")}
        title={t("nav.stages.document_resolution.title")}
        description={t("nav.stages.document_resolution.description")}
        action={
          <StatusBadge
            tone={reqs?.summary.overall_ready ? "active" : "prototype"}
            size="md"
          >
            {reqs
              ? reqs.summary.overall_ready
                ? t("docChecklist.overallReadyBadge")
                : t("docChecklist.needsAttentionBadge", {
                    count: reqs.summary.missing_or_incomplete_groups,
                  })
              : `${t("nav.stages.document_resolution.code")} // ${t("common.active")}`}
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
            {t("docChecklist.sessionRequiredNotice")}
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
          onRetry={() => void loadRequirementsAndResolution()}
          retryLabel={t("common.retry")}
        />
      ) : null}

      {loading && !reqs ? <LoadingState label={t("common.loading")} /> : null}

      {session && guestToken && !loading && !reqs ? (
        <Card variant="cream" padding="lg" className="space-y-4">
          <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
            {t("docChecklist.noSchemeTitle")}
          </h2>
          <p className="font-sans text-sm sm:text-base text-[#1B365D]">
            {t("docChecklist.noSchemeBody")}
          </p>
          <Button variant="primary" size="md" onClick={() => navigate("/schemes")}>
            {t("docChecklist.goToSchemesBtn")}
          </Button>
        </Card>
      ) : null}

      {reqs && session && guestToken ? (
        <>
          <Card variant="surface" padding="md" className="rounded-[16px] border border-[#94CAF0] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-sans text-xs sm:text-sm font-semibold text-[#475569]">
                  {reqs.scheme_title} · {reqs.scheme_version_id}
                </p>
                <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
                  {t("docChecklist.readinessHeading")}
                </h2>
              </div>
              <span className="font-sans text-sm sm:text-base font-bold text-[#0D6862]">
                {t("docChecklist.groupsSummary", {
                  satisfied: reqs.summary.satisfied_groups_count,
                  total: reqs.summary.applicable_groups_total,
                  percent: reqs.summary.readiness_percent,
                })}
              </span>
            </div>

            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(reqs.summary.readiness_percent)}
              aria-label={t("docChecklist.readinessHeading")}
              className="w-full h-3.5 rounded-full overflow-hidden bg-[#E3F2FD] border border-[#CAD9E4]"
            >
              <div
                className="h-full rounded-full bg-[#0D6862] transition-all duration-200"
                style={{ width: `${reqs.summary.readiness_percent}%` }}
              />
            </div>

            <p className="font-sans text-xs sm:text-sm text-[#785300] bg-[#FFF4B5] border border-[#785300]/25 rounded-[10px] p-2.5">
              ℹ {t("docChecklist.separateEligibilityBanner")}
            </p>
          </Card>

          <Card variant="cream" padding="md" className="rounded-[12px] space-y-2">
            <p className="font-sans text-sm font-bold text-[#1B365D]">
              {t("docChecklist.voiceSummaryHeading")}
            </p>
            <p className="font-sans text-sm sm:text-base text-[#1B365D]">
              {reqs.voice_summary_text}
            </p>
            <AudioPlayer
              text={reqs.voice_summary_text}
              locale={locale}
              autoPlay={Boolean(session.voice_output_enabled)}
            />
          </Card>

          <DocumentChecklist
            requirements={reqs}
            sessionId={session.id}
            guestToken={guestToken}
            locale={locale}
            submitting={submitting}
            onSubmitCheck={handleSubmitCheck}
          />

          {resolution ? (
            <DependencyResolutionView
              resolution={resolution}
              locale={locale}
              submitting={submitting}
              onResolveDocument={handleSubmitCheck}
            />
          ) : null}

          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {reqs.disclaimer}
          </p>
        </>
      ) : null}

      <Card
        variant="surface"
        padding="md"
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <Button variant="outline" size="md" onClick={() => navigate("/apply")}>
          {t("docChecklist.backToApply")}
        </Button>

        <Button
          variant="primary"
          size="lg"
          onClick={() => navigate("/review")}
        >
          {t("docChecklist.proceedReview")}
        </Button>
      </Card>
    </div>
  );
}
