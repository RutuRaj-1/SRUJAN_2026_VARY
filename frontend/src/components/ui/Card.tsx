import type { HTMLAttributes, ReactNode } from "react";

export type CardVariant = "surface" | "cream" | "flat" | "outline" | "dark";
export type CardPadding = "none" | "sm" | "md" | "lg";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  padding?: CardPadding;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<CardVariant, string> = {
  surface: "bg-white border-2 border-black shadow-[3px_3px_0px_0px_#111111]",
  cream: "bg-[#E8E5DA] border-2 border-black shadow-[3px_3px_0px_0px_#111111]",
  flat: "bg-white border-2 border-black",
  outline: "bg-transparent border-2 border-black",
  dark: "bg-[#111111] text-white border-2 border-black shadow-[3px_3px_0px_0px_#111111]",
};

const PADDING_CLASSES: Record<CardPadding, string> = {
  none: "p-0",
  sm: "p-4",
  md: "p-6",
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
      className={`rounded-none transition-all ${VARIANT_CLASSES[variant]} ${PADDING_CLASSES[padding]} ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
}
