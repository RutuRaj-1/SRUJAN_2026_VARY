import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import {
  persistLocalePreference,
  readStoredLocale,
  SUPPORTED_LOCALES,
  type SupportedLocale,
} from "../../i18n";
import { getStageByPath, JOURNEY_STAGES } from "../../state/routes";
import { useSession } from "../../state/SessionContext";
import { LanguageSelectionModal } from "../LanguageSelectionModal/LanguageSelectionModal";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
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
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const {
    session,
    locale,
    initializing,
    syncing,
    localePreservedNotice,
    sessionError,
    health,
    healthLoading,
    healthError,
    refreshHealth,
    changeLocale,
    clearSession,
    dismissNotices,
  } = useSession();

  const activeRoute = getStageByPath(location.pathname);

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
    setMobileMenuOpen(false);
    navigate("/");
  };

  const sessionErrorText =
    sessionError === "unauthorized"
      ? t("session.errors.unauthorized")
      : sessionError === "expired"
        ? t("session.errors.expired")
        : sessionError === "unavailable"
          ? t("session.errors.unavailable")
          : sessionError === "generic"
            ? t("session.errors.generic")
            : null;

  const isMachineTranslatedLocale =
    locale === "bn-IN" ||
    locale === "te-IN" ||
    locale === "ta-IN" ||
    locale === "gu-IN";

  const renderLanguagePills = () => (
    <div
      className="inline-flex flex-wrap items-center gap-1 rounded-[10px] border border-[#CAD9E4] bg-white p-1 shadow-sm max-w-full"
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
            className={`px-2.5 py-1 text-xs sm:text-sm font-sans font-semibold rounded-[8px] transition-colors ${
              isCurrent
                ? "bg-[#075A92] text-white"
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
        className="px-2.5 py-1 text-xs sm:text-sm font-sans font-semibold rounded-[8px] border border-[#0D6862]/30 bg-[#A8E6DB]/25 text-[#0D6862] hover:bg-[#A8E6DB]/45 transition-colors inline-flex items-center gap-1"
      >
        <span aria-hidden="true">🌐</span>
        <span>{t("languageModal.reopenButton")}</span>
      </button>
    </div>
  );

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav aria-label={t("nav.journeyGroup")} className="space-y-1.5">
      <p className="px-2 pb-1 font-sans text-xs font-semibold text-[#475569]">
        {t("nav.journeyGroup")}
      </p>
      {JOURNEY_STAGES.map((item) => (
        <NavLink
          key={item.stage}
          to={item.path}
          end={item.path === "/"}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center justify-between gap-2 px-3.5 py-2.5 text-base font-sans font-semibold transition-all rounded-[10px] ${
              isActive
                ? "bg-[#075A92] text-white border border-[#075A92] shadow-sm"
                : "border border-transparent text-[#1B365D] hover:border-[#CAD9E4] hover:bg-white"
            }`
          }
        >
          {({ isActive }) => (
            <>
              <span className="truncate">{t(`nav.stages.${item.i18nKey}.nav`)}</span>
              <span
                className={`px-2 py-0.5 text-xs rounded-[6px] font-mono shrink-0 ${
                  isActive
                    ? "bg-white/20 text-white border border-white/30"
                    : "bg-[#E3F2FD] text-[#1B365D] border border-[#CAD9E4]"
                }`}
              >
                {t(`nav.stages.${item.i18nKey}.code`)}
              </span>
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#F5F9FC] text-[#1B365D]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-[#075A92] focus:text-white focus:px-4 focus:py-2 focus:rounded-[10px] focus:font-sans focus:text-sm focus:font-semibold"
      >
        {t("common.skipToMain")}
      </a>

      {/* Desktop Left Sidebar (>= lg) */}
      <aside
        aria-label={t("nav.sidebarLabel")}
        className="hidden lg:flex lg:flex-col w-[330px] shrink-0 border-r border-[#CAD9E4] bg-white p-5 justify-between gap-6"
      >
        <div className="space-y-6">
          {/* Brand Tile */}
          <div className="flex items-center gap-3 pb-4 border-b border-[#CAD9E4]">
            <div
              className="w-10 h-10 rounded-[10px] bg-[#075A92] text-white shadow-sm flex items-center justify-center font-mono font-bold text-base shrink-0"
              aria-hidden="true"
            >
              JS
            </div>
            <div className="min-w-0">
              <p className="font-sans text-xl font-extrabold tracking-tight leading-none text-[#1B365D]">
                {t("app.name")}
              </p>
              <p className="font-sans text-xs font-semibold tracking-wide text-[#475569] mt-1">
                {t("app.tagline")}
              </p>
            </div>
          </div>

          <ProgressIndicator currentStage={activeRoute.stage} />

          {renderNavLinks()}
        </div>

        {/* Bottom Session Status Card */}
        <Card variant="cream" padding="sm" className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="font-sans text-sm font-bold text-[#1B365D]">
              {t("session.sidebarTitle")}
            </span>
            <StatusBadge tone={session ? "active" : "neutral"} size="sm">
              {syncing
                ? t("session.badgeSyncing")
                : session
                  ? t("session.badgeGuest")
                  : t("session.badgeNone")}
            </StatusBadge>
          </div>

          {session ? (
            <div className="space-y-1.5 font-sans text-sm text-[#1B365D]">
              <div className="flex justify-between gap-2">
                <span className="text-[#475569]">{t("session.sessionIdLabel")}:</span>
                <span className="font-mono text-xs font-semibold text-[#1B365D] truncate">{session.id}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#475569]">{t("session.confirmedFactsLabel")}:</span>
                <span className="font-bold text-[#1B365D]">{session.confirmed_facts_count}</span>
              </div>
              <div className="pt-2">
                <Button
                  variant="outline"
                  size="sm"
                  className="w-full"
                  onClick={() => void handleResetSession()}
                  isLoading={syncing}
                >
                  {t("languageScreen.startFreshButton")}
                </Button>
              </div>
            </div>
          ) : (
            <p className="font-sans text-sm text-[#475569] leading-relaxed">
              {t("session.requiredNoticeBody")}
            </p>
          )}
        </Card>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Mobile Sticky Header (< lg) */}
        <header
          aria-label={t("nav.mobileHeaderLabel")}
          className="lg:hidden sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-[#CAD9E4]"
        >
          <div className="flex items-center justify-between gap-2 px-4 py-3">
            <div className="flex items-center gap-2.5 min-w-0">
              <div
                className="w-9 h-9 rounded-[10px] bg-[#075A92] text-white flex items-center justify-center font-mono font-bold text-sm shrink-0"
                aria-hidden="true"
              >
                JS
              </div>
              <span className="font-sans font-extrabold text-lg tracking-tight text-[#1B365D] truncate">
                {t("app.name")}
              </span>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <HealthBadge
                health={health}
                loading={healthLoading}
                error={healthError}
                onRetry={() => void refreshHealth()}
              />
              <button
                type="button"
                onClick={() => setMobileMenuOpen((prev) => !prev)}
                aria-expanded={mobileMenuOpen}
                aria-controls="mobile-nav-drawer"
                aria-label={
                  mobileMenuOpen ? t("nav.closeMenu") : t("nav.openMenu")
                }
                className="p-1.5 w-9 h-9 rounded-[10px] flex items-center justify-center border border-[#CAD9E4] bg-white text-[#1B365D] hover:bg-[#E3F2FD] font-sans font-bold text-base"
              >
                {mobileMenuOpen ? "✕" : "☰"}
              </button>
            </div>
          </div>

          <div className="px-4 pb-3 flex flex-wrap items-center justify-between gap-2">
            {renderLanguagePills()}
            <StatusBadge tone={session ? "active" : "neutral"} size="sm">
              {session ? t("session.badgeGuest") : t("session.badgeNone")}
            </StatusBadge>
          </div>

          {mobileMenuOpen ? (
            <div
              id="mobile-nav-drawer"
              className="border-t border-[#CAD9E4] bg-white p-4 space-y-4 animate-fadeIn"
            >
              <ProgressIndicator currentStage={activeRoute.stage} compact />
              {renderNavLinks(() => setMobileMenuOpen(false))}
              {session ? (
                <div className="pt-2 border-t border-[#CAD9E4]">
                  <Button
                    variant="outline"
                    size="sm"
                    className="w-full"
                    onClick={() => void handleResetSession()}
                    isLoading={syncing}
                  >
                    {t("languageScreen.startFreshButton")}
                  </Button>
                </div>
              ) : null}
            </div>
          ) : null}
        </header>

        {/* Desktop Top Sticky Utilities Bar (>= lg) */}
        <div className="hidden lg:flex items-center justify-between gap-4 px-8 py-3.5 border-b border-[#CAD9E4] bg-white/90 backdrop-blur sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <span className="font-sans text-sm font-semibold text-[#1B365D] bg-[#E3F2FD] px-3 py-1 rounded-[10px] border border-[#CAD9E4] truncate">
              {t(`nav.stages.${activeRoute.i18nKey}.nav`)}
            </span>
            <StatusBadge tone={session ? "active" : "neutral"} size="sm">
              {syncing
                ? t("session.badgeSyncing")
                : session
                  ? t("session.badgeGuest")
                  : t("session.badgeNone")}
            </StatusBadge>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {renderLanguagePills()}
            <HealthBadge
              health={health}
              loading={healthLoading}
              error={healthError}
              onRetry={() => void refreshHealth()}
            />
          </div>
        </div>

        {/* Page Main Content */}
        <main
          id="main-content"
          className="flex-1 min-w-0 max-w-[1440px] mx-auto w-full p-4 sm:p-6 lg:px-8 lg:py-6 space-y-6 animate-fadeIn"
        >
          {sessionErrorText ? (
            <ErrorBanner
              message={sessionErrorText}
              onDismiss={dismissNotices}
              dismissLabel={t("common.close")}
            />
          ) : null}

          {localePreservedNotice ? (
            <div
              role="status"
              aria-live="polite"
              className="rounded-[12px] border border-[#0D6862]/30 bg-[#A8E6DB]/45 text-[#0D6862] shadow-sm px-4 py-3 flex items-center justify-between gap-3"
            >
              <p className="font-sans text-sm sm:text-base font-semibold text-[#1B365D]">
                ✓ {t("session.localePreservedNote")}
              </p>
              <Button variant="outline" size="sm" onClick={dismissNotices}>
                {t("common.close")}
              </Button>
            </div>
          ) : null}

          {isMachineTranslatedLocale ? (
            <div
              role="note"
              className="rounded-[12px] border border-[#785300]/25 bg-[#FFF4B5] px-4 py-3 text-sm font-sans font-medium text-[#1B365D] shadow-sm"
            >
              <span className="font-semibold text-[#785300] mr-1.5" aria-hidden="true">
                ℹ
              </span>
              {t("locales.machineTranslationBanner")}
            </div>
          ) : null}

          {children}

          <Suspense fallback={null}>
            <LazyStageAssistantPanel stage={activeRoute.stage} />
          </Suspense>
        </main>

        {/* Global Footer */}
        <footer className="border-t border-[#CAD9E4] bg-white p-4 sm:p-6 space-y-4">
          <div className="max-w-[1440px] mx-auto space-y-3">
            <DisclaimerBanner
              title={t("footer.disclaimerTitle")}
              body={t("footer.disclaimerBody")}
            />
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm font-sans text-[#475569]">
              <span>
                {t("app.name")} — {t("app.tagline")}
              </span>
              <span className="font-mono text-xs uppercase tracking-wider">{t("footer.architectureTag")}</span>
            </div>
          </div>
        </footer>
      </div>

      <LanguageSelectionModal
        isOpen={languageModalOpen}
        currentLocale={locale}
        onSelectLocale={handleLocaleSwitch}
        onClose={handleCloseLanguageModal}
      />
    </div>
  );
}
