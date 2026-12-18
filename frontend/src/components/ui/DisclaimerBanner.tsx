import type { ReactNode } from "react";

interface DisclaimerBannerProps {
  title: string;
  body: string;
  icon?: ReactNode;
  className?: string;
}

export function DisclaimerBanner({
  title,
  body,
  icon,
  className = "",
}: DisclaimerBannerProps) {
  return (
    <div
      role="note"
      className={`bg-amber-100 border-2 border-black rounded-none shadow-[3px_3px_0px_0px_#111111] p-4 flex items-start gap-3 ${className}`}
    >
      <div
        className="w-8 h-8 shrink-0 bg-black text-amber-200 border border-black flex items-center justify-center font-mono font-bold text-sm"
        aria-hidden="true"
      >
        {icon ?? "!"}
      </div>
      <div className="min-w-0 space-y-1">
        <p className="font-mono text-xs sm:text-sm font-bold uppercase tracking-wider text-black">
          {title}
        </p>
        <p className="font-sans text-sm text-[#222222] leading-relaxed">{body}</p>
      </div>
    </div>
  );
}
