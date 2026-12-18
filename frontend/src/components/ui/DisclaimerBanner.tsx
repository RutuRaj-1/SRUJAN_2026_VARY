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
      className={`bg-[#FFF4B5] border border-[#785300]/30 rounded-[12px] shadow-sm p-4 flex items-start gap-3 ${className}`}
    >
      <div
        className="w-8 h-8 shrink-0 rounded-[8px] bg-[#785300] text-white flex items-center justify-center font-mono font-bold text-sm"
        aria-hidden="true"
      >
        {icon ?? "!"}
      </div>
      <div className="min-w-0 space-y-1">
        <p className="font-sans text-sm sm:text-base font-bold uppercase tracking-wide text-[#785300]">
          {title}
        </p>
        <p className="font-sans text-sm sm:text-base text-[#1B365D] leading-relaxed">{body}</p>
      </div>
    </div>
  );
}
