/**
 * The look of a button, in one place. `Button` (a `<button>`) and `ButtonLink` (a link that looks
 * like one) both use it, so they never drift apart. This module has no "use client", so a Server
 * Component can import it too.
 *
 * `button` elements get their typeface and weight from the base layer of `globals.css`; a link
 * does not, so `buttonClassName` adds `font-button` (the same family and weight).
 */

export type ButtonVariant = "primary" | "text" | "action";
export type ButtonSize = "default" | "small";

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

const BASE_CLASSES =
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg transition-all duration-150 cursor-pointer disabled:cursor-not-allowed";

export function buttonClassName(
  variant: ButtonVariant,
  size: ButtonSize,
  extra = "",
  { asLink = false }: { asLink?: boolean } = {},
): string {
  return [BASE_CLASSES, asLink ? "font-button" : "", SIZE_CLASSES[size], VARIANT_CLASSES[variant], extra]
    .filter(Boolean)
    .join(" ");
}
