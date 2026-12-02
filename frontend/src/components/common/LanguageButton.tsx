"use client";

import { useRouter } from "next/navigation";
import { Globe } from "lucide-react";
import {
  LOCALE_TAGS,
  localePath,
  stripLocale,
  type Locale,
} from "@/lib/i18n/config";
import { saveLocale } from "@/lib/i18n/cookie";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary, useLocale } from "@/lib/i18n/I18nProvider";

interface LanguageButtonProps {
  className?: string;
}

/**
 * Language switch for the navigation bars. With two languages, the button offers the OTHER one:
 * on a Portuguese page it reads "English", on an English page it reads "Português", each written
 * in its own language. One click switches.
 *
 * It stores the choice in the `kiola_locale` cookie (the proxy reads it on the next visit) and
 * opens the same page, with the same query, under the other locale. The session is not touched.
 * The current URL is read from `window.location` when the user clicks, so the component needs no
 * `usePathname` or `useSearchParams` and no `Suspense` boundary.
 */
export function LanguageButton({ className = "" }: LanguageButtonProps) {
  const router = useRouter();
  const locale = useLocale();
  const dictionary = useDictionary();

  const target: Locale = locale === "pt" ? "en" : "pt";
  const targetName = dictionary.language[target];

  function handleClick() {
    saveLocale(target);

    const { pathname, search, hash } = window.location;
    router.push(
      `${localePath(target, stripLocale(pathname).path)}${search}${hash}`,
    );
  }

  // `className` positions the component (`hidden md:block`, `self-end`, margins), so it goes on a
  // wrapper. If it went on the button, `md:block` would replace the button's `flex`, and the icon
  // (an SVG, which Tailwind makes `display: block`) would fall above the text.
  return (
    <div className={className}>
      <button
        type="button"
        aria-label={interpolate(dictionary.language.switchTo, { language: targetName })}
        onClick={handleClick}
        className="flex cursor-pointer items-center gap-2 whitespace-nowrap rounded-md px-4 py-2 text-button text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
      >
        <Globe className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span lang={LOCALE_TAGS[target]}>{targetName}</span>
      </button>
    </div>
  );
}
