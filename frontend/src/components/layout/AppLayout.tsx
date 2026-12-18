import { lazy, Suspense, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { SUPPORTED_LOCALES, type SupportedLocale } from "../../i18n";
import { getStageByPath, JOURNEY_STAGES } from "../../state/routes";
import { useSession } from "../../state/SessionContext";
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

  const handleLocaleSwitch = (nextLocale: SupportedLocale) => {
    void changeLocale(nextLocale);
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

  const renderLanguagePills = () => (
    <div
      className="inline-flex items-center border-2 border-black bg-white shadow-[2px_2px_0px_0px_#111111]"
      role="group"
      aria-label={t("locales.label")}
    >
      {SUPPORTED_LOCALES.map((loc, idx) => {
        const isCurrent = locale === loc;
        return (
          <button
            key={loc}
            type="button"
            onClick={() => handleLocaleSwitch(loc)}
            aria-pressed={isCurrent}
            className={`px-2.5 py-1 text-xs font-mono font-bold transition-colors ${
              idx > 0 ? "border-l-2 border-black" : ""
            } ${
              isCurrent
                ? "bg-black text-white"
                : "bg-white text-black hover:bg-[#E8E5DA]"
            }`}
          >
            {t(`locales.${loc}`)}
          </button>
        );
      })}
    </div>
  );

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav aria-label={t("nav.journeyGroup")} className="space-y-1.5">
      <p className="px-2 pb-1 font-mono text-[11px] font-bold uppercase tracking-widest text-[#555555]">
        {t("nav.journeyGroup")}
      </p>
      {JOURNEY_STAGES.map((item) => (
        <NavLink
          key={item.stage}
          to={item.path}
          end={item.path === "/"}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center justify-between gap-2 px-3 py-2.5 text-sm font-mono font-bold transition-all rounded-none ${
              isActive
                ? "bg-black text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111]"
                : "border-2 border-transparent text-neutral-900 hover:border-black hover:bg-white"
            }`
          }
        >
          {({ isActive }) => (
            <>
              <span className="truncate">{t(`nav.stages.${item.i18nKey}.nav`)}</span>
              <span
                className={`px-1.5 py-0.5 text-[11px] border shrink-0 ${
                  isActive
                    ? "bg-white text-black border-black"
                    : "bg-[#E5E5E0] text-black border-black"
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
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#F4F3EE] text-[#111111]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-black focus:text-white focus:px-4 focus:py-2 focus:font-mono focus:text-xs focus:font-bold focus:border-2 focus:border-white"
      >
        {t("common.skipToMain")}
      </a>

      {/* Desktop Left Sidebar (>= lg) */}
      <aside
        aria-label={t("nav.sidebarLabel")}
        className="hidden lg:flex lg:flex-col w-[320px] shrink-0 border-r-[3px] border-black bg-[#F4F3EE] p-5 justify-between gap-6"
      >
        <div className="space-y-6">
          {/* Brand Tile */}
          <div className="flex items-center gap-3 pb-4 border-b-2 border-black">
            <div
              className="w-9 h-9 bg-black text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] flex items-center justify-center font-mono font-black text-sm shrink-0"
              aria-hidden="true"
            >
              JS
            </div>
            <div className="min-w-0">
              <p className="font-sans text-lg font-black tracking-tight leading-none text-black">
                {t("app.name")}
              </p>
              <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#555555] mt-1">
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
            <span className="font-mono text-xs font-bold uppercase tracking-wider text-black">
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
            <div className="space-y-1.5 font-mono text-xs text-[#222222]">
              <div className="flex justify-between gap-2">
                <span className="text-[#555555]">{t("session.sessionIdLabel")}:</span>
                <span className="font-bold text-black truncate">{session.id}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#555555]">{t("session.confirmedFactsLabel")}:</span>
                <span className="font-bold text-black">{session.confirmed_facts_count}</span>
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
            <p className="font-sans text-xs text-[#222222] leading-relaxed">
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
          className="lg:hidden sticky top-0 z-40 bg-[#F4F3EE] border-b-[3px] border-black"
        >
          <div className="flex items-center justify-between gap-2 px-4 py-3">
            <div className="flex items-center gap-2.5 min-w-0">
              <div
                className="w-8 h-8 bg-black text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] flex items-center justify-center font-mono font-black text-xs shrink-0"
                aria-hidden="true"
              >
                JS
              </div>
              <span className="font-sans font-black text-base tracking-tight truncate">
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
                className="p-1.5 w-8 h-8 flex items-center justify-center border-2 border-black bg-white shadow-[2px_2px_0px_0px_#111111] font-mono font-bold text-sm"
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
              className="border-t-2 border-black bg-white p-4 space-y-4 animate-fadeIn"
            >
              <ProgressIndicator currentStage={activeRoute.stage} compact />
              {renderNavLinks(() => setMobileMenuOpen(false))}
              {session ? (
                <div className="pt-2 border-t-2 border-black">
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
        <div className="hidden lg:flex items-center justify-between gap-4 px-8 py-3 border-b-2 border-black bg-[#F4F3EE] sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <span className="font-mono text-xs font-bold uppercase tracking-wider text-black bg-white px-2.5 py-1 border-2 border-black shadow-[2px_2px_0px_0px_#111111]">
              {t(`nav.stages.${activeRoute.i18nKey}.code`)} //{" "}
              {t(`nav.stages.${activeRoute.i18nKey}.nav`)}
            </span>
            <StatusBadge tone={session ? "active" : "neutral"} size="sm">
              {syncing
                ? t("session.badgeSyncing")
                : session
                  ? `${t("session.badgeGuest")} · ${session.id}`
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
              className="border-2 border-black bg-emerald-100 text-black shadow-[3px_3px_0px_0px_#111111] px-4 py-3 flex items-center justify-between gap-3"
            >
              <p className="font-mono text-xs sm:text-sm font-bold text-black">
                ■ {t("session.localePreservedNote")}
              </p>
              <Button variant="outline" size="sm" onClick={dismissNotices}>
                {t("common.close")}
              </Button>
            </div>
          ) : null}

          {children}

          <Suspense fallback={null}>
            <LazyStageAssistantPanel stage={activeRoute.stage} />
          </Suspense>
        </main>

        {/* Global Footer */}
        <footer className="border-t-[3px] border-black bg-white p-4 sm:p-6 space-y-4">
          <div className="max-w-[1440px] mx-auto space-y-3">
            <DisclaimerBanner
              title={t("footer.disclaimerTitle")}
              body={t("footer.disclaimerBody")}
            />
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono text-[#555555] uppercase tracking-wider">
              <span>
                {t("app.name")} — {t("app.tagline")}
              </span>
              <span>{t("footer.architectureTag")}</span>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}
