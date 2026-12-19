import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "outline"
  | "ghost"
  | "danger"
  | "dark";

export type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-[#075A92] text-white border border-[#075A92] shadow-sm hover:bg-[#064A79]",
  secondary:
    "bg-[#E3F2FD] text-[#1B365D] border border-[#CAD9E4] shadow-sm hover:bg-[#D4EBFB] hover:border-[#94CAF0]",
  outline:
    "border border-[#CAD9E4] text-[#1B365D] bg-white shadow-sm hover:bg-[#E3F2FD] hover:border-[#075A92]",
  ghost:
    "text-[#1B365D] hover:bg-[#E3F2FD] hover:text-[#075A92] border border-transparent",
  danger:
    "bg-[#B91C1C] text-white border border-[#B91C1C] shadow-sm hover:bg-[#991B1B]",
  dark:
    "bg-[#1B365D] text-white border border-[#1B365D] shadow-sm hover:bg-[#132846]",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "min-h-[44px] text-sm px-4 py-2 gap-1.5",
  md: "min-h-[48px] text-base px-5 py-2.5 gap-2",
  lg: "min-h-[52px] text-base sm:text-lg px-6 py-3 gap-2.5",
};

export function Button({
  variant = "primary",
  size = "md",
  isLoading = false,
  type = "button",
  disabled,
  className = "",
  children,
  ...rest
}: ButtonProps) {
  const isDisabled = Boolean(disabled || isLoading);

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={isLoading || undefined}
      className={`inline-flex items-center justify-center font-sans font-semibold transition-colors duration-150 rounded-[12px] min-w-0 focus:outline-none focus:ring-2 focus:ring-[#94CAF0] focus:ring-offset-1 disabled:opacity-45 disabled:cursor-not-allowed disabled:shadow-none select-none active:scale-[0.99] ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {isLoading ? (
        <svg
          className="h-4 w-4 animate-spin shrink-0"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="2.5" strokeOpacity="0.28" />
          <path d="M12 3a9 9 0 0 1 9 9" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      ) : null}
      <span>{children}</span>
    </button>
  );
}
