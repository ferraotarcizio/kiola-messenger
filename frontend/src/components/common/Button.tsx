"use client";

import { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonVariant = "primary" | "text" | "action";
type ButtonSize = "default" | "small";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  /** `small` is for a secondary button next to a main one, such as "Forgot my password". */
  size?: ButtonSize;
  loading?: boolean;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-primary text-white shadow-sm shadow-primary/30 hover:bg-primary-dark hover:shadow-md hover:shadow-primary/40 active:scale-[0.98] disabled:bg-neutral-300 disabled:text-neutral-500 disabled:shadow-none",
  text: "bg-transparent text-primary hover:bg-primary/5 disabled:text-neutral-300",
  action:
    "bg-neutral-100 text-secondary hover:bg-neutral-300 active:scale-[0.98] disabled:bg-neutral-50 disabled:text-neutral-300",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  default: "min-h-10 px-4 py-1 text-button",
  small: "min-h-8 px-3 py-0.5 text-caption",
};

function Spinner() {
  return (
    <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path
        className="opacity-90"
        fill="currentColor"
        d="M4 12a8 8 0 0 1 8-8V0C5.373 0 0 5.373 0 12h4Z"
      />
    </svg>
  );
}

/** Shared button component. Use `variant` instead of creating separate button components. */
export function Button({
  variant = "primary",
  size = "default",
  loading = false,
  disabled,
  children,
  className = "",
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg transition-all duration-150 cursor-pointer disabled:cursor-not-allowed ${SIZE_CLASSES[size]} ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {loading && <Spinner />}
      {children}
    </button>
  );
}
