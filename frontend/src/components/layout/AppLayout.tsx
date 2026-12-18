import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  persistLocalePreference,
  readStoredLocale,
  SUPPORTED_LOCALES,
  type SupportedLocale,
} from "../../i18n";
import { getStageByPath, isStageUnlocked, JOURNEY_STAGES } from "../../state/routes";
import { usePwa } from "../../state/PwaContext";
import { useSession } from "../../state/SessionContext";
import { LanguageSelectionModal } from "../LanguageSelectionModal/LanguageSelectionModal";
import { PwaStatusBar } from "../pwa/PwaStatusBar";
import { Button } from "../ui/Button";
import { DisclaimerBanner } from "../ui/DisclaimerBanner";
import { ErrorBanner } from "../ui/ErrorBanner";
import { HealthBadge } from "../ui/HealthBadge";
import { ProgressIndicator } from "../ui/ProgressIndicator";
import { StatusBadge } from "../ui/StatusBadge";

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
    healthLoading,
    healthError,
    sessionError,
    localePreservedNotice,
    refreshHealth,
    changeLocale,
    clearSession,
    dismissNotices,
  } = useSession();

  const [languageModalOpen, setLanguageModalOpen] = useState(false);
  const firstVisitCheckedRef = useRef(false);

  useEffect(() => {
    if (initializing || firstVisitCheckedRef.current) {
      return;
    }
    firstVisitCheckedRef.current = true;
    if (!session && readStoredLocale() === null) {
      setLanguageModalOpen(true);
    }
  }, [initializing, session]);

  const activeRoute = getStageByPath(location.pathname);
  const isHomeNeedRoute = location.pathname === "/" || location.pathname === "/need";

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
    await clearSession();
    navigate("/");
  };

  const showMachineTranslationDisclosure =
    locale === "bn-IN" || locale === "te-IN" || locale === "ta-IN" || locale === "gu-IN";

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F9FC] text-[#1B365D]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-[#075A92] focus:text-white focus:px-4 focus:py-2 focus:rounded-[10px] focus:font-sans focus:text-sm focus:font-semibold"
      >
        {t("common.skipToMain")}
      </a>

      {/* Minimal Unified Top Header */}
      <header
        aria-label={t("nav.headerLabel")}
        className="sticky top-0 z-40 border-b border-[#CAD9E4] bg-white/95 backdrop-blur pt-[env(safe-area-inset-top)]"
      >
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-2.5 sm:py-3 flex flex-wrap items-center justify-between gap-2.5 sm:gap-3">
          {/* Brand Identity */}
          <Link
            to="/"
            className="flex items-center gap-2.5 sm:gap-3 min-w-0 group focus:outline-none focus-visible:ring-2 focus-visible:ring-[#075A92] rounded-[10px]"
          >
            <div
              className="w-10 h-10 rounded-[10px] bg-[#075A92] text-white shadow-sm flex items-center justify-center font-mono font-bold text-base shrink-0"
              aria-hidden="true"
            >
              JS
            </div>
            <div className="min-w-0">
              <p className="font-sans text-base sm:text-xl font-extrabold tracking-tight leading-none text-[#1B365D] group-hover:text-[#075A92] transition-colors truncate">
                {t("app.name")}
              </p>
              <p className="font-sans text-xs font-semibold text-[#475569] mt-0.5 truncate">
                {t("app.tagline")}
              </p>
            </div>
          </Link>

          {/* Right Header Utilities: Scrollable 7-Language Strip on Mobile + Session + Health + PWA Install */}
          <div className="flex flex-wrap items-center gap-2 sm:gap-3 w-full sm:w-auto max-w-full">
            <div
              className="flex items-center gap-1 overflow-x-auto no-scrollbar sm:flex-wrap rounded-[10px] border border-[#CAD9E4] bg-[#F5F9FC] p-1 w-full sm:w-auto max-w-full"
              role="group"
              aria-label={t("locales.label")}
            >
              {SUPPORTED_LOCALES.map((loc) => {
                const isCurrent = locale === loc;
                return (
                  <button
                    key={loc}
                    type="button"
                    onClick={() => handleLocaleSwitch(loc)}
                    aria-pressed={isCurrent}
                    className={`shrink-0 min-h-[38px] sm:min-h-[36px] px-2.5 py-1 text-xs sm:text-sm font-sans font-semibold rounded-[8px] transition-colors ${
                      isCurrent
                        ? "bg-[#075A92] text-white shadow-sm"
                        : "bg-white text-[#1B365D] hover:bg-[#E3F2FD]"
                    }`}
                  >
                    {t(`locales.${loc}`)}
                  </button>
                );
              })}
              <button
                type="button"
                onClick={() => setLanguageModalOpen(true)}
                aria-label={t("languageModal.reopenAriaLabel")}
                className="shrink-0 min-h-[38px] sm:min-h-[36px] px-2.5 py-1 text-xs sm:text-sm font-sans font-semibold rounded-[8px] border border-[#0D6862]/30 bg-[#A8E6DB]/35 text-[#0D6862] hover:bg-[#A8E6DB]/60 transition-colors inline-flex items-center gap-1"
              >
                <span aria-hidden="true">🌐</span>
                <span>{t("languageModal.reopenButton")}</span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {pwa.canInstall && !pwa.isStandalone ? (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => void pwa.promptInstall()}
                  className="!min-h-[38px] sm:!min-h-[40px] !py-1.5"
                >
                  ⬇ {t("pwa.installButton")}
                </Button>
              ) : null}

              <StatusBadge tone={session ? "active" : "neutral"} size="sm">
                {syncing
                  ? t("session.badgeSyncing")
                  : session
                    ? t("session.badgeGuest")
                    : t("session.badgeNone")}
              </StatusBadge>

              {session ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void handleResetSession()}
                  isLoading={syncing}
                  className="!min-h-[38px] sm:!min-h-[40px] !py-1.5"
                >
                  {t("languageScreen.startFreshButton")}
                </Button>
              ) : null}

              <HealthBadge
                health={health}
                loading={healthLoading}
                error={healthError}
                onRetry={() => void refreshHealth()}
              />
            </div>
          </div>
        </div>
      </header>

      {/* Horizontal Seven-Step Navigation Box (compact horizontal swipe strip on mobile, grid on tablet/desktop) */}
      <div className="max-w-7xl w-full mx-auto px-3 sm:px-6 lg:px-8 pt-3 sm:pt-5">
        <nav
          aria-label={t("nav.journeyGroup")}
          className="rounded-[16px] border border-[#CAD9E4] bg-white p-3 sm:p-4 shadow-sm space-y-2.5 sm:space-y-3"
        >
          <ProgressIndicator currentStage={activeRoute.stage} />

          <div className="flex overflow-x-auto snap-x snap-mandatory no-scrollbar gap-2 pb-1 sm:grid sm:grid-cols-4 lg:grid-cols-7 sm:pb-0">
            {JOURNEY_STAGES.map((item) => {
              const isCurrent = item.index === activeRoute.index;
              const unlocked = isStageUnlocked(item, session, location.pathname);
              const isCompleted = unlocked && item.index < activeRoute.index;

              if (!unlocked) {
                return (
                  <button
                    key={item.stage}
                    type="button"
                    disabled
                    aria-disabled="true"
                    title={t("nav.stepLockedHint")}
                    className="min-w-[148px] sm:min-w-0 min-h-[44px] shrink-0 snap-start flex items-center justify-between gap-1.5 px-3 py-2 text-left rounded-[10px] border border-[#CAD9E4] bg-[#F5F9FC] text-[#475569]/75 cursor-not-allowed"
                  >
                    <span className="truncate font-sans text-xs sm:text-sm font-semibold">
                      {t(`nav.stages.${item.i18nKey}.nav`)}
                    </span>
                    <span
                      aria-hidden="true"
                      className="font-mono text-[11px] font-bold px-1.5 py-0.5 rounded-[6px] bg-white border border-[#CAD9E4] shrink-0"
                    >
                      {t(`nav.stages.${item.i18nKey}.code`)}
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
                  className={`min-w-[148px] sm:min-w-0 min-h-[44px] shrink-0 snap-start flex items-center justify-between gap-1.5 px-3 py-2 rounded-[10px] border font-sans text-xs sm:text-sm font-semibold transition-all ${
                    isCurrent
                      ? "bg-[#075A92] text-white border-[#075A92] shadow-sm ring-2 ring-[#94CAF0]/50"
                      : isCompleted
                        ? "bg-[#E3F2FD]/65 text-[#1B365D] border-[#94CAF0] hover:bg-[#E3F2FD]"
                        : "bg-white text-[#1B365D] border-[#CAD9E4] hover:bg-[#F5F9FC] hover:border-[#94CAF0]"
                  }`}
                >
                  <span className="truncate">{t(`nav.stages.${item.i18nKey}.nav`)}</span>
                  <span
                    className={`font-mono text-[11px] font-bold px-1.5 py-0.5 rounded-[6px] shrink-0 ${
                      isCurrent
                        ? "bg-[#0D6862] text-white border border-white/25"
                        : isCompleted
                          ? "bg-[#0D6862]/15 text-[#0D6862] border border-[#0D6862]/25"
                          : "bg-[#F5F9FC] text-[#1B365D] border border-[#CAD9E4]"
                    }`}
                  >
                    {isCompleted ? "✓" : t(`nav.stages.${item.i18nKey}.code`)}
                  </span>
                </NavLink>
              );
            })}
          </div>
        </nav>
      </div>

      {/* Main Centered Content */}
      <main
        id="main-content"
        className="flex-1 max-w-7xl w-full mx-auto px-3 sm:px-6 lg:px-8 py-4 sm:py-7 space-y-5 sm:space-y-6"
      >
        <PwaStatusBar pwa={pwa} onRetryConnectivity={() => void refreshHealth()} />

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
            className="rounded-[12px] border border-[#0D6862]/25 bg-[#A8E6DB]/35 px-4 py-2.5 text-xs sm:text-sm font-sans font-semibold text-[#0D6862] flex items-center justify-between gap-3"
          >
            <span>✓ {t("session.localePreserved")}</span>
            <button
              type="button"
              onClick={dismissNotices}
              className="text-xs underline text-[#1B365D]"
            >
              {t("common.close")}
            </button>
          </div>
        ) : null}

        {showMachineTranslationDisclosure ? (
          <div
            role="note"
            className="rounded-[12px] border border-[#785300]/30 bg-[#FFF4B5] px-4 py-3 text-xs sm:text-sm font-sans text-[#1B365D] leading-relaxed shadow-sm"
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

      {/* Global Footer */}
      <footer className="border-t border-[#CAD9E4] bg-white p-4 sm:p-6 space-y-4">
        <div className="max-w-7xl mx-auto space-y-3">
          <DisclaimerBanner
            title={t("footer.disclaimerTitle")}
            body={t("footer.disclaimerBody")}
          />
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm font-sans text-[#475569]">
            <span>
              {t("app.name")} — {t("app.tagline")}
            </span>
            <span className="font-mono text-xs uppercase tracking-wider">
              {t("footer.architectureTag")}
            </span>
          </div>
        </div>
      </footer>

      <LanguageSelectionModal
        isOpen={languageModalOpen}
        currentLocale={locale}
        onSelectLocale={handleLocaleSwitch}
        onClose={handleCloseLanguageModal}
      />
    </div>
  );
}
