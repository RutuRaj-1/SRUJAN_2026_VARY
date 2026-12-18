import { useCallback, useEffect, useState } from "react";
import { Route, Routes } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { fetchHealth } from "./api/health";
import { SUPPORTED_LOCALES, type SupportedLocale } from "./i18n";
import type { HealthResponse } from "./types/health";

function FoundationShell() {
  const { t, i18n } = useTranslation();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadHealth = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth(signal);
      setHealth(data);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setHealth(null);
      setError(err instanceof Error ? err.message : t("health.unreachable"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    const controller = new AbortController();
    void loadHealth(controller.signal);
    return () => controller.abort();
  }, [loadHealth]);

  useEffect(() => {
    document.documentElement.lang = i18n.language;
  }, [i18n.language]);

  const handleLocaleChange = (locale: SupportedLocale) => {
    void i18n.changeLanguage(locale);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              {t("app.name")}
            </h1>
            <p className="text-sm text-slate-600">{t("app.tagline")}</p>
          </div>
          <div className="flex items-center gap-2" role="group" aria-label={t("locales.label")}>
            {SUPPORTED_LOCALES.map((locale) => {
              const active = i18n.language === locale;
              return (
                <button
                  key={locale}
                  type="button"
                  onClick={() => handleLocaleChange(locale)}
                  aria-pressed={active}
                  className={`rounded-md border px-3 py-1.5 text-sm font-medium transition-colors ${
                    active
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {t(`locales.${locale}`)}
                </button>
              );
            })}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
        <section className="rounded-lg border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-lg font-semibold text-slate-900">{t("app.scaffoldTitle")}</h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600">{t("app.scaffoldNote")}</p>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-lg font-semibold text-slate-900">{t("health.heading")}</h2>
            <button
              type="button"
              onClick={() => void loadHealth()}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
            >
              {t("health.retry")}
            </button>
          </div>

          {loading ? (
            <p className="mt-4 text-sm text-slate-600">{t("health.checking")}</p>
          ) : error ? (
            <div className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
              {t("health.unreachable")}: {error}
            </div>
          ) : health ? (
            <dl className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-4">
              <div className="rounded-md bg-slate-50 p-3">
                <dt className="text-slate-500">{t("health.service")}</dt>
                <dd className="mt-1 font-medium text-slate-900">
                  {health.service} ({health.status})
                </dd>
              </div>
              <div className="rounded-md bg-slate-50 p-3">
                <dt className="text-slate-500">{t("health.environment")}</dt>
                <dd className="mt-1 font-medium text-slate-900">{health.environment}</dd>
              </div>
              <div className="rounded-md bg-slate-50 p-3">
                <dt className="text-slate-500">{t("health.defaultLocale")}</dt>
                <dd className="mt-1 font-medium text-slate-900">{health.default_locale}</dd>
              </div>
              <div className="rounded-md bg-slate-50 p-3">
                <dt className="text-slate-500">{t("health.firestore")}</dt>
                <dd className="mt-1 font-medium text-slate-900">
                  {health.dependencies.firestore_state}
                </dd>
              </div>
            </dl>
          ) : null}
        </section>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="*" element={<FoundationShell />} />
    </Routes>
  );
}
