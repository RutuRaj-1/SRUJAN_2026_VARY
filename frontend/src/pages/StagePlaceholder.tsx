import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ConversationLayout } from "../components/ui/ConversationLayout";
import { LoadingState } from "../components/ui/LoadingState";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { DEFAULT_LOCALE_STAGE, JOURNEY_STAGES, getStageByKey } from "../state/routes";
import { useSession } from "../state/SessionContext";
import type { WorkflowStage } from "../types/enums";

interface StagePlaceholderProps {
  stage: Exclude<WorkflowStage, "locale" | "discovery">;
}

export function StagePlaceholder({ stage }: StagePlaceholderProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const {
    session,
    locale,
    initializing,
    syncing,
    startSession,
    syncSessionPreferences,
  } = useSession();

  const currentRoute = getStageByKey(stage);
  const prevRoute =
    JOURNEY_STAGES[Math.max(0, currentRoute.index - 1)] ?? DEFAULT_LOCALE_STAGE;
  const nextRoute =
    currentRoute.index < JOURNEY_STAGES.length - 1
      ? (JOURNEY_STAGES[currentRoute.index + 1] ?? null)
      : null;

  useEffect(() => {
    if (session && session.active_stage !== stage) {
      void syncSessionPreferences({ activeStage: stage });
    }
  }, [session, stage, syncSessionPreferences]);

  const inputs = t(`placeholder.stages.${stage}.inputs`, {
    returnObjects: true,
  }) as string[];
  const outputs = t(`placeholder.stages.${stage}.outputs`, {
    returnObjects: true,
  }) as string[];
  const safeguard = t(`placeholder.stages.${stage}.safeguard`);

  const handleQuickStartGuest = async () => {
    await startSession({
      locale,
      voiceOutputEnabled: false,
      consentAccepted: true,
      initialStage: stage,
    });
  };

  if (initializing) {
    return <LoadingState label={t("common.loading")} />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[t("app.name"), t(`nav.stages.${currentRoute.i18nKey}.nav`)]}
        badge={t("placeholder.statusBadge")}
        title={t(`nav.stages.${currentRoute.i18nKey}.title`)}
        description={t(`nav.stages.${currentRoute.i18nKey}.description`)}
        action={
          <StatusBadge tone={session ? "active" : "prototype"} size="md">
            {t(`nav.stages.${currentRoute.i18nKey}.code`)} // {t("common.planned")}
          </StatusBadge>
        }
      />

      {!session ? (
        <Card variant="cream" padding="md" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-mono text-sm sm:text-base font-black uppercase text-[#1B365D]">
              ■ {t("session.requiredNoticeTitle")}
            </h2>
            <StatusBadge tone="prototype" size="sm">
              {t("session.badgeNone")}
            </StatusBadge>
          </div>
          <p className="font-sans text-sm text-[#1B365D]">
            {t("session.requiredNoticeBody")}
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

      <ConversationLayout
        contextTitle={t(`nav.stages.${currentRoute.i18nKey}.nav`)}
        contextSubtitle={t(`nav.stages.${currentRoute.i18nKey}.description`)}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card variant="surface" padding="sm" className="space-y-3">
            <h3 className="font-mono text-xs sm:text-sm font-black uppercase tracking-wider text-[#1B365D] border-b-2 border-[#CAD9E4] pb-2">
              {t("placeholder.inputsHeading")}
            </h3>
            <ul className="space-y-2 font-sans text-sm text-[#1B365D]">
              {Array.isArray(inputs)
                ? inputs.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <span className="font-mono text-xs font-bold mt-1" aria-hidden="true">
                        ▸
                      </span>
                      <span>{item}</span>
                    </li>
                  ))
                : null}
            </ul>
          </Card>

          <Card variant="cream" padding="sm" className="space-y-3">
            <h3 className="font-mono text-xs sm:text-sm font-black uppercase tracking-wider text-[#1B365D] border-b-2 border-[#CAD9E4] pb-2">
              {t("placeholder.outputsHeading")}
            </h3>
            <ul className="space-y-2 font-sans text-sm text-[#1B365D]">
              {Array.isArray(outputs)
                ? outputs.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <span className="font-mono text-xs font-bold mt-1" aria-hidden="true">
                        ■
                      </span>
                      <span>{item}</span>
                    </li>
                  ))
                : null}
            </ul>
          </Card>
        </div>

        <Card variant="flat" padding="sm" className="bg-[#F5F9FC] space-y-1.5">
          <p className="font-mono text-xs font-bold uppercase tracking-wider text-[#0D6862]">
            {t("placeholder.safeguardsHeading")}
          </p>
          <p className="font-sans text-sm text-[#1B365D]">{safeguard}</p>
        </Card>
      </ConversationLayout>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
        <Button variant="outline" size="md" onClick={() => navigate(prevRoute.path)}>
          ← {t("common.back")}: {t(`nav.stages.${prevRoute.i18nKey}.nav`)}
        </Button>

        {nextRoute ? (
          <Button variant="primary" size="md" onClick={() => navigate(nextRoute.path)}>
            {t("common.next")}: {t(`nav.stages.${nextRoute.i18nKey}.nav`)} →
          </Button>
        ) : (
          <Button variant="dark" size="md" onClick={() => navigate("/")}>
            {t("session.goToLanguageButton")}
          </Button>
        )}
      </div>
    </div>
  );
}
