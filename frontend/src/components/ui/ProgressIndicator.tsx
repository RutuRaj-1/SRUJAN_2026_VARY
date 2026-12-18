import { useTranslation } from "react-i18next";

import { getStageByKey, JOURNEY_STAGES } from "../../state/routes";
import type { WorkflowStage } from "../../types/enums";

interface ProgressIndicatorProps {
  currentStage: WorkflowStage;
  compact?: boolean;
}

export function ProgressIndicator({
  currentStage,
  compact = false,
}: ProgressIndicatorProps) {
  const { t } = useTranslation();
  const activeRoute = getStageByKey(currentStage);
  const currentStep = activeRoute.index + 1;
  const totalSteps = JOURNEY_STAGES.length;
  const percent = Math.round((currentStep / totalSteps) * 100);

  return (
    <div className="space-y-1.5 min-w-0">
      <div className="flex items-center justify-between gap-2 text-xs sm:text-sm font-sans font-semibold">
        <span className="text-[#475569]">{t("nav.progressLabel")}</span>
        <span className="text-[#1B365D]">
          {t("nav.stageCounter", { current: currentStep, total: totalSteps })} ({percent}%)
        </span>
      </div>

      <div
        role="progressbar"
        aria-label={t("nav.progressLabel")}
        aria-valuemin={1}
        aria-valuemax={totalSteps}
        aria-valuenow={currentStep}
        className={`grid grid-cols-7 gap-1.5 ${compact ? "h-2" : "h-2.5"}`}
      >
        {JOURNEY_STAGES.map((stage) => {
          const isCompleted = stage.index < activeRoute.index;
          const isCurrent = stage.index === activeRoute.index;
          return (
            <div
              key={stage.stage}
              title={t(`nav.stages.${stage.i18nKey}.nav`)}
              className={`rounded-full border transition-colors ${
                isCurrent
                  ? "bg-[#0D6862] border-[#0D6862]"
                  : isCompleted
                    ? "bg-[#075A92] border-[#075A92]"
                    : "bg-[#F5F9FC] border-[#CAD9E4]"
              }`}
            />
          );
        })}
      </div>
    </div>
  );
}
