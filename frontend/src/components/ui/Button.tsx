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
    "bg-[#0D6862] text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#094F4A]",
  secondary:
    "bg-[#E8E5DA] text-black border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#DCD8CD]",
  outline:
    "border-2 border-black text-black bg-white shadow-[2px_2px_0px_0px_#111111] hover:bg-[#F4F3EE]",
  ghost:
    "text-black hover:bg-black hover:text-white border-2 border-transparent hover:border-black",
  danger:
    "bg-[#B91C1C] text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#991B1B]",
  dark:
    "bg-[#111111] text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#262626]",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "text-xs sm:text-sm px-3.5 py-1.5 gap-1.5",
  md: "text-sm sm:text-base px-4 py-2 gap-2",
  lg: "text-base px-6 py-3 gap-2.5",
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
      className={`inline-flex items-center justify-center font-mono font-bold tracking-wider uppercase transition-all duration-100 rounded-none focus:outline-none focus:ring-2 focus:ring-black focus:ring-offset-1 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none select-none active:translate-x-[2px] active:translate-y-[2px] active:shadow-none ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {isLoading ? (
        <svg
          className="h-4 w-4 animate-spin shrink-0"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
        >
          <rect x="3" y="3" width="18" height="18" stroke="currentColor" strokeWidth="2.5" opacity="0.35" />
          <path d="M12 3h9v9" stroke="currentColor" strokeWidth="2.5" />
        </svg>
      ) : null}
      <span>{children}</span>
    </button>
  );
}
