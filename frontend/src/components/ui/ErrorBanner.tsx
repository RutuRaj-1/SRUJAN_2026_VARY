import { Button } from "./Button";

interface ErrorBannerProps {
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  onDismiss?: () => void;
  dismissLabel?: string;
}

export function ErrorBanner({
  message,
  onRetry,
  retryLabel,
  onDismiss,
  dismissLabel,
}: ErrorBannerProps) {
  return (
    <div
      role="alert"
      className="border border-[#B91C1C]/40 bg-[#FEE2E2] text-[#B91C1C] rounded-[12px] shadow-sm p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      <div className="flex items-start gap-2.5 min-w-0">
        <span
          className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-[#B91C1C] text-white text-xs font-bold shrink-0 mt-0.5"
          aria-hidden="true"
        >
          !
        </span>
        <p className="font-sans text-sm sm:text-base font-semibold text-[#B91C1C] break-words">
          {message}
        </p>
      </div>

      {onRetry || onDismiss ? (
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {onRetry && retryLabel ? (
            <Button variant="danger" size="sm" onClick={onRetry}>
              {retryLabel}
            </Button>
          ) : null}
          {onDismiss && dismissLabel ? (
            <Button variant="outline" size="sm" onClick={onDismiss}>
              {dismissLabel}
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
