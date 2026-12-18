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
  active: "bg-emerald-200 text-[#111111] border-2 border-black",
  prototype: "bg-[#FEF08A] text-[#111111] border-2 border-black",
  warning: "bg-[#EA580C] text-white border-2 border-black",
  error: "bg-[#B91C1C] text-white border-2 border-black",
  not_configured: "bg-[#E5E7EB] text-[#111111] border-2 border-black",
  neutral: "bg-[#E8E5DA] text-[#111111] border-2 border-black",
};

export function StatusBadge({
  tone = "neutral",
  size = "sm",
  className = "",
  children,
}: StatusBadgeProps) {
  const sizeClass = size === "sm" ? "text-xs px-2.5 py-0.5" : "text-sm px-3 py-1";

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-mono font-bold rounded-none tracking-wider uppercase select-none shadow-[1px_1px_0px_0px_#111111] whitespace-nowrap ${TONE_CLASSES[tone]} ${sizeClass} ${className}`}
    >
      <span aria-hidden="true" className="text-[0.65em] leading-none">
        ■
      </span>
      <span>{children}</span>
    </span>
  );
}
