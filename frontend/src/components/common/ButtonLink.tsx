import Link from "next/link";
import type { ComponentProps } from "react";
import { buttonClassName, type ButtonSize, type ButtonVariant } from "./buttonStyles";

interface ButtonLinkProps extends Omit<ComponentProps<typeof Link>, "className"> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
}

/**
 * A link that looks like a `Button`. Use it to go to a page, so that the markup is a link and not
 * a button inside a link. It is a Server Component, like `Link`.
 */
export function ButtonLink({
  variant = "primary",
  size = "default",
  className = "",
  ...rest
}: ButtonLinkProps) {
  return <Link {...rest} className={buttonClassName(variant, size, className, { asLink: true })} />;
}
