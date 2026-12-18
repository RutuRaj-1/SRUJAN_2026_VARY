import { useTranslation } from "react-i18next";

import type { PwaLifecycleState } from "../../state/usePwaLifecycle";
import { Button } from "../ui/Button";

interface PwaStatusBarProps {
  pwa: PwaLifecycleState;
  onRetryConnectivity: () => void;
}

export function PwaStatusBar({ pwa, onRetryConnectivity }: PwaStatusBarProps) {
  const { t } = useTranslation();

  if (pwa.isOnline && !pwa.needRefresh) {
    return null;
  }

  return (
    <div className="space-y-2.5" aria-live="polite">
      {!pwa.isOnline ? (
        <div
          role="status"
          className="rounded-[12px] border border-[#785300]/35 bg-[#FFF4B5] px-3.5 sm:px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 shadow-sm"
        >
          <div className="space-y-0.5 min-w-0">
            <p className="font-sans text-sm font-bold text-[#785300]">
              ! {t("pwa.offlineBannerTitle")}
            </p>
            <p className="font-sans text-xs sm:text-sm text-[#1B365D] leading-snug">
              {t("pwa.offlineBannerBody")}
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={onRetryConnectivity}
            className="w-full sm:w-auto shrink-0"
          >
            {t("pwa.retryConnection")}
          </Button>
        </div>
      ) : null}

      {pwa.needRefresh ? (
        <div
          role="status"
          className="rounded-[12px] border border-[#075A92]/35 bg-[#E3F2FD] px-3.5 sm:px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 shadow-sm"
        >
          <div className="space-y-0.5 min-w-0">
            <p className="font-sans text-sm font-bold text-[#075A92]">
              ↻ {t("pwa.updateAvailableTitle")}
            </p>
            <p className="font-sans text-xs sm:text-sm text-[#1B365D] leading-snug">
              {t("pwa.updateAvailableBody")}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Button
              variant="primary"
              size="sm"
              isLoading={pwa.applyingUpdate}
              onClick={() => void pwa.applyAppUpdate()}
              className="flex-1 sm:flex-initial"
            >
              {t("pwa.updateNowBtn")}
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={pwa.dismissUpdate}
              className="flex-1 sm:flex-initial"
            >
              {t("pwa.dismissUpdateBtn")}
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
