import { useTranslation } from "react-i18next";

import type { DiscoveryCandidateItem } from "../../types/discovery";
import type { SupportedLocale } from "../../types/enums";
import { safeExternalHttpUrl } from "../../utils/safeUrl";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { StatusBadge } from "../ui/StatusBadge";

interface SchemeCardProps {
  candidate: DiscoveryCandidateItem;
  locale: SupportedLocale;
  selected?: boolean;
  onSelectCandidate?: (candidate: DiscoveryCandidateItem) => void;
}

export function SchemeCard({
  candidate,
  locale,
  selected = false,
  onSelectCandidate,
}: SchemeCardProps) {
  const { t } = useTranslation();

  // Fail-closed UI guard: never display DRAFT, STALE, ARCHIVED, or unreviewed records
  if (
    candidate.coverage_status !== "WORKFLOW_READY" &&
    candidate.coverage_status !== "REVIEWED_DISCOVERY"
  ) {
    return null;
  }

  const isWorkflowReady = candidate.coverage_status === "WORKFLOW_READY";
  const jurisdictionLabel =
    candidate.jurisdiction.level === "central"
      ? t("schemeCard.jurisdictionCentral")
      : candidate.jurisdiction.state_codes.includes("MH")
      ? t("schemeCard.jurisdictionMaharashtra")
      : t("schemeCard.jurisdictionState", {
          states: candidate.jurisdiction.state_codes.join(", ") || "IN",
        });

  const benefitDesc =
    candidate.benefit_summary.amount_description[locale] ||
    candidate.benefit_summary.amount_description["en-IN"] ||
    candidate.benefit_summary.benefit_type;

  const safePortalUrl = safeExternalHttpUrl(candidate.official_url);

  return (
    <Card
      variant="surface"
      padding="md"
      className={`flex flex-col justify-between gap-3.5 rounded-[14px] ${
        selected
          ? "border-[#075A92] bg-[#E3F2FD]/45 ring-2 ring-[#94CAF0]/45"
          : "bg-white"
      }`}
    >
      <div className="space-y-3 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge tone={isWorkflowReady ? "active" : "prototype"} size="sm">
              {t(`schemeCard.coverage.${candidate.coverage_status}`)}
            </StatusBadge>
            <span className="font-sans text-xs font-medium px-2.5 py-1 rounded-[10px] bg-[#F5F9FC] border border-[#CAD9E4] text-[#475569]">
              {jurisdictionLabel}
            </span>
          </div>

          {candidate.benefit_summary.amount_inr !== null &&
          candidate.benefit_summary.amount_inr !== undefined ? (
            <span className="font-sans text-sm font-bold px-2.5 py-1 rounded-[10px] bg-[#F2FAF8] border border-[#0D6862]/25 text-[#0D6862] whitespace-nowrap">
              ₹{candidate.benefit_summary.amount_inr.toLocaleString("en-IN")}
            </span>
          ) : null}
        </div>

        <h3 className="font-sans text-base sm:text-lg font-bold text-[#1B365D] leading-snug wrap-anywhere">
          {candidate.localized_title}
        </h3>

        <p className="font-sans text-sm text-[#1B365D] leading-relaxed">
          {benefitDesc}
        </p>

        <p className="font-sans text-xs sm:text-sm text-[#475569] leading-relaxed">
          {candidate.localized_summary}
        </p>

        <details className="group rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] px-3.5 py-2.5">
          <summary className="cursor-pointer font-sans text-xs sm:text-sm font-semibold text-[#075A92] list-none flex items-center justify-between gap-2 min-h-[36px]">
            <span>{t("civicUi.moreSchemeDetails")}</span>
            <span aria-hidden="true" className="text-xs transition-transform group-open:rotate-180">
              ▾
            </span>
          </summary>

          <div className="pt-3 mt-2 border-t border-[#CAD9E4] space-y-2.5">
            {candidate.match_reasons.length > 0 ? (
              <ul className="space-y-1 font-sans text-xs sm:text-sm text-[#1B365D]">
                {candidate.match_reasons.map((reason) => (
                  <li key={reason} className="flex items-start gap-2">
                    <span aria-hidden="true" className="text-[#0D6862] font-bold">
                      ✓
                    </span>
                    <span className="wrap-anywhere">{reason}</span>
                  </li>
                ))}
              </ul>
            ) : null}

            <div className="flex flex-wrap gap-2 font-sans text-xs text-[#475569]">
              <span>
                {t("schemeCard.audienceLabel")}: <strong className="text-[#1B365D]">{candidate.beneficiary_type}</strong>
              </span>
              <span aria-hidden="true">·</span>
              <span>
                {t("schemeCard.channelLabel")}: <strong className="text-[#1B365D]">{candidate.application_channel}</strong>
              </span>
            </div>

            {candidate.source_references.length > 0 || safePortalUrl ? (
              <ul className="space-y-1 text-xs font-sans">
                {candidate.source_references.map((src) => {
                  const safeSrcUrl = safeExternalHttpUrl(src.source_url);
                  return (
                    <li key={src.source_version_id} className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[#475569] wrap-anywhere">{src.publisher}</span>
                      {safeSrcUrl ? (
                        <a
                          href={safeSrcUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="underline font-semibold text-[#075A92] hover:text-[#1B365D] shrink-0"
                        >
                          {t("schemeCard.officialSourceLink")} ↗
                        </a>
                      ) : null}
                    </li>
                  );
                })}
                {safePortalUrl &&
                !candidate.source_references.some((s) => s.source_url === candidate.official_url) ? (
                  <li>
                    <a
                      href={safePortalUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline font-semibold text-[#075A92] hover:text-[#1B365D]"
                    >
                      {t("schemeCard.officialPortalLink")} ↗
                    </a>
                  </li>
                ) : null}
              </ul>
            ) : null}
          </div>
        </details>
      </div>

      {onSelectCandidate ? (
        <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 border-t border-[#CAD9E4]/70">
          <p className="font-sans text-xs text-[#475569] leading-snug">
            {t("schemeCard.preliminaryMatchNote")}
          </p>
          <Button
            variant={selected ? "dark" : isWorkflowReady ? "primary" : "outline"}
            size="sm"
            onClick={() => onSelectCandidate(candidate)}
            className="w-full sm:w-auto shrink-0"
          >
            {selected
              ? `✓ ${t("schemeCard.selectedForEligibility")}`
              : isWorkflowReady
              ? t("schemeCard.selectForEligibility")
              : t("schemeCard.pinCandidate")}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}
