import { Geist_Mono, Gentium_Plus, Roboto_Slab, Space_Grotesk } from "next/font/google";

/**
 * The only place where typefaces are loaded. Each one does a job:
 *  - titles and the big number of a card: Space Grotesk, weight 600
 *  - the text of buttons: Roboto Slab, weight 500
 *  - everything else (body text, form fields, tables, chart axes): Gentium Plus, weight 400,
 *    and 700 for the few words that need emphasis, so that the browser never fakes a bold
 *
 * `globals.css` maps these CSS variables to the job tokens (`--family-title`, `--family-button`,
 * `--family-body`) and holds the weights. To change a typeface, change its loader here and, if the
 * name of its variable changes, the one line in `globals.css` that reads it. Components never name
 * a typeface or a weight.
 *
 * next/font downloads the fonts when the app is built and serves them from the same domain. It
 * needs literal options (no shared constant, no computed value). `latin` and `latin-ext` cover the accents of
 * Portuguese.
 */
export const titleFont = Space_Grotesk({
  variable: "--font-space-grotesk",
  subsets: ["latin", "latin-ext"],
  weight: "600",
  display: "swap",
});

export const buttonFont = Roboto_Slab({
  variable: "--font-roboto-slab",
  subsets: ["latin", "latin-ext"],
  weight: "500",
  display: "swap",
});

export const bodyFont = Gentium_Plus({
  variable: "--font-gentium-plus",
  subsets: ["latin", "latin-ext"],
  weight: ["400", "700"],
  display: "swap",
});

// Not used by any component today; kept because `--font-mono` of the Tailwind theme reads it.
export const monoFont = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

/** The class string for `<html>`: it only defines the CSS variables of the typefaces. */
export const fontVariables = [titleFont, buttonFont, bodyFont, monoFont]
  .map((font) => font.variable)
  .join(" ");
