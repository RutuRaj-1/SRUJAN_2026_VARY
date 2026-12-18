import { useEffect, useId, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { LoadingState } from "../../components/ui/LoadingState";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { SUPPORTED_LOCALES, type SupportedLocale } from "../../i18n";
import { getStageByKey } from "../../state/routes";
import { useSession } from "../../state/SessionContext";

export function LanguageSelectPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const {
    session,
    locale,
    initializing,
    syncing,
    changeLocale,
    startSession,
    syncSessionPreferences,
    clearSession,
  } = useSession();

  const voiceCheckboxId = useId();
  const consentCheckboxId = useId();
  const consentErrorId = useId();

  const [voiceOutput, setVoiceOutput] = useState<boolean>(
    session?.voice_output_enabled ?? false
  );
  const [consentAccepted, setConsentAccepted] = useState<boolean>(
    session?.consent_accepted ?? false
  );
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    if (session) {
      setVoiceOutput(session.voice_output_enabled);
      setConsentAccepted(session.consent_accepted);
    }
  }, [session]);

  const handleLanguagePick = (nextLocale: SupportedLocale) => {
    void changeLocale(nextLocale);
  };

  const handleResumeSaved = () => {
    if (!session) return;
    const targetRoute =
      session.active_stage === "locale"
        ? getStageByKey("need_intake")
        : getStageByKey(session.active_stage);
    navigate(targetRoute.path);
  };

  const handleReset = async () => {
    setValidationError(null);
    setSubmitError(null);
    await clearSession();
    setVoiceOutput(false);
    setConsentAccepted(false);
  };

  const handleStartOrSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitError(null);

    if (!consentAccepted) {
      setValidationError(t("languageScreen.consentRequiredError"));
      return;
    }
    setValidationError(null);

    try {
      if (session) {
        const nextStage =
          session.active_stage === "locale" ? "need_intake" : session.active_stage;
        await syncSessionPreferences({
          locale,
          voiceOutputEnabled: voiceOutput,
          consentAccepted,
          activeStage: nextStage,
        });
        navigate(getStageByKey(nextStage).path);
      } else {
        await startSession({
          locale,
          voiceOutputEnabled: voiceOutput,
          consentAccepted,
          initialStage: "need_intake",
        });
        navigate("/need");
      }
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : t("session.errors.generic")
      );
    }
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  return (
    <div className="space-y-8 max-w-6xl mx-auto">
      <PageHeader
        breadcrumb={[t("app.name"), t("nav.stages.locale.nav")]}
        badge={t("languageScreen.badge")}
        title={t("nav.stages.locale.title")}
        description={t("nav.stages.locale.description")}
      />

      {/* Same-Browser Resumption Card */}
      {session ? (
        <Card
          variant="surface"
          padding="lg"
          className="border-[3px] border-[#CAD9E4] space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <StatusBadge tone="active" size="md">
              {t("languageScreen.resumingBadge")}
            </StatusBadge>
            <span className="font-mono text-xs font-bold uppercase text-[#475569]">
              {t("session.sessionIdLabel")}: {session.id}
            </span>
          </div>

          <div className="space-y-2">
            <h2 className="font-mono text-xl sm:text-2xl font-black uppercase text-[#1B365D]">
              {t("languageScreen.resumingTitle")}
            </h2>
            <p className="font-sans text-base text-[#1B365D] leading-relaxed">
              {t("languageScreen.resumingSummary", {
                id: session.id,
                stage: t(`nav.stages.${session.active_stage}.nav`),
                facts: session.confirmed_facts_count,
              })}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Button variant="primary" size="lg" onClick={handleResumeSaved}>
              {t("languageScreen.resumeButton")}
            </Button>
            <Button
              variant="outline"
              size="md"
              onClick={() => void handleReset()}
              isLoading={syncing}
            >
              {t("languageScreen.startFreshButton")}
            </Button>
          </div>
        </Card>
      ) : null}

      {/* Hero Heading + 3 Language Tiles */}
      <section aria-labelledby="language-cards-heading" className="space-y-4">
        <div className="space-y-1.5">
          <h2
            id="language-cards-heading"
            className="font-mono text-xl sm:text-2xl font-black uppercase text-[#1B365D]"
          >
            {t("languageScreen.heroHeading")}
          </h2>
          <p className="font-sans text-base text-[#1B365D] leading-relaxed">
            {t("languageScreen.heroBody")}
          </p>
        </div>

        <div
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5"
          role="group"
          aria-label={t("languageScreen.selectCardsLabel")}
        >
          {SUPPORTED_LOCALES.map((loc, idx) => {
            const selected = locale === loc;
            const accentCodes = ["MR", "HI", "EN", "BN", "TE", "TA", "GU"];
            return (
              <button
                key={loc}
                type="button"
                onClick={() => handleLanguagePick(loc)}
                aria-pressed={selected}
                className={`text-left border border-[#CAD9E4] rounded-[12px] p-6 flex flex-col justify-between gap-4 transition-all cursor-pointer ${
                  selected
                    ? "bg-[#1B365D] text-white shadow-md"
                    : "bg-white text-[#1B365D] shadow-sm hover:shadow-sm hover:-translate-x-0.5 hover:-translate-y-0.5"
                }`}
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`w-10 h-10 rounded-[10px] border border-[#CAD9E4] flex items-center justify-center font-mono font-black text-sm shadow-sm ${
                        selected
                          ? "bg-[#0D6862] text-white border-white"
                          : "bg-[#1B365D] text-white"
                      }`}
                    >
                      {accentCodes[idx]}
                    </span>
                    <StatusBadge
                      tone={selected ? "active" : "neutral"}
                      size="sm"
                    >
                      {selected ? t("common.active") : loc}
                    </StatusBadge>
                  </div>

                  <div>
                    <p className="font-sans text-2xl sm:text-3xl font-black tracking-tight">
                      {t(`locales.native.${loc}`)}
                    </p>
                    <p
                      className={`font-mono text-xs font-bold uppercase tracking-wider mt-1 ${
                        selected ? "text-[#94CAF0]" : "text-[#475569]"
                      }`}
                    >
                      {t(`locales.englishHint.${loc}`)}
                    </p>
                  </div>
                </div>

                <p
                  lang={loc}
                  className={`font-sans text-sm sm:text-base pt-3 border-t leading-relaxed ${
                    selected
                      ? "border-white/30 text-[#E3F2FD]"
                      : "border-[#CAD9E4] text-[#1B365D]"
                  }`}
                >
                  {t(`locales.samplePhrase.${loc}`)}
                </p>
              </button>
            );
          })}
        </div>
      </section>

      {/* Preferences, Consent & Submit Form */}
      <form onSubmit={(e) => void handleStartOrSave(e)} noValidate>
        <Card variant="cream" padding="lg" className="space-y-6">
          <h2 className="font-mono text-lg sm:text-xl font-black uppercase text-[#1B365D] border-b-2 border-[#CAD9E4] pb-3">
            {t("languageScreen.preferencesHeading")}
          </h2>

          {submitError ? <ErrorBanner message={submitError} /> : null}

          <div className="space-y-4">
            <div className="bg-white border border-[#CAD9E4] rounded-[12px] p-4 shadow-sm">
              <label
                htmlFor={voiceCheckboxId}
                className="flex items-start gap-3 cursor-pointer"
              >
                <input
                  id={voiceCheckboxId}
                  type="checkbox"
                  checked={voiceOutput}
                  onChange={(e) => setVoiceOutput(e.target.checked)}
                  className="mt-1 w-5 h-5 accent-[#0D6862] border border-[#CAD9E4] rounded-[12px] shrink-0"
                />
                <span className="space-y-1">
                  <span className="block font-sans text-base font-bold text-[#1B365D]">
                    {t("languageScreen.voiceToggleLabel")}
                  </span>
                  <span className="block font-sans text-xs sm:text-sm text-[#475569]">
                    {t("languageScreen.voiceToggleHint")}
                  </span>
                </span>
              </label>
            </div>

            <div className="bg-white border border-[#CAD9E4] p-4 shadow-sm space-y-2">
              <label
                htmlFor={consentCheckboxId}
                className="flex items-start gap-3 cursor-pointer"
              >
                <input
                  id={consentCheckboxId}
                  type="checkbox"
                  checked={consentAccepted}
                  aria-required="true"
                  aria-invalid={Boolean(validationError)}
                  aria-describedby={validationError ? consentErrorId : undefined}
                  onChange={(e) => {
                    setConsentAccepted(e.target.checked);
                    if (e.target.checked) setValidationError(null);
                  }}
                  className="mt-1 w-5 h-5 accent-[#0D6862] border border-[#CAD9E4] rounded-[12px] shrink-0"
                />
                <span className="font-sans text-base font-semibold text-[#1B365D]">
                  {t("languageScreen.consentLabel")}{" "}
                  <span className="text-[#DC2626] font-mono text-xs uppercase font-bold">
                    ({t("common.required")})
                  </span>
                </span>
              </label>

              {validationError ? (
                <div
                  id={consentErrorId}
                  role="alert"
                  className="text-xs sm:text-sm font-mono font-bold text-[#991B1B] bg-red-100 border border-[#CAD9E4] p-2"
                >
                  ■ {validationError}
                </div>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
            <p className="font-mono text-xs text-[#475569] uppercase tracking-wider">
              {t("locales.label")}: {t(`locales.native.${locale}`)}
            </p>
            <Button
              type="submit"
              variant="primary"
              size="lg"
              isLoading={syncing}
            >
              {session
                ? t("languageScreen.updateContinueButton")
                : t("languageScreen.startButton")}
            </Button>
          </div>
        </Card>
      </form>
    </div>
  );
}
