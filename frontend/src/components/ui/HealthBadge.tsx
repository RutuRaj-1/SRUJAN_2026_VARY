import { useTranslation } from "react-i18next";

import type { HealthResponse } from "../../types/health";

interface HealthBadgeProps {
  health: HealthResponse | null;
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
}

export function HealthBadge({ health, loading, error, onRetry }: HealthBadgeProps) {
  const { t } = useTranslation();

  if (loading && !health) {
    return (
      <span
        className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-sans font-semibold rounded-[10px] border border-[#CAD9E4] bg-[#E3F2FD] text-[#1B365D] shadow-sm animate-pulse whitespace-nowrap shrink-0"
        aria-live="polite"
      >
        <span className="inline-block w-2 h-2 rounded-full bg-[#075A92]" aria-hidden="true" />
        <span>{t("health.checking")}</span>
      </span>
    );
  }

  if (error || !health) {
    return (
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-sans font-semibold rounded-[10px] border border-[#785300]/40 bg-[#FFF4B5] text-[#785300] shadow-sm hover:bg-[#FEF08A] whitespace-nowrap shrink-0"
        title={t("health.retry")}
      >
        <span className="inline-block w-2 h-2 rounded-full bg-[#B91C1C]" aria-hidden="true" />
        <span>{t("health.offline")}</span>
      </button>
    );
  }

  const fsState = health.dependencies.firestore_state;

  return (
    <button
      type="button"
      onClick={onRetry}
      className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-sans font-semibold rounded-[10px] border border-[#0D6862]/40 bg-[#A8E6DB]/60 text-[#0D6862] shadow-sm hover:bg-[#A8E6DB]/80 whitespace-nowrap shrink-0"
      title={`${t("health.firestore")}: ${t(`health.states.${fsState}`)}`}
    >
      <span className="inline-block w-2 h-2 rounded-full bg-[#0D6862]" aria-hidden="true" />
      <span>{t("health.connected")}</span>
      <span className="bg-[#1B365D] text-white px-2 py-0.5 rounded-[6px] text-[11px] font-mono">
        v{health.version}
      </span>
    </button>
  );
}
