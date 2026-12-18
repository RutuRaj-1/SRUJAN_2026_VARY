import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import type { SupportedLocale, TaskStatus } from "../../types/enums";
import type { PlanTaskView } from "../../types/planner";
import { safeExternalHttpUrl } from "../../utils/safeUrl";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { EvidenceLink } from "../EvidenceLink/EvidenceLink";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { StatusBadge, type StatusTone } from "../ui/StatusBadge";

interface TaskChecklistProps {
  tasks: PlanTaskView[];
  currentTaskId?: string | null;
  locale: SupportedLocale;
  submitting?: boolean;
  onUpdateTask: (taskId: string, nextStatus: TaskStatus) => Promise<void>;
  onGoToDocuments: () => void;
}

function taskStatusTone(status: TaskStatus): StatusTone {
  if (status === "COMPLETED_BY_USER") return "active";
  if (status === "BLOCKED") return "error";
  if (status === "IN_PROGRESS") return "prototype";
  return "neutral";
}

export function TaskChecklist({
  tasks,
  currentTaskId = null,
  locale,
  submitting = false,
  onUpdateTask,
  onGoToDocuments,
}: TaskChecklistProps) {
  const { t } = useTranslation();
  const [expandedMap, setExpandedMap] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!currentTaskId) return;
    setExpandedMap((prev) => ({
      ...prev,
      [currentTaskId]: true,
    }));
  }, [currentTaskId]);

  const titleById = useMemo(() => {
    const map = new Map<string, string>();
    for (const task of tasks) {
      map.set(task.id, task.localized_title);
    }
    return map;
  }, [tasks]);

  const toggleExpand = (taskId: string) => {
    setExpandedMap((prev) => ({
      ...prev,
      [taskId]: !(prev[taskId] ?? taskId === currentTaskId),
    }));
  };

  return (
    <div className="space-y-4">
      {tasks.map((task) => {
        const isCurrent = task.id === currentTaskId;
        const isExpanded = expandedMap[task.id] ?? isCurrent;
        const isDone = task.status === "COMPLETED_BY_USER" || task.status === "SKIPPED";
        const isPrereq =
          task.task_type === "prerequisite_service" || task.task_type === "document_group";

        const typeLabel =
          task.task_type === "prerequisite_service"
            ? t("applyPlanner.taskTypePrereq")
            : task.task_type === "document_group"
              ? t("applyPlanner.taskTypeDocGroup")
              : t("applyPlanner.taskTypeStep");

        const depTitles = task.depends_on_task_ids
          .map((did) => titleById.get(did))
          .filter((lbl): lbl is string => Boolean(lbl));

        return (
          <Card
            key={task.id}
            variant={isCurrent ? "surface" : isDone ? "cream" : "surface"}
            padding="md"
            className={`space-y-3 ${isCurrent ? "border-l-[6px] border-l-[#0D6862]" : ""}`}
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1.5 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2 py-0.5 bg-[#1B365D] text-white font-mono text-xs font-bold">
                    #{String(task.order).padStart(2, "0")}
                  </span>
                  <StatusBadge tone={taskStatusTone(task.status)} size="sm">
                    {t(`applyPlanner.statuses.${task.status}`)}
                  </StatusBadge>
                  <StatusBadge tone={task.is_mandatory ? "prototype" : "neutral"} size="sm">
                    {task.is_mandatory
                      ? t("applyPlanner.mandatoryBadge")
                      : t("applyPlanner.optionalBadge")}
                  </StatusBadge>
                  <span className="font-mono text-xs font-bold uppercase text-[#475569]">
                    {typeLabel}
                  </span>
                  {isCurrent ? (
                    <span className="px-2 py-0.5 bg-[#FFF4B5] border border-[#CAD9E4] font-mono text-xs font-black uppercase text-[#1B365D]">
                      ACTIVE RESUME STEP
                    </span>
                  ) : null}
                </div>

                <h3 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
                  {task.localized_title}
                </h3>

                {depTitles.length > 0 ? (
                  <p className="font-mono text-xs text-[#475569]">
                    {t("depGraph.prereqsLabel")}: {depTitles.join(" · ")}
                  </p>
                ) : null}
              </div>

              <Button
                variant="outline"
                size="sm"
                onClick={() => toggleExpand(task.id)}
                aria-expanded={isExpanded}
              >
                {isExpanded ? t("applyPlanner.collapseBtn") : t("applyPlanner.expandBtn")}
              </Button>
            </div>

            {task.blocker_reason ? (
              <div
                role="alert"
                className="bg-red-50 border border-[#CAD9E4] p-3 flex flex-wrap items-center justify-between gap-2"
              >
                <p className="font-mono text-xs font-bold text-[#991B1B]">
                  ! {task.blocker_reason}
                </p>
                {isPrereq || task.blocker_reason.includes("/documents") ? (
                  <Button variant="secondary" size="sm" onClick={onGoToDocuments}>
                    {t("applyPlanner.resolveInDocsBtn")}
                  </Button>
                ) : null}
              </div>
            ) : null}

            {isExpanded ? (
              <div className="border-t border-[#CAD9E4] pt-3.5 space-y-3.5">
                {task.step_detail.description ? (
                  <p className="font-sans text-sm sm:text-base text-[#1B365D] leading-relaxed">
                    {task.step_detail.description}
                  </p>
                ) : null}

                {/* Verified Visual Workflow Guide */}
                <div className="bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-sans text-sm font-bold text-[#1B365D]">
                      {t("applyPlanner.visualGuideHeading")}
                    </p>
                    {task.step_detail.illustration_ref ? (
                      <span className="px-2.5 py-0.5 bg-white border border-[#CAD9E4] rounded-[8px] font-mono text-xs font-semibold text-[#475569]">
                        {t("applyPlanner.illustrationRefLabel")}:{" "}
                        {task.step_detail.illustration_ref}
                      </span>
                    ) : null}
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 font-sans text-xs sm:text-sm">
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5">
                      <p className="font-semibold text-xs text-[#475569]">
                        1. {t("applyPlanner.visualInputLabel")}
                      </p>
                      <p className="text-[#1B365D] font-medium mt-0.5">
                        {task.step_detail.required_document_labels.length > 0
                          ? task.step_detail.required_document_labels.slice(0, 3).join(", ")
                          : task.step_detail.expected_input_type ?? typeLabel}
                      </p>
                    </div>
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5">
                      <p className="font-semibold text-xs text-[#475569]">
                        2. {t("applyPlanner.visualActionLabel")}
                      </p>
                      <p className="text-[#1B365D] font-medium mt-0.5">
                        {task.step_detail.issuing_authority ?? t("schemeDetails.unavailable")}
                      </p>
                    </div>
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5">
                      <p className="font-semibold text-xs text-[#475569]">
                        3. {t("applyPlanner.visualOutcomeLabel")}
                      </p>
                      <p className="text-[#1B365D] font-medium mt-0.5">
                        {task.step_detail.completion_criteria ?? task.localized_title}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Required Documents List for Step */}
                {task.step_detail.required_document_labels.length > 0 ? (
                  <div className="space-y-1.5">
                    <p className="font-sans text-xs font-semibold text-[#475569]">
                      {t("applyPlanner.requiredDocsHeading")}:
                    </p>
                    <ul className="flex flex-wrap gap-1.5">
                      {task.step_detail.required_document_labels.map((docLabel) => (
                        <li
                          key={docLabel}
                          className="px-2.5 py-1 bg-[#F5F9FC] border border-[#CAD9E4] rounded-[8px] font-sans text-xs font-medium text-[#1B365D]"
                        >
                          {docLabel}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {/* Issuing Authority, Offline Counter, Timeline */}
                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs sm:text-sm font-sans bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3">
                  <div>
                    <dt className="font-semibold text-[#475569]">
                      {t("depGraph.authorityLabel")}
                    </dt>
                    <dd className="text-[#1B365D] font-medium">
                      {task.step_detail.issuing_authority ?? t("schemeDetails.unavailable")}
                    </dd>
                  </div>
                  {task.step_detail.offline_channel ? (
                    <div>
                      <dt className="font-semibold text-[#475569]">
                        {t("depGraph.offlineLabel")}
                      </dt>
                      <dd className="text-[#1B365D] font-medium">{task.step_detail.offline_channel}</dd>
                    </div>
                  ) : null}
                  <div>
                    <dt className="font-semibold text-[#475569]">
                      {t("depGraph.timelineLabel")}
                    </dt>
                    <dd className="text-[#1B365D] font-medium">
                      {task.step_detail.known_timeline_text ??
                        t("depGraph.feeTimelineUnavailable")}
                    </dd>
                  </div>
                  {task.step_detail.known_fee_inr !== null &&
                  task.step_detail.known_fee_inr !== undefined ? (
                    <div>
                      <dt className="font-semibold text-[#475569]">
                        {t("depGraph.feeLabel")}
                      </dt>
                      <dd className="text-[#1B365D] font-mono font-semibold">INR {task.step_detail.known_fee_inr}</dd>
                    </div>
                  ) : null}
                </dl>

                {/* Spoken Step Explanation via Sarvam TTS */}
                <AudioPlayer text={task.voice_explanation} locale={locale} />

                {/* Source Citations */}
                {task.source_references.length > 0 ? (
                  <div className="space-y-1.5">
                    {task.source_references.map((src) => (
                      <EvidenceLink
                        key={src.source_version_id}
                        sourceVersionId={src.source_version_id}
                        publisher={src.publisher}
                        url={src.source_url}
                        retrievedAt={src.retrieved_at ?? undefined}
                      />
                    ))}
                  </div>
                ) : null}

                {/* Portal New-Tab Deep Link + Citizen Confirmation Buttons */}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {safeExternalHttpUrl(task.step_detail.official_deep_link) ? (
                    <a
                      href={safeExternalHttpUrl(task.step_detail.official_deep_link)!}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-civic px-3.5 py-2 bg-[#1B365D] text-white font-sans text-sm font-semibold rounded-[10px] hover:bg-[#075A92]"
                    >
                      {t("applyPlanner.officialPortalBtn")} ↗
                    </a>
                  ) : null}

                  {isPrereq ? (
                    <Button variant="secondary" size="sm" onClick={onGoToDocuments}>
                      {t("applyPlanner.resolveInDocsBtn")}
                    </Button>
                  ) : null}

                  {task.status === "PENDING" ? (
                    <>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={submitting}
                        onClick={() => void onUpdateTask(task.id, "IN_PROGRESS")}
                      >
                        {t("applyPlanner.startTaskBtn")}
                      </Button>
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={submitting}
                        onClick={() => void onUpdateTask(task.id, "COMPLETED_BY_USER")}
                      >
                        {t("applyPlanner.confirmCompleteBtn")}
                      </Button>
                      {!task.is_mandatory ? (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={submitting}
                          onClick={() => void onUpdateTask(task.id, "SKIPPED")}
                        >
                          {t("applyPlanner.skipOptionalBtn")}
                        </Button>
                      ) : null}
                    </>
                  ) : null}

                  {task.status === "IN_PROGRESS" ? (
                    <>
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={submitting}
                        onClick={() => void onUpdateTask(task.id, "COMPLETED_BY_USER")}
                      >
                        {t("applyPlanner.confirmCompleteBtn")}
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={submitting}
                        onClick={() => void onUpdateTask(task.id, "PENDING")}
                      >
                        {t("applyPlanner.reopenTaskBtn")}
                      </Button>
                      {!task.is_mandatory ? (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={submitting}
                          onClick={() => void onUpdateTask(task.id, "SKIPPED")}
                        >
                          {t("applyPlanner.skipOptionalBtn")}
                        </Button>
                      ) : null}
                    </>
                  ) : null}

                  {isDone ? (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={submitting}
                      onClick={() => void onUpdateTask(task.id, "PENDING")}
                    >
                      {t("applyPlanner.reopenTaskBtn")}
                    </Button>
                  ) : null}
                </div>

                {task.step_detail.official_deep_link ? (
                  <p className="font-sans text-xs sm:text-sm text-[#475569]">
                    ℹ {t("applyPlanner.portalReturnNote")}
                  </p>
                ) : null}
              </div>
            ) : null}
          </Card>
        );
      })}
    </div>
  );
}
