import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import type {
  DependencyGraphNode,
  DependencyResolutionResponse,
} from "../../types/dependencyGraph";
import type { DocumentCheckSubmitRequest } from "../../types/documentChecks";
import type { SupportedLocale } from "../../types/enums";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { StatusBadge, type StatusTone } from "../ui/StatusBadge";

interface DependencyResolutionViewProps {
  resolution: DependencyResolutionResponse;
  locale: SupportedLocale;
  submitting?: boolean;
  onResolveDocument: (payload: DocumentCheckSubmitRequest) => Promise<void>;
}

function nodeTone(status: DependencyGraphNode["status"]): StatusTone {
  if (status === "resolved") return "active";
  if (status === "blocked") return "error";
  if (status === "available") return "prototype";
  return "neutral";
}

export function DependencyResolutionView({
  resolution,
  locale,
  submitting = false,
  onResolveDocument,
}: DependencyResolutionViewProps) {
  const { t } = useTranslation();
  const [graphFilter, setGraphFilter] = useState<"all" | "recommended">("all");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const visibleNodes = useMemo(() => {
    if (graphFilter === "recommended") {
      return resolution.graph_nodes.filter((n) => n.is_recommended_path);
    }
    return resolution.graph_nodes;
  }, [graphFilter, resolution.graph_nodes]);

  const visibleNodeIds = useMemo(
    () => new Set(visibleNodes.map((n) => n.node_id)),
    [visibleNodes]
  );

  const visibleEdges = useMemo(() => {
    return resolution.graph_edges.filter(
      (e) =>
        visibleNodeIds.has(e.from_node_id) &&
        visibleNodeIds.has(e.to_node_id) &&
        (!selectedNodeId ||
          e.from_node_id === selectedNodeId ||
          e.to_node_id === selectedNodeId)
    );
  }, [resolution.graph_edges, selectedNodeId, visibleNodeIds]);

  const nodesById = useMemo(() => {
    const map = new Map<string, DependencyGraphNode>();
    for (const n of resolution.graph_nodes) {
      map.set(n.node_id, n);
    }
    return map;
  }, [resolution.graph_nodes]);

  return (
    <section aria-labelledby="dep-graph-heading" className="space-y-6">
      <div className="border-t-3 border-[#CAD9E4] pt-6 space-y-2">
        <h2
          id="dep-graph-heading"
          className="font-mono text-base sm:text-xl font-black uppercase tracking-wider text-[#1B365D]"
        >
          {t("depGraph.heading")}
        </h2>
        <p className="font-sans text-sm text-[#475569]">{t("depGraph.subHeading")}</p>
      </div>

      {/* Circular dependency disclosure if cycles existed in curated graph */}
      {resolution.cycles_detected.length > 0 ? (
        <div
          role="note"
          className="bg-red-100 border border-[#CAD9E4] p-3 font-mono text-xs text-[#991B1B] space-y-1"
        >
          {resolution.cycles_detected.map((cyc) => (
            <p key={cyc.join("->")}>
              ■ {t("depGraph.cyclesWarning", { cycle: cyc.join(" → ") })}
            </p>
          ))}
        </div>
      ) : null}

      {/* Spoken Dependency Resolution Overview */}
      <Card variant="cream" padding="md" className="space-y-2">
        <p className="font-sans text-sm sm:text-base font-medium text-[#1B365D]">
          {resolution.voice_summary_text}
        </p>
        <AudioPlayer text={resolution.voice_summary_text} locale={locale} />
      </Card>

      {/* Directed Dependency Graph (Interactive on Desktop, Ordered Vertical Cards on Mobile) */}
      {resolution.graph_nodes.length > 0 ? (
        <Card variant="surface" padding="md" className="rounded-[14px] border border-[#CAD9E4] space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-[#CAD9E4]">
            <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D]">
              {t("depGraph.graphTitle")}
            </h3>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant={graphFilter === "all" ? "primary" : "outline"}
                onClick={() => setGraphFilter("all")}
              >
                {t("depGraph.filterAll", { count: resolution.graph_nodes.length })}
              </Button>
              <Button
                size="sm"
                variant={graphFilter === "recommended" ? "primary" : "outline"}
                onClick={() => setGraphFilter("recommended")}
              >
                {t("depGraph.filterRecommended")}
              </Button>
            </div>
          </div>

          {/* Mobile: Ordered Step Sequence Instead of Graph Grid */}
          <ol className="md:hidden space-y-2.5">
            {visibleNodes.map((node, idx) => (
              <li
                key={`mob_${node.node_id}`}
                className="flex items-start gap-3 p-3 rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC]"
              >
                <span className="w-6 h-6 rounded-full bg-white border border-[#CAD9E4] text-xs font-bold text-[#1B365D] flex items-center justify-center shrink-0">
                  {idx + 1}
                </span>
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-1">
                    <span className="font-sans text-sm font-bold text-[#1B365D] wrap-anywhere">
                      {node.label}
                    </span>
                    <StatusBadge tone={nodeTone(node.status)} size="sm">
                      {t(`depGraph.status.${node.status}`)}
                    </StatusBadge>
                  </div>
                </div>
              </li>
            ))}
          </ol>

          {/* Tablet/Desktop Interactive Nodes Grid */}
          <div className="hidden md:grid md:grid-cols-2 xl:grid-cols-3 gap-3">
            {visibleNodes.map((node) => {
              const isSelected = selectedNodeId === node.node_id;
              return (
                <button
                  key={node.node_id}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() =>
                    setSelectedNodeId((prev) =>
                      prev === node.node_id ? null : node.node_id
                    )
                  }
                  className={`text-left p-3.5 rounded-[12px] transition-all cursor-pointer space-y-1.5 ${
                    isSelected
                      ? "bg-[#E3F2FD] text-[#1B365D] border-2 border-[#075A92] shadow-sm ring-2 ring-[#94CAF0]/40"
                      : node.status === "resolved"
                      ? "bg-[#A8E6DB]/35 text-[#1B365D] border border-[#0D6862]/25 hover:bg-white shadow-sm"
                      : node.status === "blocked"
                      ? "bg-[#FEE2E2]/65 text-[#1B365D] border border-[#B91C1C]/25 hover:bg-white shadow-sm"
                      : "bg-[#F5F9FC] text-[#1B365D] border border-[#CAD9E4] hover:bg-white shadow-sm"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span
                      className={`font-sans text-xs font-semibold ${
                        isSelected ? "text-[#075A92]" : "text-[#475569]"
                      }`}
                    >
                      {node.node_type.replace("_", " ")}
                    </span>
                    <StatusBadge tone={nodeTone(node.status)} size="sm">
                      {t(`depGraph.status.${node.status}`)}
                    </StatusBadge>
                  </div>
                  <p className="font-sans text-sm font-bold leading-snug wrap-anywhere">
                    {node.label}
                  </p>
                  {node.node_type === "document_type" ? (
                    <span
                      className={`inline-block font-sans text-xs ${
                        isSelected ? "text-[#1B365D]" : "text-[#475569]"
                      }`}
                    >
                      {node.generated_during_application
                        ? t("depGraph.timingDuringApp")
                        : t("depGraph.timingBeforeSubmission")}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>

          {/* Directed Edges List */}
          {visibleEdges.length > 0 ? (
            <ul className="hidden md:block space-y-2 pt-3 border-t border-[#CAD9E4] font-sans text-xs sm:text-sm">
              {visibleEdges.map((edge) => {
                const fromLabel = nodesById.get(edge.from_node_id)?.label ?? edge.from_node_id;
                const toLabel = nodesById.get(edge.to_node_id)?.label ?? edge.to_node_id;
                return (
                  <li
                    key={edge.edge_id}
                    className={`p-2.5 rounded-[10px] border flex flex-wrap items-center gap-2 ${
                      edge.is_cycle_edge
                        ? "bg-[#FEE2E2] border-[#B91C1C]/30 text-[#B91C1C]"
                        : edge.in_recommended_path
                        ? "bg-[#FFF4B5] border-[#785300]/25 text-[#1B365D]"
                        : "bg-white border-[#CAD9E4] text-[#1B365D]"
                    }`}
                  >
                    <span className="font-semibold">{fromLabel}</span>
                    <span className="px-2 py-0.5 rounded-[6px] bg-[#E3F2FD] text-[#075A92] border border-[#CAD9E4] font-sans text-xs font-semibold">
                      {edge.relation} →
                    </span>
                    <span className="font-semibold">{toLabel}</span>
                  </li>
                );
              })}
            </ul>
          ) : null}
        </Card>
      ) : null}

      {/* Shortest Path Alternatives Summary */}
      {resolution.alternative_recommendations.length > 0 ? (
        <Card variant="surface" padding="md" className="rounded-[12px] space-y-3">
          <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D] border-b border-[#CAD9E4] pb-2">
            {t("depGraph.alternativesHeading")}
          </h3>
          <div className="space-y-3">
            {resolution.alternative_recommendations.map((grpRec) => (
              <div key={grpRec.group_id} className="bg-[#F5F9FC] border border-[#CAD9E4] p-3 space-y-2">
                <p className="font-sans text-sm font-bold text-[#1B365D]">{grpRec.group_title}</p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {grpRec.alternatives.map((alt) => (
                    <div
                      key={alt.document_type_id}
                      className={`border border-[#CAD9E4] p-2.5 text-xs space-y-1 ${
                        alt.is_recommended ? "bg-emerald-50" : "bg-white"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1">
                        <span className="font-sans font-bold text-[#1B365D]">{alt.label}</span>
                        {alt.is_recommended ? (
                          <StatusBadge tone="active" size="sm">
                            {t("depGraph.recommendedAlt", { steps: alt.steps_required })}
                          </StatusBadge>
                        ) : null}
                      </div>
                      <p className="font-mono text-xs text-[#475569]">{alt.summary_reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Card>
      ) : null}

      {/* Topologically Ordered Prioritized Resolution Tasks */}
      <Card variant="surface" padding="md" className="rounded-[16px] border border-[#94CAF0] space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
          <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D]">
            {t("depGraph.tasksHeading", {
              count: resolution.tasks.length,
              skipped: resolution.completed_tasks_skipped_count,
            })}
          </h3>
        </div>

        {resolution.tasks.length === 0 ? (
          <div className="bg-[#A8E6DB]/40 border border-[#0D6862]/25 rounded-[12px] p-4 font-sans text-sm font-medium text-[#1B365D]">
            ✓ {t("depGraph.noPendingTasks")}
          </div>
        ) : (
          <ol className="space-y-4">
            {resolution.tasks.map((task) => {
              const badgeTone: StatusTone =
                task.task_status === "blocked" ? "error" : "prototype";
              return (
                <li
                  key={task.task_id}
                  className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-4 shadow-sm space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge tone="neutral" size="sm">
                        {t("depGraph.stepBadge", { order: task.order })}
                      </StatusBadge>
                      <StatusBadge tone={badgeTone} size="sm">
                        {t(`depGraph.status.${task.task_status}`)}
                      </StatusBadge>
                      <StatusBadge tone="neutral" size="sm">
                        {task.generated_during_application
                          ? t("depGraph.timingDuringApp")
                          : t("depGraph.timingBeforeSubmission")}
                      </StatusBadge>
                    </div>
                    <span className="font-mono text-xs font-bold uppercase text-[#475569]">
                      {task.action_relation}
                    </span>
                  </div>

                  <div className="space-y-1">
                    <h4 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
                      {task.target_document_label}
                    </h4>
                    {task.service_title ? (
                      <p className="font-sans text-sm font-medium text-[#0D6862]">
                        {task.service_title}
                      </p>
                    ) : null}
                  </div>

                  {!task.service_available && !task.generated_during_application ? (
                    <div className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[10px] p-2.5 font-sans text-xs sm:text-sm text-[#1B365D]">
                      ! {t("depGraph.unavailableServiceWarn")}
                    </div>
                  ) : null}

                  {task.unblocked_target_ids.length > 0 ? (
                    <p className="font-sans text-xs sm:text-sm font-semibold text-[#0D6862]">
                      → {t("depGraph.unblocksLabel", { targets: task.unblocked_target_ids.join(", ") })}
                    </p>
                  ) : null}

                  {task.prerequisite_document_labels.length > 0 ? (
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5 text-xs sm:text-sm">
                      <span className="font-sans font-semibold text-[#475569]">
                        {t("depGraph.prereqsLabel")}:{" "}
                      </span>
                      <span className="font-sans text-[#1B365D]">
                        {task.prerequisite_document_labels.join(", ")}
                      </span>
                    </div>
                  ) : null}

                  <dl className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs sm:text-sm">
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5">
                      <dt className="font-sans font-semibold text-[#475569]">
                        {t("depGraph.authorityLabel")}
                      </dt>
                      <dd className="font-sans text-[#1B365D] font-medium mt-0.5">{task.issuing_authority}</dd>
                    </div>
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5">
                      <dt className="font-sans font-semibold text-[#475569]">
                        {t("depGraph.feeLabel")} / {t("depGraph.timelineLabel")}
                      </dt>
                      <dd className="font-sans text-[#1B365D] font-medium mt-0.5">
                        {task.known_fee_inr !== null && task.known_fee_inr !== undefined
                          ? `₹${task.known_fee_inr} · `
                          : ""}
                        {task.known_timeline_text || t("depGraph.feeTimelineUnavailable")}
                      </dd>
                    </div>
                    {task.offline_channel ? (
                      <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5 md:col-span-2">
                        <dt className="font-sans font-semibold text-[#475569]">
                          {t("depGraph.offlineLabel")}
                        </dt>
                        <dd className="font-sans text-[#1B365D] font-medium mt-0.5">{task.offline_channel}</dd>
                      </div>
                    ) : null}
                  </dl>

                  {task.application_procedure.length > 0 ? (
                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-3 space-y-1.5 text-xs sm:text-sm">
                      <p className="font-sans font-semibold text-[#1B365D]">
                        {t("depGraph.procedureLabel")}
                      </p>
                      <ol className="list-decimal pl-5 space-y-1 font-sans text-[#1B365D]">
                        {task.application_procedure.map((stepTxt) => (
                          <li key={stepTxt}>{stepTxt}</li>
                        ))}
                      </ol>
                    </div>
                  ) : null}

                  <AudioPlayer text={task.voice_explanation} locale={locale} />

                  <div className="pt-2.5 border-t border-[#CAD9E4] flex flex-wrap items-center justify-between gap-2">
                    {task.official_url ? (
                      <a
                        href={task.official_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-civic font-sans text-xs sm:text-sm font-semibold px-3.5 py-2 bg-white border border-[#CAD9E4] rounded-[10px] text-[#075A92] hover:bg-[#075A92] hover:text-white"
                      >
                        {t("depGraph.openPortalBtn")} ↗
                      </a>
                    ) : (
                      <span className="font-sans text-xs text-[#475569]">
                        {t("evidence.urlUnavailable")}
                      </span>
                    )}

                    <Button
                      size="sm"
                      variant="primary"
                      disabled={submitting}
                      onClick={() =>
                        void onResolveDocument({
                          scheme_id: resolution.scheme_id,
                          document_type_id: task.target_document_id,
                          action: "confirm_available",
                          reported_available: true,
                          explicit_confirmation: true,
                          locale,
                        })
                      }
                    >
                      ✓ {t("depGraph.markResolvedBtn")}
                    </Button>
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </Card>

      <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
        ℹ {resolution.disclaimer}
      </p>
    </section>
  );
}
