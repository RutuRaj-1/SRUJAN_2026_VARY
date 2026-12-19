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

  return (
    <div
      role="progressbar"
      aria-label={t("nav.progressLabel")}
      aria-valuemin={1}
      aria-valuemax={totalSteps}
      aria-valuenow={currentStep}
      className={`grid grid-cols-7 gap-1.5 ${compact ? "h-1.5" : "h-2"}`}
    >
      {JOURNEY_STAGES.map((stage) => {
        const isCompleted = stage.index < activeRoute.index;
        const isCurrent = stage.index === activeRoute.index;
        return (
          <div
            key={stage.stage}
            title={t(`nav.stages.${stage.i18nKey}.nav`)}
            className={`rounded-full transition-colors ${
              isCurrent
                ? "bg-[#0D6862]"
                : isCompleted
                  ? "bg-[#075A92]"
                  : "bg-[#CAD9E4]/65"
            }`}
          />
        );
      })}
    </div>
  );
}
