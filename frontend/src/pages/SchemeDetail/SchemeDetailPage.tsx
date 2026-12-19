import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  fetchSchemeDetails,
  fetchSchemeShortlist,
  selectShortlistedScheme,
  ShortlistApiError,
} from "../../api/shortlist";
import { AudioPlayer } from "../../components/AudioPlayer/AudioPlayer";
import { SchemeDetailsPanel } from "../../components/SchemeCard/SchemeDetailsPanel";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useSession } from "../../state/SessionContext";
import type { DomainSlug, TriStateResult } from "../../types/enums";
import type { SchemeDetailsResponse } from "../../types/schemeDetails";
import type {
  SchemeShortlistResponse,
  SelectSchemeResponse,
  ShortlistedSchemeItem,
} from "../../types/shortlist";

type CategoryFilter = "ALL" | TriStateResult;

export function SchemeDetailPage() {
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
    refreshSession,
  } = useSession();

  const [shortlist, setShortlist] = useState<SchemeShortlistResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [selectingId, setSelectingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareLimitAlert, setCompareLimitAlert] = useState<boolean>(false);
  const [categoryFilter, setCategoryFilter] = useState<CategoryFilter>("ALL");
  const [domainFilter, setDomainFilter] = useState<"ALL" | DomainSlug>("ALL");
  const [selectionResult, setSelectionResult] = useState<SelectSchemeResponse | null>(
    null
  );
  const [inspectedSchemeId, setInspectedSchemeId] = useState<string | null>(null);
  const [schemeDetails, setSchemeDetails] = useState<SchemeDetailsResponse | null>(null);
  const [loadingDetails, setLoadingDetails] = useState<boolean>(false);

  const syncedStageRef = useRef<string | null>(null);

  useEffect(() => {
    if (!session || !guestToken) return;
    if (
      session.active_stage !== "scheme_detail" &&
      syncedStageRef.current !== session.id
    ) {
      syncedStageRef.current = session.id;
      void syncSessionPreferences({ activeStage: "scheme_detail" });
    }
  }, [guestToken, session, syncSessionPreferences]);

  const sessionId = session?.id ?? null;

  const loadShortlist = useCallback(async () => {
    if (!sessionId || !guestToken) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await fetchSchemeShortlist({
        sessionId,
        guestToken,
        locale,
      });
      setShortlist(data);
    } catch (err) {
      if (err instanceof ShortlistApiError) {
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
      setShortlist(null);
      setSchemeDetails(null);
      return;
    }
    void loadShortlist();
  }, [guestToken, initializing, loadShortlist, sessionId]);

  const handleOpenDetails = useCallback((schemeId: string) => {
    setInspectedSchemeId(schemeId);
  }, []);

  // Fetch & re-localize details panel with cancellation so closing never resurrects stale responses
  useEffect(() => {
    if (!inspectedSchemeId || !sessionId || !guestToken) {
      return;
    }
    let active = true;
    setLoadingDetails(true);
    setErrorMsg(null);
    void fetchSchemeDetails({
      sessionId,
      guestToken,
      schemeId: inspectedSchemeId,
      locale,
    })
      .then((detail) => {
        if (active) {
          setSchemeDetails(detail);
        }
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof ShortlistApiError) {
          setErrorMsg(err.message);
        } else {
          setErrorMsg(t("session.errors.unavailable"));
        }
      })
      .finally(() => {
        if (active) {
          setLoadingDetails(false);
        }
      });
    return () => {
      active = false;
    };
  }, [guestToken, inspectedSchemeId, locale, sessionId, t]);

  const allItems = useMemo<ShortlistedSchemeItem[]>(() => {
    if (!shortlist) return [];
    return [
      ...shortlist.eligible,
      ...shortlist.potentially_eligible,
      ...shortlist.unmet,
    ];
  }, [shortlist]);

  const availableDomains = useMemo<DomainSlug[]>(() => {
    return Array.from(new Set(allItems.map((i) => i.primary_domain_id)));
  }, [allItems]);

  const compareItems = useMemo<ShortlistedSchemeItem[]>(() => {
    return compareIds
      .map((id) => allItems.find((item) => item.scheme_id === id))
      .filter((x): x is ShortlistedSchemeItem => x !== undefined);
  }, [allItems, compareIds]);

  const activeSelectedId =
    selectionResult?.selected_scheme_id ??
    shortlist?.selected_scheme_id ??
    session?.selected_scheme_id ??
    null;

  const selectedSchemeItem = useMemo<ShortlistedSchemeItem | null>(() => {
    if (!activeSelectedId) return null;
    return allItems.find((i) => i.scheme_id === activeSelectedId) ?? null;
  }, [activeSelectedId, allItems]);

  const handleToggleCompare = (schemeId: string) => {
    setCompareLimitAlert(false);
    setCompareIds((prev) => {
      if (prev.includes(schemeId)) {
        return prev.filter((id) => id !== schemeId);
      }
      if (prev.length >= 3) {
        setCompareLimitAlert(true);
        return prev;
      }
      return [...prev, schemeId];
    });
  };

  const handleSelectScheme = async (item: ShortlistedSchemeItem) => {
    if (!session || !guestToken) return;
    setSelectingId(item.scheme_id);
    setErrorMsg(null);
    try {
      const res = await selectShortlistedScheme({
        sessionId: session.id,
        guestToken,
        schemeId: item.scheme_id,
        schemeVersionId: item.scheme_version_id,
      });
      setSelectionResult(res);
      await refreshSession();
    } catch (err) {
      if (err instanceof ShortlistApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setSelectingId(null);
    }
  };

  const handleGoToEligibility = async () => {
    if (session && guestToken) {
      await syncSessionPreferences({ activeStage: "eligibility" });
    }
    navigate("/eligibility");
  };

  const handleProceedToApply = async (explicitSchemeId?: string) => {
    const targetItem = explicitSchemeId
      ? allItems.find((i) => i.scheme_id === explicitSchemeId) ?? selectedSchemeItem
      : selectedSchemeItem;
    if (!targetItem) return;
    if (
      targetItem.overall_status === "PASS" &&
      targetItem.coverage_status === "WORKFLOW_READY"
    ) {
      if (session && guestToken) {
        await syncSessionPreferences({
          activeStage: "application_guide",
          selectedSchemeId: targetItem.scheme_id,
          selectedSchemeVersionId: targetItem.scheme_version_id,
        });
      }
      navigate("/apply");
      return;
    }
    await handleGoToEligibility();
  };

  const handleQuickStartGuest = async () => {
    await startSession({
      locale,
      voiceOutputEnabled: false,
      consentAccepted: true,
      initialStage: "scheme_detail",
    });
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  const filterByDomain = (items: ShortlistedSchemeItem[]) =>
    domainFilter === "ALL"
      ? items
      : items.filter((i) => i.primary_domain_id === domainFilter);

  const visibleGroups: Array<{
    status: TriStateResult;
    title: string;
    items: ShortlistedSchemeItem[];
  }> = [];

  if (shortlist) {
    if (categoryFilter === "ALL" || categoryFilter === "PASS") {
      visibleGroups.push({
        status: "PASS",
        title: t("shortlistScreen.groupHeadingPASS"),
        items: filterByDomain(shortlist.eligible),
      });
    }
    if (categoryFilter === "ALL" || categoryFilter === "UNKNOWN") {
      visibleGroups.push({
        status: "UNKNOWN",
        title: t("shortlistScreen.groupHeadingUNKNOWN"),
        items: filterByDomain(shortlist.potentially_eligible),
      });
    }
    if (categoryFilter === "ALL" || categoryFilter === "FAIL") {
      visibleGroups.push({
        status: "FAIL",
        title: t("shortlistScreen.groupHeadingFAIL"),
        items: filterByDomain(shortlist.unmet),
      });
    }
  }

  const selectedIsUnresolved = Boolean(
    selectedSchemeItem && selectedSchemeItem.overall_status === "UNKNOWN"
  );
  const selectedIsUnmet = Boolean(
    selectedSchemeItem && selectedSchemeItem.overall_status === "FAIL"
  );

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.scheme_detail.nav")]}
        badge={t("shortlistScreen.badge")}
        title={t("nav.stages.scheme_detail.title")}
        description={t("nav.stages.scheme_detail.description")}
        action={
          <StatusBadge tone={shortlist?.counts.eligible ? "active" : "prototype"} size="md">
            {shortlist
              ? t("shortlistScreen.tabAll", { count: shortlist.counts.total })
              : `${t("nav.stages.scheme_detail.code")} // ${t("common.active")}`}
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
            {t("shortlistScreen.sessionRequiredNotice")}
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
          onRetry={() => void loadShortlist()}
          retryLabel={t("common.retry")}
        />
      ) : null}

      {loading && !shortlist ? <LoadingState label={t("common.loading")} /> : null}

      {loadingDetails ? (
        <LoadingState label={t("schemeDetails.loadingDetails")} />
      ) : null}

      {schemeDetails ? (
        <SchemeDetailsPanel
          details={schemeDetails}
          locale={locale}
          autoPlayVoice={Boolean(session?.voice_output_enabled)}
          isSelected={activeSelectedId === schemeDetails.scheme_id}
          selecting={selectingId === schemeDetails.scheme_id}
          onClose={() => {
            setInspectedSchemeId(null);
            setSchemeDetails(null);
          }}
          onSelect={() => {
            const matchedItem = allItems.find(
              (i) => i.scheme_id === schemeDetails.scheme_id
            );
            if (matchedItem) {
              void handleSelectScheme(matchedItem);
            }
          }}
          onGoEligibility={() => void handleGoToEligibility()}
          onProceedApply={() => void handleProceedToApply(schemeDetails.scheme_id)}
        />
      ) : null}

      {shortlist && shortlist.counts.total === 0 ? (
        <Card variant="cream" padding="lg" className="rounded-[12px] space-y-4">
          <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
            {t("shortlistScreen.emptyTitle")}
          </h2>
          <p className="font-sans text-sm sm:text-base text-[#1B365D]">
            {t("shortlistScreen.emptyBody")}
          </p>
          <div className="flex flex-wrap gap-3">
            <Button variant="primary" size="md" onClick={() => navigate("/need")}>
              {t("shortlistScreen.goToNeedBtn")}
            </Button>
            <Button
              variant="outline"
              size="md"
              onClick={() => void handleGoToEligibility()}
            >
              {t("shortlistScreen.goToEligibilityBtn")}
            </Button>
          </div>
        </Card>
      ) : null}

      {shortlist && shortlist.counts.total > 0 ? (
        <>
          {/* Stale evaluation refresh notice */}
          {shortlist.refreshed_due_to_stale ? (
            <div
              role="status"
              className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] p-3.5 shadow-sm font-sans text-sm font-medium text-[#1B365D]"
            >
              ℹ {t("shortlistScreen.refreshedBanner")}
            </div>
          ) : null}

          {/* Localized Spoken Shortlist Summary */}
          <Card variant="cream" padding="md" className="rounded-[12px] space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-sans text-sm font-bold text-[#1B365D]">
                {t("shortlistScreen.voiceSummaryHeading")}
              </p>
              <Button
                variant="outline"
                size="sm"
                isLoading={loading}
                onClick={() => void loadShortlist()}
              >
                ↻ {t("shortlistScreen.refreshShortlistBtn")}
              </Button>
            </div>
            <p className="font-sans text-sm sm:text-base text-[#1B365D]">
              {shortlist.voice_summary_text}
            </p>
            <AudioPlayer
              text={shortlist.voice_summary_text}
              locale={locale}
              autoPlay={Boolean(session?.voice_output_enabled)}
            />
          </Card>

          {/* Filter Bar: Category Tabs + Domain Filter */}
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 bg-white border border-[#CAD9E4] p-3 shadow-sm">
            <div
              role="tablist"
              aria-label={t("shortlistScreen.groupTabsLabel")}
              className="flex flex-wrap gap-2"
            >
              {(
                [
                  {
                    key: "ALL",
                    label: t("shortlistScreen.tabAll", { count: shortlist.counts.total }),
                  },
                  {
                    key: "PASS",
                    label: t("shortlistScreen.tabPASS", {
                      count: shortlist.counts.eligible,
                    }),
                  },
                  {
                    key: "UNKNOWN",
                    label: t("shortlistScreen.tabUNKNOWN", {
                      count: shortlist.counts.potentially_eligible,
                    }),
                  },
                  {
                    key: "FAIL",
                    label: t("shortlistScreen.tabFAIL", {
                      count: shortlist.counts.unmet,
                    }),
                  },
                ] as Array<{ key: CategoryFilter; label: string }>
              ).map((tab) => (
                <Button
                  key={tab.key}
                  size="sm"
                  role="tab"
                  aria-selected={categoryFilter === tab.key}
                  variant={categoryFilter === tab.key ? "dark" : "outline"}
                  onClick={() => setCategoryFilter(tab.key)}
                >
                  {tab.label}
                </Button>
              ))}
            </div>

            {availableDomains.length > 1 ? (
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-sans text-xs sm:text-sm font-medium text-[#475569]">
                  {t("shortlistScreen.domainFilterLabel")}:
                </span>
                <Button
                  size="sm"
                  variant={domainFilter === "ALL" ? "primary" : "outline"}
                  onClick={() => setDomainFilter("ALL")}
                >
                  {t("shortlistScreen.domainAll")}
                </Button>
                {availableDomains.map((dom) => (
                  <Button
                    key={dom}
                    size="sm"
                    variant={domainFilter === dom ? "primary" : "outline"}
                    onClick={() => setDomainFilter(dom)}
                  >
                    {t(`domains.${dom}.shortLabel`)}
                  </Button>
                ))}
              </div>
            ) : null}
          </div>

          {compareLimitAlert ? (
            <ErrorBanner
              message={t("shortlistScreen.compareLimitError")}
              onDismiss={() => setCompareLimitAlert(false)}
              dismissLabel={t("common.close")}
            />
          ) : null}

          {/* Side-by-Side Comparison Matrix (Up to 3 Schemes) */}
          {compareItems.length > 0 ? (
            <Card variant="surface" padding="md" className="rounded-[16px] border border-[#94CAF0] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
                <h2 className="font-sans text-sm sm:text-base font-bold text-[#1B365D]">
                  {t("shortlistScreen.compareHeading", { count: compareItems.length })}
                </h2>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setCompareIds([]);
                    setCompareLimitAlert(false);
                  }}
                >
                  {t("shortlistScreen.compareClear")}
                </Button>
              </div>

              {/* Stacked Mobile Cards (< md) */}
              <div className="md:hidden space-y-3">
                {compareItems.map((ci) => (
                  <div
                    key={ci.scheme_id}
                    className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-sans text-sm font-bold text-[#1B365D] wrap-anywhere">
                        {ci.localized_title}
                      </h3>
                      <StatusBadge
                        tone={
                          ci.overall_status === "PASS"
                            ? "active"
                            : ci.overall_status === "FAIL"
                            ? "error"
                            : "prototype"
                        }
                        size="sm"
                      >
                        {t(`eligibilityScreen.status${ci.overall_status}`)}
                      </StatusBadge>
                    </div>
                    <p className="font-sans text-xs text-[#1B365D]">
                      <strong>{t("shortlistScreen.compareBenefit")}:</strong>{" "}
                      {ci.benefit_summary.amount_inr
                        ? `₹${ci.benefit_summary.amount_inr.toLocaleString("en-IN")} · `
                        : ""}
                      {ci.benefit_summary.amount_description[locale] ||
                        ci.benefit_summary.amount_description["en-IN"] ||
                        ci.benefit_summary.benefit_type}
                    </p>
                    <p className="font-sans text-xs text-[#475569]">
                      <strong>{t("shortlistScreen.compareChannel")}:</strong> {ci.application_channel} ·{" "}
                      {ci.jurisdiction.level === "central"
                        ? t("schemeCard.jurisdictionCentral")
                        : ci.jurisdiction.state_codes.join(", ")}
                    </p>
                  </div>
                ))}
              </div>

              {/* Wide Comparison Table (md+) */}
              <div className="hidden md:block overflow-x-auto min-w-0">
                <table className="w-full border-collapse text-left text-xs sm:text-sm">
                  <thead>
                    <tr className="bg-[#F5F9FC] border border-[#CAD9E4]">
                      <th className="p-2.5 border-r border-[#CAD9E4] font-sans font-semibold text-[#475569]">
                        {t("shortlistScreen.compareFieldAttr")}
                      </th>
                      {compareItems.map((ci) => (
                        <th
                          key={ci.scheme_id}
                          className="p-2.5 border-r border-[#CAD9E4] font-sans font-bold min-w-[180px]"
                        >
                          {ci.localized_title}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="border border-[#CAD9E4]">
                      <th className="p-2.5 border-r border-[#CAD9E4] font-sans font-semibold bg-[#F5F9FC]">
                        {t("shortlistScreen.compareEligibility")}
                      </th>
                      {compareItems.map((ci) => (
                        <td key={ci.scheme_id} className="p-2.5 border-r border-[#CAD9E4]">
                          <StatusBadge
                            tone={
                              ci.overall_status === "PASS"
                                ? "active"
                                : ci.overall_status === "FAIL"
                                ? "error"
                                : "prototype"
                            }
                            size="sm"
                          >
                            {t(`eligibilityScreen.status${ci.overall_status}`)}
                          </StatusBadge>
                        </td>
                      ))}
                    </tr>
                    <tr className="border border-[#CAD9E4]">
                      <th className="p-2.5 border-r border-[#CAD9E4] font-sans font-semibold bg-[#F5F9FC]">
                        {t("shortlistScreen.compareBenefit")}
                      </th>
                      {compareItems.map((ci) => (
                        <td key={ci.scheme_id} className="p-2.5 border-r border-[#CAD9E4] font-sans">
                          {ci.benefit_summary.amount_inr !== null &&
                          ci.benefit_summary.amount_inr !== undefined ? (
                            <span className="font-sans font-bold text-[#0D6862] block">
                              ₹{ci.benefit_summary.amount_inr.toLocaleString("en-IN")}
                            </span>
                          ) : null}
                          <span>
                            {ci.benefit_summary.amount_description[locale] ||
                              ci.benefit_summary.amount_description["en-IN"] ||
                              ci.benefit_summary.benefit_type}
                          </span>
                        </td>
                      ))}
                    </tr>
                    <tr className="border border-[#CAD9E4]">
                      <th className="p-2.5 border-r border-[#CAD9E4] font-sans font-semibold bg-[#F5F9FC]">
                        {t("shortlistScreen.compareJurisdiction")}
                      </th>
                      {compareItems.map((ci) => (
                        <td key={ci.scheme_id} className="p-2.5 border-r border-[#CAD9E4] font-sans">
                          {ci.jurisdiction.level === "central"
                            ? t("schemeCard.jurisdictionCentral")
                            : ci.jurisdiction.state_codes.join(", ")}
                        </td>
                      ))}
                    </tr>
                    <tr className="border border-[#CAD9E4]">
                      <th className="p-2.5 border-r border-[#CAD9E4] font-sans font-semibold bg-[#F5F9FC]">
                        {t("shortlistScreen.compareChannel")}
                      </th>
                      {compareItems.map((ci) => (
                        <td key={ci.scheme_id} className="p-2.5 border-r border-[#CAD9E4] font-sans">
                          {ci.application_channel}
                        </td>
                      ))}
                    </tr>
                    <tr className="border border-[#CAD9E4]">
                      <th className="p-2.5 border-r border-[#CAD9E4] font-sans font-semibold bg-[#F5F9FC]">
                        {t("shortlistScreen.compareDocs")}
                      </th>
                      {compareItems.map((ci) => (
                        <td key={ci.scheme_id} className="p-2.5 border-r border-[#CAD9E4]">
                          {ci.document_requirements.length > 0 ? (
                            <ul className="space-y-1 list-disc pl-4">
                              {ci.document_requirements.map((dg) => (
                                <li key={dg.group_id}>
                                  <span className="font-bold">{dg.title}:</span>{" "}
                                  {dg.document_labels.join(" / ")}
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <span className="font-sans text-xs text-[#475569]">
                              {t("shortlistScreen.noDocGroupsPublished")}
                            </span>
                          )}
                        </td>
                      ))}
                    </tr>
                  </tbody>
                </table>
              </div>
            </Card>
          ) : null}

          {/* Categorized Scheme Groups */}
          <div className="space-y-8">
            {visibleGroups.map((grp) => {
              const badgeTone =
                grp.status === "PASS"
                  ? "active"
                  : grp.status === "FAIL"
                  ? "error"
                  : "prototype";
              return (
                <section key={grp.status} className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#CAD9E4]">
                    <h2 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
                      {grp.title}
                    </h2>
                    <StatusBadge tone={badgeTone} size="sm">
                      {grp.items.length}
                    </StatusBadge>
                  </div>

                  {grp.items.length === 0 ? (
                    <p className="font-sans text-sm text-[#475569] bg-[#F5F9FC] border border-dashed border-[#CAD9E4] rounded-[12px] p-4">
                      {t("shortlistScreen.noItemsInList")}
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
                      {grp.items.map((item) => {
                        const isSelected = activeSelectedId === item.scheme_id;
                        const isComparing = compareIds.includes(item.scheme_id);

                        return (
                          <Card
                            key={item.scheme_version_id}
                            variant="surface"
                            padding="md"
                            className={`rounded-[14px] flex flex-col justify-between gap-3.5 ${
                              isSelected
                                ? "border-[#075A92] bg-[#E3F2FD]/45 ring-2 ring-[#94CAF0]/40"
                                : ""
                            }`}
                          >
                            <div className="space-y-3 min-w-0">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <StatusBadge tone={badgeTone} size="sm">
                                    {t(`eligibilityScreen.status${item.overall_status}`)}
                                  </StatusBadge>
                                  <span className="px-2.5 py-1 rounded-[10px] bg-[#F5F9FC] border border-[#CAD9E4] text-xs font-medium text-[#475569]">
                                    {item.jurisdiction.level === "central"
                                      ? t("schemeCard.jurisdictionCentral")
                                      : item.jurisdiction.state_codes.join(", ")}
                                  </span>
                                </div>
                                {item.benefit_summary.amount_inr !== null &&
                                item.benefit_summary.amount_inr !== undefined ? (
                                  <span className="font-sans text-sm font-bold px-2.5 py-1 rounded-[10px] bg-[#F2FAF8] border border-[#0D6862]/25 text-[#0D6862]">
                                    ₹{item.benefit_summary.amount_inr.toLocaleString("en-IN")}
                                  </span>
                                ) : null}
                              </div>

                              <h3 className="font-sans text-base sm:text-lg font-bold text-[#1B365D] leading-snug wrap-anywhere">
                                {item.localized_title}
                              </h3>

                              <p className="font-sans text-sm text-[#1B365D] leading-relaxed">
                                {item.localized_summary}
                              </p>

                              {/* Expandable Conditions, Document Requirements & Official Sources */}
                              <details className="group rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] px-3.5 py-2.5">
                                <summary className="cursor-pointer list-none flex items-center justify-between gap-2 font-sans text-xs sm:text-sm font-semibold text-[#075A92] min-h-[36px]">
                                  <span>{t("civicUi.moreSchemeDetails")}</span>
                                  <span aria-hidden="true" className="text-xs transition-transform group-open:rotate-180">
                                    ▾
                                  </span>
                                </summary>

                                <div className="pt-3 mt-2 border-t border-[#CAD9E4] space-y-3 text-xs font-sans">
                                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5 space-y-1">
                                      <p className="font-bold text-[#0D6862]">
                                        {t("shortlistScreen.satisfiedHeading")} ({item.satisfied_conditions.length})
                                      </p>
                                      <ul className="space-y-0.5 text-[#1B365D]">
                                        {item.satisfied_conditions.slice(0, 4).map((c) => (
                                          <li key={`${c.rule_id}_${c.field_key}`}>✓ {c.reason_code}</li>
                                        ))}
                                      </ul>
                                    </div>
                                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5 space-y-1">
                                      <p className="font-bold text-[#785300]">
                                        {t("shortlistScreen.missingHeading")} ({item.missing_facts.length})
                                      </p>
                                      <ul className="space-y-0.5 text-[#1B365D]">
                                        {item.missing_facts.slice(0, 4).map((m) => (
                                          <li key={m.field_key}>? {m.field_key}</li>
                                        ))}
                                      </ul>
                                    </div>
                                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5 space-y-1">
                                      <p className="font-bold text-[#B91C1C]">
                                        {t("shortlistScreen.unmetHeading")} ({item.failed_conditions.length})
                                      </p>
                                      <ul className="space-y-0.5 text-[#B91C1C]">
                                        {item.failed_conditions.slice(0, 4).map((f) => (
                                          <li key={`${f.rule_id}_${f.field_key}`}>× {f.reason_code}</li>
                                        ))}
                                      </ul>
                                    </div>
                                  </div>

                                  {item.document_requirements.length > 0 ? (
                                    <div className="bg-white border border-[#CAD9E4] rounded-[10px] p-2.5 space-y-1">
                                      <p className="font-semibold text-[#475569]">
                                        {t("shortlistScreen.docsSummaryHeading")}
                                      </p>
                                      <ul className="space-y-1 text-[#1B365D]">
                                        {item.document_requirements.map((dg) => (
                                          <li key={dg.group_id}>
                                            ✓ {dg.title}: {dg.document_labels.join(" / ")}
                                          </li>
                                        ))}
                                      </ul>
                                    </div>
                                  ) : null}

                                  {item.source_references.length > 0 ? (
                                    <ul className="space-y-1">
                                      {item.source_references.map((src) => (
                                        <li
                                          key={src.source_version_id}
                                          className="flex flex-wrap items-center justify-between gap-2"
                                        >
                                          <span className="font-medium text-[#475569]">
                                            {src.publisher}
                                          </span>
                                          {src.source_url ? (
                                            <a
                                              href={src.source_url}
                                              target="_blank"
                                              rel="noopener noreferrer"
                                              className="font-semibold underline text-[#075A92] hover:text-[#1B365D]"
                                            >
                                              {t("schemeCard.officialSourceLink")} ↗
                                            </a>
                                          ) : null}
                                        </li>
                                      ))}
                                    </ul>
                                  ) : null}
                                </div>
                              </details>
                            </div>

                            {/* Card Footer Actions */}
                            <div className="pt-2.5 border-t border-[#CAD9E4] flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap gap-2">
                                <Button
                                  size="sm"
                                  variant={isComparing ? "dark" : "outline"}
                                  onClick={() => handleToggleCompare(item.scheme_id)}
                                >
                                  {isComparing
                                    ? t("shortlistScreen.compareRemove")
                                    : t("shortlistScreen.compareAdd")}
                                </Button>
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  onClick={() => void handleOpenDetails(item.scheme_id)}
                                >
                                  {t("shortlistScreen.viewDetailsBtn")}
                                </Button>
                              </div>

                              <Button
                                size="sm"
                                variant={isSelected ? "dark" : "primary"}
                                isLoading={selectingId === item.scheme_id}
                                onClick={() => void handleSelectScheme(item)}
                              >
                                {isSelected
                                  ? `✓ ${t("shortlistScreen.selectedSchemeBadge")}`
                                  : t("shortlistScreen.selectSchemeBtn")}
                              </Button>
                            </div>
                          </Card>
                        );
                      })}
                    </div>
                  )}
                </section>
              );
            })}
          </div>

          {/* Selection Feedback & Safe Stage Progression */}
          {selectionResult ? (
            <Card variant="cream" padding="md" className="border border-[#CAD9E4] space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge
                  tone={
                    selectionResult.can_proceed_to_apply
                      ? "active"
                      : selectionResult.requires_eligibility_clarification
                      ? "prototype"
                      : "error"
                  }
                  size="sm"
                >
                  {selectionResult.selected_scheme_id}
                </StatusBadge>
              </div>
              <p className="font-sans text-sm sm:text-base font-medium text-[#1B365D]">
                {selectionResult.message}
              </p>
            </Card>
          ) : null}

          <p className="font-sans text-xs sm:text-sm text-[#475569] bg-[#E3F2FD]/65 border border-[#CAD9E4] rounded-[12px] p-3">
            ℹ {shortlist.disclaimer}
          </p>
        </>
      ) : null}

      {/* Navigation & Progression Bar */}
      <Card
        variant="surface"
        padding="md"
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div className="flex flex-wrap items-center gap-3">
          <Button
            variant="outline"
            size="md"
            onClick={() => void handleGoToEligibility()}
          >
            {t("shortlistScreen.backToEligibility")}
          </Button>
          {selectedIsUnmet ? (
            <p className="font-sans text-xs sm:text-sm text-[#991B1B]">
              {t("shortlistScreen.cannotApplyUnmetHint")}
            </p>
          ) : null}
        </div>

        <Button
          variant="primary"
          size="lg"
          disabled={!selectedSchemeItem || selectedIsUnmet || syncing}
          isLoading={syncing}
          onClick={() => void handleProceedToApply()}
        >
          {selectedIsUnresolved
            ? t("shortlistScreen.clarifyToApplyBtn")
            : t("shortlistScreen.proceedApplyBtn")}
        </Button>
      </Card>
    </div>
  );
}
