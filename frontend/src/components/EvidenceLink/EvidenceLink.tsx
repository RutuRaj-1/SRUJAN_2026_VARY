import { useTranslation } from "react-i18next";

import type { FreshnessState } from "../../types/schemeDetails";
import { StatusBadge } from "../ui/StatusBadge";

interface EvidenceLinkProps {
  sourceVersionId: string;
  publisher: string;
  documentTitle?: string;
  evidenceLocator?: string;
  url?: string | null;
  retrievedAt?: string;
  reviewedAt?: string | null;
  freshnessState?: FreshnessState;
}

export function EvidenceLink({
  sourceVersionId,
  publisher,
  documentTitle,
  evidenceLocator,
  url,
  retrievedAt,
  reviewedAt,
  freshnessState,
}: EvidenceLinkProps) {
  const { t } = useTranslation();

  return (
    <div className="bg-[#E3F2FD] border border-[#CAD9E4] p-3 space-y-1.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono font-bold text-[#1B365D]">
          {publisher} · {sourceVersionId}
        </span>
        {freshnessState ? (
          <StatusBadge
            tone={freshnessState === "fresh" ? "active" : "prototype"}
            size="sm"
          >
            {t(`sourceStatus.freshness.${freshnessState}`)}
          </StatusBadge>
        ) : null}
      </div>

      {documentTitle ? (
        <p className="font-sans font-medium text-[#1B365D]">{documentTitle}</p>
      ) : null}

      {evidenceLocator ? (
        <p className="font-mono text-xs text-[#475569]">
          {t("evidence.locatorLabel")}: {evidenceLocator}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-[#CAD9E4] font-mono text-xs">
        <div className="flex flex-wrap gap-3 text-[#475569]">
          {retrievedAt ? (
            <span>
              {t("evidence.retrievedLabel")}: {retrievedAt.slice(0, 10)}
            </span>
          ) : null}
          {reviewedAt ? (
            <span>
              {t("evidence.reviewedLabel")}: {reviewedAt.slice(0, 10)}
            </span>
          ) : null}
        </div>

        {url ? (
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-bold underline text-[#0D6862] hover:text-[#1B365D]"
          >
            {t("evidence.openOfficialLink")} ↗
          </a>
        ) : (
          <span className="text-[#475569]">{t("evidence.urlUnavailable")}</span>
        )}
      </div>
    </div>
  );
}
