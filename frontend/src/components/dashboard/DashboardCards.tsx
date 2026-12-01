import type { ReactNode } from "react";

interface DashboardCardsProps {
  /** Names the block for screen readers. With it the container is a `section`, without it a `div`. */
  ariaLabel?: string;
  /** Added to the classes of the container. */
  className?: string;
  children: ReactNode;
}

/**
 * The block that holds the dashboard cards. It only lays them out and knows nothing about them.
 *
 * Width: 60% of the available width from 1024 px, 85% from 768 px, and 99.6% below that with a
 * margin of 0.2% on each side. Columns: 1, then 2 from 768 px, then 4 from 1024 px. A card takes
 * one column unless the page that renders it gives it a `className` such as `md:col-span-2`.
 */
export function DashboardCards({ ariaLabel, className = "", children }: DashboardCardsProps) {
  const classes = `mx-[0.2%] grid w-[99.6%] grid-cols-1 gap-4 md:mx-auto md:w-[85%] md:grid-cols-2 lg:w-[60%] lg:grid-cols-4 ${className}`;
  if (ariaLabel) {
    return (
      <section aria-label={ariaLabel} className={classes}>
        {children}
      </section>
    );
  }
  return <div className={classes}>{children}</div>;
}
