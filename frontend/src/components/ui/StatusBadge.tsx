import type { ReactNode } from "react";

export type StatusTone =
  | "active"
  | "prototype"
  | "warning"
  | "error"
  | "not_configured"
  | "neutral";

interface StatusBadgeProps {
  tone?: StatusTone;
  size?: "sm" | "md";
  className?: string;
  children: ReactNode;
}

const TONE_CLASSES: Record<StatusTone, string> = {
  active: "bg-[#A8E6DB]/60 text-[#0D6862] border border-[#0D6862]/40",
  prototype: "bg-[#FFF4B5] text-[#785300] border border-[#785300]/35",
  warning: "bg-[#FFF4B5] text-[#785300] border border-[#785300]/50",
  error: "bg-[#FEE2E2] text-[#B91C1C] border border-[#B91C1C]/40",
  not_configured: "bg-[#F5F9FC] text-[#475569] border border-[#CAD9E4]",
  neutral: "bg-[#E3F2FD] text-[#1B365D] border border-[#CAD9E4]",
};

export function StatusBadge({
  tone = "neutral",
  size = "sm",
  className = "",
  children,
}: StatusBadgeProps) {
  const sizeClass = size === "sm" ? "text-xs px-3 py-1" : "text-sm px-3.5 py-1.5";

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-sans font-semibold rounded-[10px] tracking-wide select-none whitespace-nowrap ${TONE_CLASSES[tone]} ${sizeClass} ${className}`}
    >
      <span aria-hidden="true" className="text-[0.65em] leading-none">
        ■
      </span>
      <span>{children}</span>
    </span>
  );
}
