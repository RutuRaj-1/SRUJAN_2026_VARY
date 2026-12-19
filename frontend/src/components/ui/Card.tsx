import type { HTMLAttributes, ReactNode } from "react";

export type CardVariant = "surface" | "cream" | "flat" | "outline" | "dark";
export type CardPadding = "none" | "sm" | "md" | "lg";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  padding?: CardPadding;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<CardVariant, string> = {
  surface: "bg-white border border-[#CAD9E4] shadow-[0_1px_3px_rgba(27,54,93,0.06)]",
  cream: "bg-[#F5F9FC] border border-[#CAD9E4]",
  flat: "bg-white border border-[#CAD9E4]",
  outline: "bg-transparent border border-[#CAD9E4]",
  dark: "bg-[#1B365D] text-white border border-[#1B365D]",
};

const PADDING_CLASSES: Record<CardPadding, string> = {
  none: "p-0",
  sm: "p-4",
  md: "p-5 sm:p-6",
  lg: "p-6 sm:p-8",
};

export function Card({
  variant = "surface",
  padding = "md",
  className = "",
  children,
  ...rest
}: CardProps) {
  return (
    <div
      className={`rounded-[14px] min-w-0 transition-colors ${VARIANT_CLASSES[variant]} ${PADDING_CLASSES[padding]} ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
}
