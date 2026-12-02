import { notFound } from "next/navigation";

/**
 * Catches every address under a locale that no other page matches, so that it shows
 * `not-found.tsx` inside the layout of the language (with the menu, the dictionary and the right
 * `<html lang>`). Next.js 16 documents `notFound()` as the way to render a `not-found` file, and
 * a root layout with a dynamic segment has no other place for an unmatched address to land.
 * Specific pages always win over this one.
 */
export default function UnmatchedPage(): never {
  notFound();
}
