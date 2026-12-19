import { lazy, Suspense, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  persistLocalePreference,
  readStoredLocale,
  type SupportedLocale,
} from "../../i18n";
import { getStageByKey, getStageByPath, isStageUnlocked, JOURNEY_STAGES } from "../../state/routes";
import { usePwa } from "../../state/PwaContext";
import { useSession } from "../../state/SessionContext";
import type { DomainSlug } from "../../types/enums";
import { LanguageSelectionModal } from "../LanguageSelectionModal/LanguageSelectionModal";
import { PwaInstallGuide } from "../pwa/PwaInstallGuide";
import { PwaStatusBar } from "../pwa/PwaStatusBar";
import { Button } from "../ui/Button";
import { GlobeIcon } from "../ui/CivicIcons";
import { DisclaimerBanner } from "../ui/DisclaimerBanner";
import { ErrorBanner } from "../ui/ErrorBanner";
import { ProgressIndicator } from "../ui/ProgressIndicator";
import { HowItWorksModal } from "./HowItWorksModal";

const LazyStageAssistantPanel = lazy(() =>
  import("../ConversationPanel/StageAssistantPanel").then((m) => ({
    default: m.StageAssistantPanel,
  }))
);

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  const { t } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const pwa = usePwa();

  const {
    session,
    locale,
    initializing,
    syncing,
    health,
    healthError,
    sessionError,
    localePreservedNotice,
    refreshHealth,
    changeLocale,
    clearSession,
    dismissNotices,
  } = useSession();

  const [languageModalOpen, setLanguageModalOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [howItWorksOpen, setHowItWorksOpen] = useState(false);
  const [stepsExpanded, setStepsExpanded] = useState(false);

  const firstVisitCheckedRef = useRef(false);
  const menuDrawerRef = useRef<HTMLDivElement | null>(null);
  const menuTitleId = useId();

  useEffect(() => {
    if (initializing || firstVisitCheckedRef.current) {
      return;
    }
    firstVisitCheckedRef.current = true;
    if (!session && readStoredLocale() === null) {
      setLanguageModalOpen(true);
    }
  }, [initializing, session]);

  useEffect(() => {
    setStepsExpanded(false);
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!menuOpen) return;
    const raf = window.requestAnimationFrame(() => {
      menuDrawerRef.current?.querySelector<HTMLElement>("button, a")?.focus();
    });
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [menuOpen]);

  const activeRoute = getStageByPath(location.pathname);
  const isHomeNeedRoute = location.pathname === "/" || location.pathname === "/need";

  // Wider container strictly for multi-column comparison / details stages; calm 800px reading lane on /
  const containerWidthClass = isHomeNeedRoute ? "max-w-[800px]" : "max-w-[960px]";

  const handleLocaleSwitch = (nextLocale: SupportedLocale) => {
    void changeLocale(nextLocale);
  };

  const handleCloseLanguageModal = () => {
    if (readStoredLocale() === null) {
      persistLocalePreference(locale);
    }
    setLanguageModalOpen(false);
  };

  const handleResetSession = async () => {
    setMenuOpen(false);
    await clearSession();
    navigate("/");
  };

  const handleTryExampleFromGuide = (domain: DomainSlug) => {
    navigate(`/?example=${encodeURIComponent(domain)}`);
  };

  const showMachineTranslationDisclosure =
    locale === "bn-IN" || locale === "te-IN" || locale === "ta-IN" || locale === "gu-IN";

  // Surface connectivity alert ONLY when actionable (backend/Firestore unreachable or error)
  const fsState = health?.dependencies.firestore_state;
  const showConnectivityAlert = Boolean(
    healthError || fsState === "unavailable" || fsState === "unconfigured"
  );

  const sessionStageLabel = session
    ? t(`nav.stages.${getStageByKey(session.active_stage).i18nKey}.nav`)
    : null;

  return (
    <div className="app-shell-viewport flex flex-col bg-white text-[#1B365D]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-[#075A92] focus:text-white focus:px-4 focus:py-2 focus:rounded-[12px] focus:font-sans focus:text-sm focus:font-semibold"
      >
        {t("common.skipToMain")}
      </a>

      {/* Compact Single-Row Sticky Header */}
      <header
        aria-label={t("nav.headerLabel")}
        className="sticky top-0 z-40 border-b border-[#CAD9E4] bg-white shadow-[0_1px_4px_rgba(27,54,93,0.06)] pt-[env(safe-area-inset-top)]"
      >
        <div className="max-w-5xl mx-auto px-3 sm:px-6 h-14 flex items-center justify-between gap-2">
          <Link
            to="/"
            className="flex items-center gap-2.5 min-w-0 rounded-[12px] py-1 pr-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#075A92]"
          >
            <div
              className="w-9 h-9 rounded-[10px] bg-[#075A92] text-white flex items-center justify-center font-sans font-bold text-sm shrink-0"
              aria-hidden="true"
            >
              JS
            </div>
            <span className="font-sans text-base sm:text-lg font-bold tracking-tight text-[#1B365D] truncate">
              {t("app.name")}
            </span>
          </Link>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setLanguageModalOpen(true)}
              aria-label={t("languageModal.reopenAriaLabel")}
              className="min-h-[44px] px-2.5 sm:px-3 py-2 rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] hover:bg-[#E3F2FD] text-[#1B365D] font-sans text-xs sm:text-sm font-semibold inline-flex items-center gap-1.5 min-w-0 transition-colors"
            >
              <GlobeIcon className="w-4 h-4 text-[#075A92] shrink-0" />
              <span className="max-w-[72px] sm:max-w-none truncate">{t(`locales.${locale}`)}</span>
            </button>

            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              aria-expanded={menuOpen}
              aria-label={t("nav.openMenu")}
              className="min-h-[44px] px-3 py-2 rounded-[12px] border border-[#CAD9E4] bg-white hover:bg-[#F5F9FC] text-[#1B365D] font-sans text-xs sm:text-sm font-semibold inline-flex items-center gap-1.5 shrink-0 transition-colors"
            >
              <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                <path strokeLinecap="round" d="M4 7h16M4 12h16M4 17h16" />
              </svg>
              <span className="hidden sm:inline">{t("civicUi.menuShort")}</span>
            </button>
          </div>
        </div>
      </header>

      {/* Slim Compact Current Step Bar + Expandable Journey Navigation */}
      <div className={`${containerWidthClass} w-full mx-auto px-3 sm:px-6 pt-3`}>
        <nav
          aria-label={t("nav.journeyGroup")}
          className="rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] px-3.5 py-2.5 space-y-2"
        >
          <div className="flex items-center justify-between gap-2 min-w-0">
            <div className="min-w-0 flex items-center gap-2 flex-wrap">
              <span className="font-sans text-xs font-bold text-[#0D6862] whitespace-nowrap">
                {t("nav.stageCounter", { current: activeRoute.index + 1, total: JOURNEY_STAGES.length })}
              </span>
              <span aria-hidden="true" className="text-[#CAD9E4]">·</span>
              <span className="font-sans text-sm font-semibold text-[#1B365D] truncate">
                {t(`nav.stages.${activeRoute.i18nKey}.nav`)}
              </span>
            </div>

            <button
              type="button"
              onClick={() => setStepsExpanded((prev) => !prev)}
              aria-expanded={stepsExpanded}
              className="min-h-[44px] px-2.5 -my-1.5 rounded-[10px] font-sans text-xs sm:text-sm font-semibold text-[#075A92] hover:bg-[#E3F2FD] inline-flex items-center gap-1 shrink-0 transition-colors"
            >
              <span>
                {stepsExpanded ? t("civicUi.stepsCollapseLabel") : t("civicUi.stepsExpandLabel")}
              </span>
              <span aria-hidden="true">{stepsExpanded ? "▴" : "▾"}</span>
            </button>
          </div>

          <ProgressIndicator currentStage={activeRoute.stage} compact />

          {stepsExpanded ? (
            <div className="pt-2 border-t border-[#CAD9E4] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
              {JOURNEY_STAGES.map((item, idx) => {
                const isCurrent = item.index === activeRoute.index;
                const unlocked = isStageUnlocked(item, session, location.pathname);
                const isCompleted = unlocked && item.index < activeRoute.index;
                const stepNum = idx + 1;

                if (!unlocked) {
                  return (
                    <button
                      key={item.stage}
                      type="button"
                      disabled
                      aria-disabled="true"
                      title={t("nav.stepLockedHint")}
                      className="min-h-[44px] w-full flex items-center gap-2.5 px-3 py-2 text-left rounded-[10px] border border-[#CAD9E4] bg-white/70 text-[#475569]/70 cursor-not-allowed"
                    >
                      <span className="w-6 h-6 rounded-full border border-[#CAD9E4] text-xs font-semibold flex items-center justify-center shrink-0">
                        {stepNum}
                      </span>
                      <span className="font-sans text-xs sm:text-sm font-medium break-words min-w-0">
                        {t(`nav.stages.${item.i18nKey}.nav`)}
                      </span>
                    </button>
                  );
                }

                return (
                  <NavLink
                    key={item.stage}
                    to={item.path}
                    end={item.path === "/"}
                    aria-current={isCurrent ? "step" : undefined}
                    onClick={() => setStepsExpanded(false)}
                    className={`min-h-[44px] w-full flex items-center gap-2.5 px-3 py-2 rounded-[10px] border font-sans text-xs sm:text-sm font-semibold transition-colors ${
                      isCurrent
                        ? "bg-[#E3F2FD] text-[#1B365D] border-[#075A92]"
                        : isCompleted
                          ? "bg-white text-[#1B365D] border-[#0D6862]/40 hover:bg-[#E3F2FD]/60"
                          : "bg-white text-[#1B365D] border-[#CAD9E4] hover:bg-[#E3F2FD]/50"
                    }`}
                  >
                    <span
                      className={`w-6 h-6 rounded-full text-xs font-bold flex items-center justify-center shrink-0 ${
                        isCurrent
                          ? "bg-[#075A92] text-white"
                          : isCompleted
                            ? "bg-[#0D6862] text-white"
                            : "bg-[#F5F9FC] text-[#1B365D] border border-[#CAD9E4]"
                      }`}
                    >
                      {isCompleted ? "✓" : stepNum}
                    </span>
                    <span className="break-words min-w-0">
                      {t(`nav.stages.${item.i18nKey}.nav`)}
                    </span>
                  </NavLink>
                );
              })}
            </div>
          ) : null}
        </nav>
      </div>

      {/* Centered Content Column */}
      <main
        id="main-content"
        className={`flex-1 ${containerWidthClass} w-full mx-auto px-3 sm:px-6 py-4 sm:py-6 space-y-4 sm:space-y-5 min-w-0`}
      >
        <PwaStatusBar pwa={pwa} onRetryConnectivity={() => void refreshHealth()} />

        {showConnectivityAlert ? (
          <ErrorBanner
            message={t("civicUi.serviceActionNeeded")}
            onRetry={() => void refreshHealth()}
            retryLabel={t("common.retry")}
          />
        ) : null}

        {sessionError ? (
          <ErrorBanner
            message={t(`session.errors.${sessionError}`)}
            onDismiss={dismissNotices}
            dismissLabel={t("common.close")}
          />
        ) : null}

        {localePreservedNotice && session ? (
          <div
            role="status"
            className="rounded-[12px] border border-[#0D6862]/25 bg-[#F2FAF8] px-4 py-2.5 text-xs sm:text-sm font-sans font-semibold text-[#0D6862] flex items-center justify-between gap-3"
          >
            <span>✓ {t("session.localePreserved")}</span>
            <button
              type="button"
              onClick={dismissNotices}
              className="min-h-[36px] px-2 text-xs underline text-[#1B365D] shrink-0"
            >
              {t("common.close")}
            </button>
          </div>
        ) : null}

        {showMachineTranslationDisclosure ? (
          <div
            role="note"
            className="rounded-[12px] border border-[#785300]/30 bg-[#FFF4B5] px-4 py-2.5 text-xs sm:text-sm font-sans text-[#1B365D] leading-relaxed"
          >
            <span className="font-semibold text-[#785300] mr-1.5" aria-hidden="true">
              ℹ
            </span>
            {t("locales.machineTranslationBanner")}
          </div>
        ) : null}

        {children}

        {!isHomeNeedRoute ? (
          <Suspense fallback={null}>
            <LazyStageAssistantPanel stage={activeRoute.stage} />
          </Suspense>
        ) : null}
      </main>

      {/* Calm Minimal Footer */}
      <footer className="border-t border-[#CAD9E4] bg-[#F5F9FC] px-3 sm:px-6 py-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
        <div className={`${containerWidthClass} mx-auto space-y-2`}>
          <DisclaimerBanner
            title={t("footer.disclaimerTitle")}
            body={t("footer.disclaimerBody")}
          />
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs sm:text-sm font-sans text-[#475569]">
            <span>
              {t("app.name")} — {t("app.tagline")}
            </span>
            <button
              type="button"
              onClick={() => setHowItWorksOpen(true)}
              className="min-h-[44px] px-2 font-semibold text-[#075A92] hover:underline"
            >
              {t("civicUi.howItWorksShort")}
            </button>
          </div>
        </div>
      </footer>

      {/* Navigation, Session Reset, Privacy & App Install Drawer */}
      {menuOpen ? (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-[#1B365D]/40 backdrop-blur-[2px]"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMenuOpen(false);
          }}
        >
          <div
            ref={menuDrawerRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby={menuTitleId}
            className="w-full max-w-sm h-full bg-white border-l border-[#CAD9E4] shadow-[0_8px_32px_rgba(27,54,93,0.18)] flex flex-col overflow-hidden"
          >
            <div className="px-5 py-4 border-b border-[#CAD9E4] flex items-center justify-between gap-3 shrink-0 pt-[max(1rem,env(safe-area-inset-top))]">
              <h2 id={menuTitleId} className="font-sans text-lg font-bold text-[#1B365D]">
                {t("civicUi.navMenuTitle")}
              </h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setMenuOpen(false)}
                aria-label={t("nav.closeMenu")}
              >
                ✕
              </Button>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto p-5 space-y-5 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
              {/* Saved Progress + Reset */}
              <section className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[14px] p-4 space-y-2.5">
                <h3 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("civicUi.savedProgressTitle")}
                </h3>
                {session ? (
                  <div className="space-y-2 font-sans text-sm text-[#475569]">
                    <p className="text-[#1B365D] font-medium">
                      {t("civicUi.savedProgressStage", { stage: sessionStageLabel })}
                    </p>
                    <p>{t("civicUi.savedProgressFacts", { count: session.confirmed_facts_count })}</p>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void handleResetSession()}
                      isLoading={syncing}
                      className="w-full mt-1"
                    >
                      {t("languageScreen.startFreshButton")}
                    </Button>
                  </div>
                ) : (
                  <p className="font-sans text-xs sm:text-sm text-[#475569]">
                    {t("civicUi.savedProgressNone")}
                  </p>
                )}
              </section>

              {/* How It Works Trigger */}
              <Button
                variant="secondary"
                size="md"
                onClick={() => {
                  setMenuOpen(false);
                  setHowItWorksOpen(true);
                }}
                className="w-full justify-between"
              >
                <span>{t("civicUi.howItWorksTitle")}</span>
                <span aria-hidden="true">→</span>
              </Button>

              {/* Journey Steps in Drawer */}
              <section className="space-y-2">
                <h3 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("nav.journeyGroup")}
                </h3>
                <div className="space-y-1.5">
                  {JOURNEY_STAGES.map((item, idx) => {
                    const unlocked = isStageUnlocked(item, session, location.pathname);
                    const isCurrent = item.index === activeRoute.index;
                    const isCompleted = unlocked && item.index < activeRoute.index;
                    if (!unlocked) {
                      return (
                        <button
                          key={item.stage}
                          type="button"
                          disabled
                          aria-disabled="true"
                          className="w-full min-h-[44px] flex items-center gap-2.5 px-3 py-2 rounded-[10px] border border-[#CAD9E4] bg-[#F5F9FC] text-[#475569]/70 text-left cursor-not-allowed"
                        >
                          <span className="w-6 h-6 rounded-full border border-[#CAD9E4] text-xs font-semibold flex items-center justify-center shrink-0">
                            {idx + 1}
                          </span>
                          <span className="font-sans text-sm font-medium">
                            {t(`nav.stages.${item.i18nKey}.nav`)}
                          </span>
                        </button>
                      );
                    }
                    return (
                      <Link
                        key={item.stage}
                        to={item.path}
                        onClick={() => setMenuOpen(false)}
                        className={`w-full min-h-[44px] flex items-center gap-2.5 px-3 py-2 rounded-[10px] border font-sans text-sm font-semibold transition-colors ${
                          isCurrent
                            ? "bg-[#E3F2FD] text-[#1B365D] border-[#075A92]"
                            : "bg-white text-[#1B365D] border-[#CAD9E4] hover:bg-[#F5F9FC]"
                        }`}
                      >
                        <span
                          className={`w-6 h-6 rounded-full text-xs font-bold flex items-center justify-center shrink-0 ${
                            isCurrent
                              ? "bg-[#075A92] text-white"
                              : isCompleted
                                ? "bg-[#0D6862] text-white"
                                : "bg-[#F5F9FC] text-[#1B365D] border border-[#CAD9E4]"
                          }`}
                        >
                          {isCompleted ? "✓" : idx + 1}
                        </span>
                        <span>{t(`nav.stages.${item.i18nKey}.nav`)}</span>
                      </Link>
                    );
                  })}
                </div>
              </section>

              {/* Privacy & Install App */}
              <section className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[14px] p-4 space-y-1.5">
                <h3 className="font-sans text-sm font-bold text-[#1B365D]">
                  {t("civicUi.privacyTitle")}
                </h3>
                <p className="font-sans text-xs sm:text-sm text-[#475569] leading-relaxed">
                  {t("civicUi.privacySummary")}
                </p>
              </section>

              <PwaInstallGuide compact />
            </div>
          </div>
        </div>
      ) : null}

      <HowItWorksModal
        isOpen={howItWorksOpen}
        onClose={() => setHowItWorksOpen(false)}
        onTryExample={handleTryExampleFromGuide}
      />

      <LanguageSelectionModal
        isOpen={languageModalOpen}
        currentLocale={locale}
        onSelectLocale={handleLocaleSwitch}
        onClose={handleCloseLanguageModal}
      />
    </div>
  );
}
