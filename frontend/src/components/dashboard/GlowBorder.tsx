// The radius of the card (`rounded-xl` is 0.75 rem, which is 12 px), so the dots follow its corners.
const RADIUS = 12;

// Both the faint line and the dots are the same rectangle with `pathLength` 100, so what a number
// means does not depend on the size of the card. The dots are dashes of no length with round ends:
// a dash pattern of period 25 gives four dots, and moving the offset by 25 (see `card-dots` in
// `globals.css`) brings the pattern back to where it started, so the loop has no jump.
const DOT_PATTERN = "0.001 24.999";

interface GlowBorderProps {
  /**
   * Seconds to move the dots ahead, so that the cards of a page do not all have their dots at
   * the same place at the same time.
   */
  delaySeconds?: number;
}

/**
 * A glowing border with four dots that run around it, for the dashboard cards. It is drawn over
 * the border of its parent, which has to be `relative` and rounded like `rounded-xl`.
 *
 * It is decoration: hidden from assistive technology, it takes no clicks, and the dots stop for
 * people who asked for less motion (the faint line stays).
 */
export function GlowBorder({ delaySeconds = 0 }: GlowBorderProps) {
  const shared = {
    x: 0,
    y: 0,
    width: "100%",
    height: "100%",
    rx: RADIUS,
    pathLength: 100,
    fill: "none",
  } as const;
  const moving = {
    ...shared,
    strokeLinecap: "round",
    strokeDasharray: DOT_PATTERN,
    style: { animationDelay: `-${delaySeconds}s` },
  } as const;

  return (
    <svg
      aria-hidden="true"
      focusable="false"
      data-glow-border
      className="pointer-events-none absolute inset-0 size-full overflow-visible"
    >
      <rect {...shared} strokeWidth={1.5} className="stroke-primary-light/30" />
      <g className="[filter:drop-shadow(0_0_3px_var(--color-primary-light))] motion-reduce:hidden">
        {/* The halo of each dot, wider and softer, and its bright core on top. */}
        <rect
          {...moving}
          strokeWidth={8}
          className="animate-card-dots stroke-primary-light/40 motion-reduce:animate-none"
        />
        <rect
          {...moving}
          strokeWidth={3.5}
          className="animate-card-dots stroke-white motion-reduce:animate-none"
        />
      </g>
    </svg>
  );
}

/**
 * A whole number of seconds from 0 to 9 taken from the text, always the same for the same text, so
 * a card keeps its place in the animation between renders and between the server and the browser.
 */
export function delayFor(text: string): number {
  let total = 0;
  for (const character of text) total += character.charCodeAt(0);
  return total % 10;
}
