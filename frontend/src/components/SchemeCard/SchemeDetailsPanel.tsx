import { useTranslation } from "react-i18next";

import type { SupportedLocale } from "../../types/enums";
import type { SchemeDetailsResponse } from "../../types/schemeDetails";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { EvidenceLink } from "../EvidenceLink/EvidenceLink";
import { SourceStatus } from "../SourceStatus/SourceStatus";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { StatusBadge } from "../ui/StatusBadge";

interface SchemeDetailsPanelProps {
  details: SchemeDetailsResponse;
  locale: SupportedLocale;
  autoPlayVoice?: boolean;
  isSelected?: boolean;
  selecting?: boolean;
  onSelect: () => void;
  onClose: () => void;
  onGoEligibility: () => void;
  onProceedApply: () => void;
}

export function SchemeDetailsPanel({
  details,
  locale,
  autoPlayVoice = false,
  isSelected = false,
  selecting = false,
  onSelect,
  onClose,
  onGoEligibility,
  onProceedApply,
}: SchemeDetailsPanelProps) {
  const { t } = useTranslation();

  const assessmentStatus = details.personalized_assessment?.overall_status ?? null;
  const canProceedApply =
    assessmentStatus === "PASS" && details.coverage_status === "WORKFLOW_READY";
  const needsClarification = assessmentStatus === "UNKNOWN";

  return (
    <Card
      variant="surface"
      padding="md"
      className="rounded-[16px] border border-[#94CAF0] shadow-md space-y-6"
    >
      {/* Header Controls & Badges */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 pb-4 border-b border-[#CAD9E4]">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="neutral" size="sm">
              {t("schemeDetails.sectionBadge")}
            </StatusBadge>
            <StatusBadge tone="neutral" size="sm">
              {t(`domains.${details.primary_domain_id}.shortLabel`)}
            </StatusBadge>
          </div>
          <h2 className="font-sans text-xl sm:text-2xl font-black text-[#1B365D] leading-snug">
            {details.localized_title}
          </h2>
          {details.official_name !== details.localized_title ? (
            <p className="font-mono text-xs text-[#475569]">{details.official_name}</p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button variant="outline" size="sm" onClick={onClose}>
            {t("shortlistScreen.closeDetailsBtn")}
          </Button>
          <Button
            variant={isSelected ? "dark" : "primary"}
            size="sm"
            isLoading={selecting}
            onClick={onSelect}
          >
            {isSelected
              ? `✓ ${t("shortlistScreen.selectedSchemeBadge")}`
              : t("shortlistScreen.selectSchemeBtn")}
          </Button>
        </div>
      </div>

      {/* Freshness & Version Provenance Component */}
      <SourceStatus
        schemeVersionId={details.scheme_version_id}
        revision={details.revision}
        coverageStatus={details.coverage_status}
        freshnessStatus={details.freshness_status}
        lastReviewedAt={details.last_reviewed_at}
        publishedAt={details.published_at}
        effectiveTo={details.effective_to}
      />

      {/* Spoken Scheme Explanation */}
      <div className="bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[12px] p-4 space-y-2">
        <p className="font-sans text-sm font-bold text-[#0D6862]">
          {t("schemeDetails.spokenExplanationHeading")}
        </p>
        <p className="font-sans text-sm sm:text-base text-[#1B365D]">{details.spoken_explanation}</p>
        <AudioPlayer
          text={details.spoken_explanation}
          locale={locale}
          autoPlay={autoPlayVoice}
        />
      </div>

      {/* 1. Overview, Objectives & Benefits */}
      <section className="space-y-2">
        <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D] border-b border-[#CAD9E4] pb-1.5">
          {t("schemeDetails.overviewHeading")}
        </h3>
        <p className="font-sans text-sm sm:text-base text-[#1B365D] leading-relaxed">
          {details.overview_summary}
        </p>
        <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[10px] p-3.5 flex flex-wrap items-center justify-between gap-2">
          <span className="font-sans text-xs sm:text-sm font-semibold text-[#1B365D]">
            {details.benefit_summary.benefit_type}
          </span>
          <span className="font-mono text-sm font-bold text-[#0D6862]">
            {details.availability.has_amount_inr &&
            details.benefit_summary.amount_inr !== null &&
            details.benefit_summary.amount_inr !== undefined
              ? `₹${details.benefit_summary.amount_inr.toLocaleString("en-IN")}`
              : details.benefit_summary.amount_description[locale] ||
                details.benefit_summary.amount_description["en-IN"] ||
                t("schemeDetails.unavailable")}
          </span>
        </div>
      </section>

      {/* 2. Eligibility Criteria & Exclusions */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-2">
          <h3 className="font-sans text-sm font-bold text-[#1B365D] border-b border-[#CAD9E4] pb-1.5">
            {t("schemeDetails.criteriaHeading")}
          </h3>
          {details.eligibility_overview ? (
            <p className="font-sans text-xs sm:text-sm text-[#1B365D]">
              {details.eligibility_overview}
            </p>
          ) : null}
          {details.criteria.length > 0 ? (
            <ul className="space-y-1.5 font-mono text-xs">
              {details.criteria.map((c) => (
                <li key={c.rule_id} className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[8px] p-2">
                  ✓ {c.expected_summary} ({c.reason_code})
                </li>
              ))}
            </ul>
          ) : (
            <p className="font-sans text-xs sm:text-sm text-[#475569]">
              {t("schemeDetails.noRulesStructured")}
            </p>
          )}
        </div>

        <div className="bg-white border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-2">
          <h3 className="font-sans text-sm font-bold text-[#B91C1C] border-b border-[#CAD9E4] pb-1.5">
            {t("schemeDetails.exclusionsHeading")}
          </h3>
          {details.exclusions.length > 0 ? (
            <ul className="space-y-1.5 font-mono text-xs text-[#B91C1C]">
              {details.exclusions.map((ex) => (
                <li key={ex.rule_id} className="bg-[#FEE2E2]/70 border border-[#B91C1C]/25 rounded-[8px] p-2">
                  × {ex.expected_summary} ({ex.reason_code})
                </li>
              ))}
            </ul>
          ) : (
            <p className="font-sans text-xs sm:text-sm text-[#475569]">
              {t("shortlistScreen.noItemsInList")}
            </p>
          )}
        </div>
      </section>

      {/* 3. Personalized Eligibility Assessment */}
      {details.personalized_assessment ? (
        <section className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-sans text-sm font-bold text-[#1B365D]">
              {t("schemeDetails.assessmentHeading")}
            </h3>
            <StatusBadge
              tone={
                details.personalized_assessment.overall_status === "PASS"
                  ? "active"
                  : details.personalized_assessment.overall_status === "FAIL"
                  ? "error"
                  : "prototype"
              }
              size="sm"
            >
              {t(
                `eligibilityScreen.status${details.personalized_assessment.overall_status}`
              )}
            </StatusBadge>
          </div>
          <div className="flex flex-wrap gap-2 font-sans text-xs font-medium">
            <span className="px-2.5 py-1 rounded-[8px] bg-white border border-[#CAD9E4]">
              {t("eligibilityScreen.satisfiedConditionsCount", {
                count: details.personalized_assessment.satisfied_conditions.length,
              })}
            </span>
            <span className="px-2.5 py-1 rounded-[8px] bg-white border border-[#CAD9E4]">
              {t("eligibilityScreen.missingFieldsCount", {
                count: details.personalized_assessment.missing_facts.length,
              })}
            </span>
            <span className="px-2.5 py-1 rounded-[8px] bg-white border border-[#CAD9E4]">
              {t("eligibilityScreen.failedConditionsCount", {
                count: details.personalized_assessment.failed_conditions.length,
              })}
            </span>
          </div>
        </section>
      ) : null}

      {/* 4. Conditional Document Requirements (Never Assumes Availability) */}
      <section className="space-y-3">
        <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D] border-b border-[#CAD9E4] pb-1.5">
          {t("schemeDetails.docsHeading")}
        </h3>

        {details.availability.has_document_requirements ? (
          <div className="space-y-3">
            {details.document_groups.map((grp) => {
              const appTone =
                grp.applicability === "applicable_confirmed" || grp.applicability === "required"
                  ? "active"
                  : grp.applicability === "conditional_unconfirmed"
                  ? "prototype"
                  : "neutral";
              return (
                <div
                  key={grp.group_id}
                  className="bg-white border border-[#CAD9E4] p-3 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-sans text-sm font-bold text-[#1B365D]">
                      {grp.title}
                    </span>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge tone={appTone} size="sm">
                        {t(`schemeDetails.applicability.${grp.applicability}`)}
                      </StatusBadge>
                      <span className="font-mono text-xs px-1.5 py-0.5 bg-[#F5F9FC] border border-[#CAD9E4]">
                        {t("schemeDetails.minRequiredLabel", { min: grp.min_required })}
                      </span>
                    </div>
                  </div>
                  {grp.condition_description ? (
                    <p className="font-mono text-xs text-[#475569]">
                      Condition: {grp.condition_description}
                    </p>
                  ) : null}
                  <ul className="space-y-1.5 text-xs">
                    {grp.members.map((mem) => (
                      <li
                        key={mem.document_type_id}
                        className="bg-[#F5F9FC] border border-[#CAD9E4] p-2 flex flex-wrap items-center justify-between gap-2"
                      >
                        <div>
                          <span className="font-sans font-semibold text-[#1B365D]">
                            {mem.label}
                          </span>
                          {mem.issuer ? (
                            <span className="block font-mono text-xs text-[#475569]">
                              {t("schemeDetails.issuerLabel")}: {mem.issuer}
                              {mem.validity_days
                                ? ` · ${t("schemeDetails.validityLabel", {
                                    days: mem.validity_days,
                                  })}`
                                : ""}
                            </span>
                          ) : null}
                        </div>
                        {mem.is_preferred ? (
                          <StatusBadge tone="active" size="sm">
                            {t("schemeDetails.preferredDocTag")}
                          </StatusBadge>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="font-mono text-xs text-[#475569] bg-[#F5F9FC] border border-[#CAD9E4] p-3">
            {t("schemeDetails.noDocsStructured")}
          </p>
        )}
      </section>

      {/* 5. Application Channels, Official Portals, Deadlines, Processing & Contact */}
      <section className="space-y-3">
        <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D] border-b border-[#CAD9E4] pb-1.5">
          {t("schemeDetails.channelsHeading")}
        </h3>

        <dl className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs sm:text-sm">
          <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-3">
            <dt className="font-mono text-xs font-bold uppercase text-[#475569]">
              {t("schemeDetails.authorityLabel")}
            </dt>
            <dd className="font-sans font-semibold text-[#1B365D] mt-0.5">
              {details.issuing_authority}
            </dd>
          </div>
          <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-3">
            <dt className="font-mono text-xs font-bold uppercase text-[#475569]">
              {t("schemeDetails.channelLabel")}
            </dt>
            <dd className="font-mono font-bold uppercase text-[#1B365D] mt-0.5">
              {details.application_channel}
            </dd>
          </div>
          <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-3">
            <dt className="font-mono text-xs font-bold uppercase text-[#475569]">
              {t("schemeDetails.deadlineLabel")}
            </dt>
            <dd className="font-mono font-medium text-[#1B365D] mt-0.5">
              {details.availability.has_application_deadline && details.application_deadline
                ? details.application_deadline
                : t("schemeDetails.unavailableOngoing")}
            </dd>
          </div>
          <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-3">
            <dt className="font-mono text-xs font-bold uppercase text-[#475569]">
              {t("schemeDetails.timelineLabel")}
            </dt>
            <dd className="font-sans text-[#1B365D] mt-0.5">
              {details.availability.has_processing_timeline && details.processing_timeline
                ? details.processing_timeline
                : t("schemeDetails.unavailable")}
            </dd>
          </div>
          <div className="bg-[#F5F9FC] border border-[#CAD9E4] p-3 md:col-span-2">
            <dt className="font-mono text-xs font-bold uppercase text-[#475569]">
              {t("schemeDetails.contactLabel")}
            </dt>
            <dd className="font-sans text-[#1B365D] mt-0.5">
              {details.availability.has_official_contact && details.official_contact_info
                ? details.official_contact_info
                : t("schemeDetails.unavailableCheckPortal")}
            </dd>
          </div>
        </dl>

        {details.portal_deep_links.length > 0 ? (
          <div className="space-y-1.5">
            <p className="font-mono text-xs font-bold uppercase text-[#1B365D]">
              {t("schemeDetails.deepLinksHeading")}
            </p>
            <ul className="flex flex-wrap gap-2">
              {details.portal_deep_links.map((linkUrl) => (
                <li key={linkUrl}>
                  <a
                    href={linkUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-block font-mono text-xs font-bold underline px-2.5 py-1 bg-white border border-[#CAD9E4] text-[#0D6862] hover:bg-[#0D6862] hover:text-white"
                  >
                    {linkUrl} ↗
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      {/* Important Official Notes */}
      {details.important_notes.length > 0 ? (
        <section className="bg-[#FFF4B5] border border-[#CAD9E4] p-3 space-y-1.5">
          <h3 className="font-mono text-xs font-black uppercase text-[#1B365D]">
            {t("schemeDetails.notesHeading")}
          </h3>
          <ul className="list-disc pl-5 space-y-1 font-sans text-xs sm:text-sm text-[#1B365D]">
            {details.important_notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </section>
      ) : null}

      {/* 6. Source References via Reusable EvidenceLink */}
      <section className="space-y-2">
        <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D]">
          {t("schemeDetails.sourcesHeading")}
        </h3>
        <div className="space-y-2">
          {details.source_references.map((src) => (
            <EvidenceLink
              key={src.source_version_id}
              sourceVersionId={src.source_version_id}
              publisher={src.publisher}
              documentTitle={src.document_title}
              evidenceLocator={src.evidence_locator}
              url={src.url}
              retrievedAt={src.retrieved_at}
              reviewedAt={src.reviewed_at}
              freshnessState={src.freshness_state}
            />
          ))}
        </div>
      </section>

      {/* Footer Actions inside Details View */}
      <div className="pt-4 border-t border-[#CAD9E4] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <p className="font-sans text-xs sm:text-sm text-[#475569]">ℹ {details.disclaimer}</p>
        <div className="flex flex-wrap gap-2 shrink-0">
          {needsClarification ? (
            <Button variant="primary" size="md" onClick={onGoEligibility}>
              {t("shortlistScreen.clarifyToApplyBtn")}
            </Button>
          ) : (
            <Button
              variant="primary"
              size="md"
              disabled={!canProceedApply}
              onClick={onProceedApply}
            >
              {t("shortlistScreen.proceedApplyBtn")}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
