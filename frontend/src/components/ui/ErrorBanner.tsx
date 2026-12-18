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
      className="border-2 border-black bg-red-100 text-black shadow-[3px_3px_0px_0px_#111111] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      <div className="flex items-start gap-2.5 min-w-0">
        <span
          className="font-mono font-black text-[#B91C1C] shrink-0"
          aria-hidden="true"
        >
          ■
        </span>
        <p className="font-mono text-xs sm:text-sm font-bold text-[#991B1B] break-words">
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
