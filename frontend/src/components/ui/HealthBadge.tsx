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
        className="inline-flex items-center gap-2 px-2.5 py-1 text-xs font-mono font-bold uppercase border-2 border-black bg-neutral-200 text-black shadow-[2px_2px_0px_0px_#111111] animate-pulse whitespace-nowrap shrink-0"
        aria-live="polite"
      >
        <span className="inline-block w-2 h-2 bg-black" aria-hidden="true" />
        <span>{t("health.checking")}</span>
      </span>
    );
  }

  if (error || !health) {
    return (
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-2 px-2.5 py-1 text-xs font-mono font-bold uppercase border-2 border-black bg-amber-200 text-black shadow-[2px_2px_0px_0px_#111111] hover:bg-amber-300 whitespace-nowrap shrink-0"
        title={t("health.retry")}
      >
        <span className="inline-block w-2 h-2 bg-[#B91C1C]" aria-hidden="true" />
        <span>{t("health.offline")}</span>
      </button>
    );
  }

  const fsState = health.dependencies.firestore_state;

  return (
    <button
      type="button"
      onClick={onRetry}
      className="inline-flex items-center gap-2 px-2.5 py-1 text-xs font-mono font-bold uppercase border-2 border-black bg-emerald-200 text-black shadow-[2px_2px_0px_0px_#111111] hover:bg-emerald-300 whitespace-nowrap shrink-0"
      title={`${t("health.firestore")}: ${t(`health.states.${fsState}`)}`}
    >
      <span className="inline-block w-2 h-2 bg-[#15803D]" aria-hidden="true" />
      <span>{t("health.connected")}</span>
      <span className="bg-black text-white px-1.5 py-0.5 text-[10px]">
        v{health.version}
      </span>
    </button>
  );
}
