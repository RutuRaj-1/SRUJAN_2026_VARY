import { useTranslation } from "react-i18next";

import type { FreshnessState } from "../../types/schemeDetails";
import { StatusBadge } from "../ui/StatusBadge";

interface SourceStatusProps {
  schemeVersionId: string;
  revision: number;
  coverageStatus: "REVIEWED_DISCOVERY" | "WORKFLOW_READY";
  freshnessStatus: FreshnessState;
  lastReviewedAt?: string | null;
  publishedAt?: string | null;
  effectiveTo?: string | null;
}

export function SourceStatus({
  schemeVersionId,
  revision,
  coverageStatus,
  freshnessStatus,
  lastReviewedAt,
  publishedAt,
  effectiveTo,
}: SourceStatusProps) {
  const { t } = useTranslation();

  return (
    <div className="bg-white border border-[#CAD9E4] p-3 shadow-sm space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge
            tone={coverageStatus === "WORKFLOW_READY" ? "active" : "prototype"}
            size="sm"
          >
            {t(`schemeCard.coverage.${coverageStatus}`)}
          </StatusBadge>
          <StatusBadge
            tone={freshnessStatus === "fresh" ? "active" : "prototype"}
            size="sm"
          >
            {t(`sourceStatus.freshness.${freshnessStatus}`)}
          </StatusBadge>
        </div>
        <span className="font-mono text-xs font-bold text-[#1B365D]">
          {schemeVersionId} · {t("schemeCard.revisionLabel", { rev: revision })}
        </span>
      </div>

      <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs text-[#475569]">
        <span>
          {t("sourceStatus.lastReviewedLabel")}:{" "}
          <strong className="text-[#1B365D]">
            {lastReviewedAt
              ? lastReviewedAt.slice(0, 10)
              : t("schemeDetails.unavailable")}
          </strong>
        </span>
        <span>
          {t("sourceStatus.publishedLabel")}:{" "}
          <strong className="text-[#1B365D]">
            {publishedAt
              ? publishedAt.slice(0, 10)
              : t("schemeDetails.unavailable")}
          </strong>
        </span>
        <span>
          {t("sourceStatus.validUntilLabel")}:{" "}
          <strong className="text-[#1B365D]">
            {effectiveTo ?? t("schemeDetails.unavailableOngoing")}
          </strong>
        </span>
      </div>
    </div>
  );
}
