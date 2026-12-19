import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  ApplicationApiError,
  fetchApplicationStatus,
  submitStatusEvent,
} from "../../api/application";
import { AudioPlayer } from "../../components/AudioPlayer/AudioPlayer";
import { EvidenceLink } from "../../components/EvidenceLink/EvidenceLink";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type {
  ApplicationStatusResponse,
  StatusEventCreateRequest,
} from "../../types/application";
import { safeExternalHttpUrl } from "../../utils/safeUrl";

export function FollowUpPage() {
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

  const [statusData, setStatusData] = useState<ApplicationStatusResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [eventType, setEventType] =
    useState<StatusEventCreateRequest["event_type"]>("CORRECTION_REPORTED");
  const [nextStatus, setNextStatus] =
    useState<StatusEventCreateRequest["status"]>("CORRECTION_REPORTED");
  const [refInput, setRefInput] = useState<string>("");
  const syncedStageRef = useRef<string | null>(null);

  useEffect(() => {
    if (!session || !guestToken) return;
    if (session.active_stage !== "follow_up" && syncedStageRef.current !== session.id) {
      syncedStageRef.current = session.id;
      void syncSessionPreferences({ activeStage: "follow_up" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  const sessionId = session?.id ?? null;

  const loadStatus = useCallback(async () => {
    if (!sessionId || !guestToken) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchApplicationStatus({
        sessionId,
        guestToken,
        locale,
      });
      setStatusData(res);
    } catch (err) {
      if (err instanceof ApplicationApiError && err.status === 404) {
        setStatusData(null);
      } else if (err instanceof ApplicationApiError) {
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
      setStatusData(null);
      return;
    }
    void loadStatus();
  }, [guestToken, initializing, loadStatus, sessionId]);

  const handleReportStatusEvent = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!session || !guestToken || submitting) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updated = await submitStatusEvent({
        sessionId: session.id,
        guestToken,
        payload: {
          event_type: eventType,
          status: nextStatus,
          provenance: "user_reported",
          reference_number: refInput.trim() || null,
          locale,
        },
      });
      setStatusData(updated);
      setRefInput("");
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
      initialStage: "follow_up",
    });
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.follow_up.nav")]}
        badge={t("followUpScreen.badge")}
        title={t("nav.stages.follow_up.title")}
        description={t("nav.stages.follow_up.description")}
        action={
          statusData ? (
            <StatusBadge
              tone={statusData.latest_provenance === "official_verified" ? "active" : "prototype"}
              size="md"
            >
              {statusData.plan_status}
            </StatusBadge>
          ) : (
            <StatusBadge tone="prototype" size="md">
              {`${t("nav.stages.follow_up.code")} // ${t("common.active")}`}
            </StatusBadge>
          )
        }
      />

      {!session || !guestToken ? (
        <Card variant="cream" padding="md" className="space-y-3">
          <h2 className="font-sans text-base font-bold text-[#1B365D]">
            {t("session.requiredNoticeTitle")}
          </h2>
          <p className="font-sans text-sm text-[#1B365D]">
            {t("followUpScreen.sessionRequiredNotice")}
          </p>
          <div className="flex flex-wrap items-center gap-3">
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
          onRetry={() => void loadStatus()}
          retryLabel={t("common.retry")}
        />
      ) : null}

      {loading && !statusData ? <LoadingState label={t("common.loading")} /> : null}

      {session && guestToken && !loading && !statusData ? (
        <Card variant="cream" padding="lg" className="space-y-4">
          <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
            {t("followUpScreen.noPlanTitle")}
          </h2>
          <p className="font-sans text-sm sm:text-base text-[#1B365D]">
            {t("followUpScreen.noPlanBody")}
          </p>
          <Button variant="primary" size="md" onClick={() => navigate("/review")}>
            {t("followUpScreen.goToReviewBtn")}
          </Button>
        </Card>
      ) : null}

      {statusData && session && guestToken ? (
        <>
          {/* Recorded Status & Masked Reference Summary */}
          <Card variant="surface" padding="md" className="space-y-3 rounded-[14px]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="font-sans text-xs font-medium text-[#475569] wrap-anywhere">
                  {statusData.scheme_title}
                </p>
                <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
                  {t("followUpScreen.statusHeading")}
                </h2>
              </div>
              <StatusBadge
                tone={
                  statusData.latest_provenance === "official_verified" ? "active" : "prototype"
                }
                size="sm"
              >
                {statusData.latest_provenance === "official_verified"
                  ? "OFFICIAL VERIFIED"
                  : statusData.latest_provenance === "system_derived"
                    ? "SYSTEM DERIVED"
                    : "CITIZEN-REPORTED (SELF-DECLARED)"}
              </StatusBadge>
            </div>

            <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 font-sans text-xs sm:text-sm bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3.5">
              <div>
                <dt className="font-semibold text-[#475569]">
                  {t("followUpScreen.submittedAtLabel")}
                </dt>
                <dd className="text-[#1B365D] font-semibold mt-0.5">
                  {statusData.submitted_at
                    ? new Date(statusData.submitted_at).toLocaleString()
                    : t("schemeDetails.unavailable")}
                </dd>
              </div>
              <div>
                <dt className="font-semibold text-[#475569]">
                  {t("followUpScreen.maskedRefLabel")}
                </dt>
                <dd className="text-[#0D6862] font-bold mt-0.5 font-mono">
                  {statusData.masked_reference ?? t("schemeDetails.unavailable")}
                </dd>
              </div>
            </dl>

            <p className="font-sans text-xs sm:text-sm bg-[#FFF4B5] border border-[#785300]/25 rounded-[10px] p-3 text-[#1B365D]">
              ℹ {t("followUpScreen.provenanceDisclaimer")}
            </p>
          </Card>

          {/* Spoken Follow-Up Overview */}
          <Card variant="cream" padding="md" className="rounded-[12px] space-y-2">
            <p className="font-sans text-sm font-bold text-[#1B365D]">
              {t("followUpScreen.voiceSummaryHeading")}
            </p>
            <p className="font-sans text-sm sm:text-base text-[#1B365D]">
              {statusData.voice_summary_text}
            </p>
            <AudioPlayer
              text={statusData.voice_summary_text}
              locale={locale}
              autoPlay={Boolean(session.voice_output_enabled)}
            />
          </Card>

          {/* Persisted Application Timeline */}
          <Card variant="surface" padding="md" className="rounded-[12px] space-y-3">
            <h3 className="font-sans text-base font-bold text-[#1B365D]">
              {t("followUpScreen.timelineEventsHeading")} ({statusData.events.length})
            </h3>
            <ol className="space-y-3 border-l-2 border-[#94CAF0] pl-4">
              {statusData.events.map((ev) => (
                <li key={ev.id} className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-3.5 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        tone={ev.is_official_verified ? "active" : "prototype"}
                        size="sm"
                      >
                        {ev.provenance_label}
                      </StatusBadge>
                      <span className="font-sans text-xs sm:text-sm font-semibold text-[#1B365D]">
                        {ev.status} · {ev.event_type}
                      </span>
                    </div>
                    <span className="font-mono text-xs text-[#475569]">
                      {new Date(ev.recorded_at).toLocaleString()}
                    </span>
                  </div>
                  {ev.masked_reference ? (
                    <p className="font-mono text-xs text-[#0D6862] font-bold">
                      Ref: {ev.masked_reference}
                    </p>
                  ) : null}
                </li>
              ))}
            </ol>
          </Card>

          {/* Tracking Links, Grievance Channels & Follow-Up Instructions */}
          <Card variant="surface" padding="md" className="rounded-[12px] space-y-3">
            <h3 className="font-sans text-base font-bold text-[#1B365D]">
              {t("followUpScreen.trackingChannelsHeading")}
            </h3>
            <ul className="list-disc pl-5 font-sans text-sm text-[#1B365D] space-y-1">
              {statusData.follow_up_instructions.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            <div className="bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[10px] p-3 font-sans text-xs sm:text-sm flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-[#475569]">
                {t("followUpScreen.processingTimelineLabel")}:
              </span>
              <span className="font-bold text-[#1B365D]">
                {statusData.processing_timeline_text ?? t("schemeDetails.unavailable")}
              </span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 font-sans text-xs sm:text-sm">
              <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-3 space-y-1">
                <p className="font-semibold text-[#475569]">
                  {t("followUpScreen.trackingLinksLabel")}
                </p>
                {statusData.official_tracking_links.map(safeExternalHttpUrl).filter(Boolean).length > 0 ? (
                  statusData.official_tracking_links
                    .map(safeExternalHttpUrl)
                    .filter((u): u is string => Boolean(u))
                    .map((url) => (
                      <a
                        key={url}
                        href={url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block underline font-semibold text-[#075A92] hover:text-[#1B365D] break-all"
                      >
                        {url} ↗
                      </a>
                    ))
                ) : (
                  <p className="text-[#475569]">{t("schemeDetails.unavailable")}</p>
                )}
              </div>

              <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-3 space-y-1">
                <p className="font-semibold text-[#475569]">
                  {t("followUpScreen.grievanceLabel")}
                </p>
                {statusData.grievance_channels.length > 0 ? (
                  statusData.grievance_channels.map((g) => <p key={g}>{g}</p>)
                ) : (
                  <p className="text-[#475569]">{t("schemeDetails.unavailable")}</p>
                )}
              </div>
            </div>
            {statusData.source_references.slice(0, 2).map((src) => (
              <EvidenceLink
                key={src.source_version_id}
                sourceVersionId={src.source_version_id}
                publisher={src.publisher}
                url={src.source_url}
                retrievedAt={src.retrieved_at ?? undefined}
              />
            ))}
          </Card>

          {/* Self-Reported Correction / Outcome Update Form */}
          <Card variant="cream" padding="md" className="rounded-[12px] space-y-3">
            <h3 className="font-sans text-base font-bold text-[#1B365D]">
              {t("followUpScreen.updateFormHeading")}
            </h3>
            <form onSubmit={(e) => void handleReportStatusEvent(e)} className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="followup-event-type"
                    className="block font-sans text-xs sm:text-sm font-semibold text-[#1B365D] mb-1"
                  >
                    {t("followUpScreen.eventTypeLabel")}
                  </label>
                  <select
                    id="followup-event-type"
                    value={eventType}
                    onChange={(e) => {
                      const val = e.target.value as StatusEventCreateRequest["event_type"];
                      setEventType(val);
                      setNextStatus(val);
                    }}
                    className="w-full min-h-[44px] px-3 py-2 border border-[#CAD9E4] rounded-[12px] bg-white font-sans text-sm font-medium text-[#1B365D]"
                  >
                    <option value="CORRECTION_REPORTED">
                      {t("followUpScreen.eventTypes.CORRECTION_REPORTED")}
                    </option>
                    <option value="OUTCOME_REPORTED">
                      {t("followUpScreen.eventTypes.OUTCOME_REPORTED")}
                    </option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="followup-next-status"
                    className="block font-sans text-xs sm:text-sm font-semibold text-[#1B365D] mb-1"
                  >
                    {t("followUpScreen.nextStatusLabel")}
                  </label>
                  <select
                    id="followup-next-status"
                    value={nextStatus}
                    onChange={(e) =>
                      setNextStatus(e.target.value as StatusEventCreateRequest["status"])
                    }
                    className="w-full min-h-[44px] px-3 py-2 border border-[#CAD9E4] rounded-[12px] bg-white font-sans text-sm font-medium text-[#1B365D]"
                  >
                    <option value="CORRECTION_REPORTED">
                      {t("followUpScreen.planStatuses.CORRECTION_REPORTED")}
                    </option>
                    <option value="OUTCOME_REPORTED">
                      {t("followUpScreen.planStatuses.OUTCOME_REPORTED")}
                    </option>
                    <option value="CLOSED">
                      {t("followUpScreen.planStatuses.CLOSED")}
                    </option>
                  </select>
                </div>
              </div>

              <div>
                <label
                  htmlFor="followup-new-ref"
                  className="block font-sans text-xs sm:text-sm font-semibold text-[#1B365D] mb-1"
                >
                  {t("followUpScreen.newRefLabel")}
                </label>
                <input
                  id="followup-new-ref"
                  type="text"
                  value={refInput}
                  onChange={(e) => setRefInput(e.target.value)}
                  className="w-full min-h-[44px] px-3.5 py-2.5 border border-[#CAD9E4] rounded-[12px] bg-white focus:border-[#075A92] font-sans text-sm text-[#1B365D]"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <Button variant="outline" size="md" onClick={() => navigate("/review")}>
                  {t("followUpScreen.backToReview")}
                </Button>
                <Button type="submit" variant="primary" size="md" isLoading={submitting}>
                  {t("followUpScreen.submitUpdateBtn")}
                </Button>
              </div>
            </form>
          </Card>

          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {statusData.disclaimer}
          </p>
        </>
      ) : null}
    </div>
  );
}
