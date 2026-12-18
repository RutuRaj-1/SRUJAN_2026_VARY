import { useTranslation } from "react-i18next";

import type { DiscoveryCandidateItem } from "../../types/discovery";
import type { SupportedLocale } from "../../types/enums";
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

  return (
    <Card
      variant="surface"
      padding="md"
      className={`flex flex-col justify-between gap-4 rounded-[12px] transition-all ${
        selected ? "border-2 border-[#075A92] bg-[#E3F2FD]/35 shadow-md ring-2 ring-[#94CAF0]/40" : ""
      }`}
    >
      <div className="space-y-3">
        {/* Badges row */}
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone={isWorkflowReady ? "active" : "prototype"} size="sm">
              {t(`schemeCard.coverage.${candidate.coverage_status}`)}
            </StatusBadge>
            <StatusBadge tone="neutral" size="sm">
              {t(`domains.${candidate.primary_domain_id}.shortLabel`)}
            </StatusBadge>
          </div>
          <span className="font-sans text-xs font-semibold px-2.5 py-0.5 rounded-[8px] bg-[#E3F2FD] border border-[#CAD9E4] text-[#1B365D]">
            {jurisdictionLabel}
          </span>
        </div>

        {/* Title & version */}
        <div className="space-y-1">
          <h3 className="font-sans text-lg sm:text-xl font-bold text-[#1B365D] leading-snug">
            {candidate.localized_title}
          </h3>
          {candidate.official_name !== candidate.localized_title ? (
            <p className="font-mono text-xs text-[#475569]">{candidate.official_name}</p>
          ) : null}
          <p className="font-mono text-xs text-[#475569]">
            {candidate.scheme_version_id} · {t("schemeCard.revisionLabel", { rev: candidate.revision })}
          </p>
        </div>

        {/* Benefit Summary */}
        <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-sans text-xs font-semibold text-[#475569]">
              {t("schemeCard.benefitHeading")}
            </span>
            {candidate.benefit_summary.amount_inr !== null &&
            candidate.benefit_summary.amount_inr !== undefined ? (
              <span className="font-mono text-sm font-bold px-2.5 py-0.5 rounded-[8px] bg-[#A8E6DB]/45 border border-[#0D6862]/25 text-[#0D6862]">
                ₹{candidate.benefit_summary.amount_inr.toLocaleString("en-IN")}
              </span>
            ) : null}
          </div>
          <p className="font-sans text-sm font-semibold text-[#1B365D] leading-relaxed">
            {benefitDesc}
          </p>
          <p className="font-sans text-sm text-[#475569] leading-relaxed">
            {candidate.localized_summary}
          </p>
        </div>

        {/* Matching Reasons */}
        <div className="space-y-1.5">
          <p className="font-sans text-xs font-semibold text-[#475569]">
            {t("schemeCard.matchReasonsHeading")}
          </p>
          <ul className="space-y-1 font-sans text-sm text-[#1B365D]">
            {candidate.match_reasons.map((reason) => (
              <li key={reason} className="flex items-start gap-2">
                <span aria-hidden="true" className="text-[#0D6862] font-bold">
                  ✓
                </span>
                <span>{reason}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Metadata chips */}
        <div className="flex flex-wrap gap-2 font-sans text-xs font-medium">
          <span className="px-2.5 py-1 rounded-[8px] bg-[#F5F9FC] border border-[#CAD9E4] text-[#1B365D]">
            {t("schemeCard.audienceLabel")}: {candidate.beneficiary_type}
          </span>
          <span className="px-2.5 py-1 rounded-[8px] bg-[#F5F9FC] border border-[#CAD9E4] text-[#1B365D]">
            {t("schemeCard.channelLabel")}: {candidate.application_channel}
          </span>
        </div>

        {/* Official Source References */}
        <div className="bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3 space-y-1.5">
          <p className="font-sans text-xs font-semibold text-[#1B365D]">
            {t("schemeCard.sourcesHeading")}
          </p>
          <ul className="space-y-1 text-xs">
            {candidate.source_references.map((src) => (
              <li
                key={src.source_version_id}
                className="flex flex-wrap items-center justify-between gap-2 font-sans"
              >
                <span className="font-medium text-[#1B365D]">
                  {src.publisher} ({src.source_version_id})
                </span>
                {src.source_url ? (
                  <a
                    href={src.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="underline font-semibold text-[#075A92] hover:text-[#1B365D]"
                  >
                    {t("schemeCard.officialSourceLink")} ↗
                  </a>
                ) : null}
              </li>
            ))}
            {candidate.official_url &&
            !candidate.source_references.some((s) => s.source_url === candidate.official_url) ? (
              <li className="font-sans">
                <a
                  href={candidate.official_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline font-semibold text-[#075A92] hover:text-[#1B365D]"
                >
                  {t("schemeCard.officialPortalLink")} ↗
                </a>
              </li>
            ) : null}
          </ul>
        </div>
      </div>

      {/* Footer disclaimer & selection action */}
      <div className="pt-3 border-t border-[#CAD9E4] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <p className="font-sans text-xs text-[#475569] leading-snug">
          {t("schemeCard.preliminaryMatchNote")}
        </p>
        {onSelectCandidate ? (
          <Button
            variant={selected ? "dark" : isWorkflowReady ? "primary" : "outline"}
            size="sm"
            onClick={() => onSelectCandidate(candidate)}
            className="shrink-0"
          >
            {selected
              ? `✓ ${t("schemeCard.selectedForEligibility")}`
              : isWorkflowReady
              ? t("schemeCard.selectForEligibility")
              : t("schemeCard.pinCandidate")}
          </Button>
        ) : null}
      </div>
    </Card>
  );
}
