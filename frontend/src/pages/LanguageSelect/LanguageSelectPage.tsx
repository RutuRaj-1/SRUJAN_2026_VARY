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
          className="rounded-[16px] border border-[#94CAF0] bg-[#E3F2FD]/45 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <StatusBadge tone="active" size="md">
              {t("languageScreen.resumingBadge")}
            </StatusBadge>
            <span className="font-mono text-xs font-semibold text-[#475569]">
              {t("session.sessionIdLabel")}: {session.id}
            </span>
          </div>

          <div className="space-y-2">
            <h2 className="font-sans text-xl sm:text-2xl font-bold text-[#1B365D]">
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

      {/* Hero Heading + 7 Language Tiles */}
      <section aria-labelledby="language-cards-heading" className="space-y-4">
        <div className="space-y-1.5">
          <h2
            id="language-cards-heading"
            className="font-sans text-xl sm:text-2xl font-bold text-[#1B365D]"
          >
            {t("languageScreen.heroHeading")}
          </h2>
          <p className="font-sans text-base text-[#475569] leading-relaxed">
            {t("languageScreen.heroBody")}
          </p>
        </div>

        <div
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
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
                className={`text-left rounded-[12px] p-5 flex flex-col justify-between gap-4 transition-all cursor-pointer ${
                  selected
                    ? "bg-[#E3F2FD] text-[#1B365D] border-2 border-[#075A92] shadow-md ring-2 ring-[#94CAF0]/50"
                    : "bg-white text-[#1B365D] border border-[#CAD9E4] shadow-sm hover:border-[#94CAF0] hover:bg-[#F5F9FC]"
                }`}
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`w-10 h-10 rounded-[10px] flex items-center justify-center font-mono font-bold text-sm ${
                        selected
                          ? "bg-[#075A92] text-white"
                          : "bg-[#F5F9FC] text-[#1B365D] border border-[#CAD9E4]"
                      }`}
                    >
                      {accentCodes[idx]}
                    </span>
                    <StatusBadge
                      tone={selected ? "active" : "neutral"}
                      size="sm"
                    >
                      {selected ? `✓ ${t("common.active")}` : loc}
                    </StatusBadge>
                  </div>

                  <div>
                    <p className="font-sans text-2xl sm:text-3xl font-bold tracking-tight text-[#1B365D]">
                      {t(`locales.native.${loc}`)}
                    </p>
                    <p
                      className={`font-sans text-xs font-semibold mt-1 ${
                        selected ? "text-[#075A92]" : "text-[#475569]"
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
                      ? "border-[#94CAF0]/60 text-[#1B365D]"
                      : "border-[#CAD9E4] text-[#475569]"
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
        <Card variant="surface" padding="lg" className="rounded-[16px] space-y-5">
          <h2 className="font-sans text-lg sm:text-xl font-bold text-[#1B365D] border-b border-[#CAD9E4] pb-3">
            {t("languageScreen.preferencesHeading")}
          </h2>

          {submitError ? <ErrorBanner message={submitError} /> : null}

          <div className="space-y-3.5">
            <div className="bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[12px] p-4 shadow-sm">
              <label
                htmlFor={voiceCheckboxId}
                className="flex items-start gap-3 cursor-pointer"
              >
                <input
                  id={voiceCheckboxId}
                  type="checkbox"
                  checked={voiceOutput}
                  onChange={(e) => setVoiceOutput(e.target.checked)}
                  className="mt-1 w-5 h-5 accent-[#0D6862] border border-[#CAD9E4] rounded-[6px] shrink-0"
                />
                <span className="space-y-1">
                  <span className="block font-sans text-base font-semibold text-[#1B365D]">
                    {t("languageScreen.voiceToggleLabel")}
                  </span>
                  <span className="block font-sans text-sm text-[#475569]">
                    {t("languageScreen.voiceToggleHint")}
                  </span>
                </span>
              </label>
            </div>

            <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-4 shadow-sm space-y-2">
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
                  className="mt-1 w-5 h-5 accent-[#075A92] border border-[#CAD9E4] rounded-[6px] shrink-0"
                />
                <span className="font-sans text-base font-semibold text-[#1B365D]">
                  {t("languageScreen.consentLabel")}{" "}
                  <span className="text-[#B91C1C] font-sans text-xs font-semibold">
                    ({t("common.required")})
                  </span>
                </span>
              </label>

              {validationError ? (
                <div
                  id={consentErrorId}
                  role="alert"
                  className="text-sm font-sans font-semibold text-[#B91C1C] bg-[#FEE2E2] border border-[#B91C1C]/35 rounded-[10px] p-2.5"
                >
                  ! {validationError}
                </div>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
            <p className="font-sans text-sm font-medium text-[#475569]">
              {t("locales.label")}:{" "}
              <span className="font-semibold text-[#1B365D]">{t(`locales.native.${locale}`)}</span>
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
