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
    <div className="bg-white border-2 border-black p-3 shadow-[2px_2px_0px_0px_#111111] space-y-2">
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
        <span className="font-mono text-xs font-bold text-black">
          {schemeVersionId} · {t("schemeCard.revisionLabel", { rev: revision })}
        </span>
      </div>

      <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-[#555555]">
        <span>
          {t("sourceStatus.lastReviewedLabel")}:{" "}
          <strong className="text-black">
            {lastReviewedAt
              ? lastReviewedAt.slice(0, 10)
              : t("schemeDetails.unavailable")}
          </strong>
        </span>
        <span>
          {t("sourceStatus.publishedLabel")}:{" "}
          <strong className="text-black">
            {publishedAt
              ? publishedAt.slice(0, 10)
              : t("schemeDetails.unavailable")}
          </strong>
        </span>
        <span>
          {t("sourceStatus.validUntilLabel")}:{" "}
          <strong className="text-black">
            {effectiveTo ?? t("schemeDetails.unavailableOngoing")}
          </strong>
        </span>
      </div>
    </div>
  );
}
