"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { Menu as MenuIcon, X, type LucideIcon } from "lucide-react";
import { LanguageButton } from "@/components/common/LanguageButton";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

export interface MenuLink {
  label: string;
  /** A path without a locale, an anchor of the home page (`#features`), or a full URL (`external`). */
  href: string;
  highlight?: boolean;
  icon?: LucideIcon;
  /** The link leaves the site: it opens in a new tab and gets no locale. */
  external?: boolean;
  /** Planned and not built yet: shown with a "Soon" label, never a link. */
  comingSoon?: boolean;
}

interface MenuProps {
  links: MenuLink[];
}

const DESKTOP_CLASSES = {
  base: "flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md px-4 py-2 text-button font-button transition-all duration-200",
  link: "text-blue-900 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2",
  highlight:
    "border border-blue-300 bg-blue-50 px-5 text-blue-700 hover:border-blue-400 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2",
};

const MOBILE_CLASSES = {
  base: "mb-1 flex items-center justify-center gap-2 rounded-md px-4 py-3 text-center text-button font-button transition-all duration-200",
  link: "text-blue-900 hover:bg-blue-100 hover:text-blue-950",
  highlight: "border border-blue-300 bg-blue-50 text-blue-700 hover:bg-blue-100",
};

interface MenuEntryProps {
  link: MenuLink;
  variant: "desktop" | "mobile";
  onNavigate?: () => void;
}

/** One entry of the bar: a link, an external link, or a Coming soon item that is not a link. */
function MenuEntry({ link, variant, onNavigate }: MenuEntryProps) {
  const localePath = useLocalePath();
  const { common } = useDictionary();
  const Icon = link.icon;
  const classes = variant === "desktop" ? DESKTOP_CLASSES : MOBILE_CLASSES;
  const icon = Icon && <Icon className="h-4 w-4" aria-hidden="true" />;

  if (link.comingSoon) {
    return (
      <span
        role="link"
        aria-disabled="true"
        aria-label={interpolate(common.comingSoonLabel, { name: link.label })}
        className={`${classes.base} cursor-not-allowed text-neutral-500`}
      >
        {icon}
        {link.label}
        <span className="shrink-0 whitespace-nowrap rounded-full border border-neutral-300 bg-white px-2 text-caption text-neutral-500">
          {common.soon}
        </span>
      </span>
    );
  }

  const className = `${classes.base} ${link.highlight ? classes.highlight : classes.link}`;

  if (link.external) {
    return (
      <a
        href={link.href}
        target="_blank"
        rel="noopener noreferrer"
        onClick={onNavigate}
        className={className}
      >
        {icon}
        {link.label}
      </a>
    );
  }

  // An anchor belongs to the home page, so it works from every public page.
  const href = link.href.startsWith("#") ? `${localePath("/")}${link.href}` : localePath(link.href);

  return (
    <Link href={href} onClick={onNavigate} className={className}>
      {icon}
      {link.label}
    </Link>
  );
}

/** Reusable top navigation bar: logo on the left, links centered, collapses to a hamburger on mobile. */
export function Menu({ links }: MenuProps) {
  const [isOpen, setIsOpen] = useState(false);
  const localePath = useLocalePath();
  const dictionary = useDictionary();

  return (
    <header className="sticky top-0 z-50 w-full border-b border-blue-100 bg-blue-50/95 shadow-sm backdrop-blur-md">
      <nav className="mx-auto flex max-w-[96rem] items-center justify-between px-4 py-0">
        {/* Logo: leads to the home page */}
        <Link
          href={localePath("/")}
          className="flex shrink-0 items-center gap-2 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <Image
            src="/kiola_logo.png"
            alt="Kiola Messenger"
            width={40}
            height={40}
            className="h-10 w-10 object-contain"
          />
          <span className="hidden text-title font-title text-blue-700 min-[1536px]:inline">Messenger</span>
        </Link>

        {/* Desktop links */}
        <div className="hidden min-w-0 flex-1 items-center justify-center gap-1 xl:flex">
          {links.map((link) => (
            <MenuEntry key={link.href} link={link} variant="desktop" />
          ))}
        </div>

        {/* Language selector (desktop; on mobile it is inside the menu) */}
        <LanguageButton className="hidden shrink-0 xl:block" />

        {/* Mobile toggle */}
        <button
          type="button"
          aria-label={dictionary.nav.openMenu}
          onClick={() => setIsOpen((open) => !open)}
          className="flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg text-neutral-700 hover:bg-neutral-100 focus:outline-none focus:ring-2 focus:ring-blue-500 xl:hidden"
        >
          {isOpen ? <X className="h-6 w-6" /> : <MenuIcon className="h-6 w-6" />}
        </button>
      </nav>

      {/* Mobile menu */}
      {isOpen && (
        <div className="flex flex-col gap-1 border-t border-neutral-100 bg-white px-4 py-4 shadow-lg xl:hidden">
          {links.map((link) => (
            <MenuEntry
              key={link.href}
              link={link}
              variant="mobile"
              onNavigate={() => setIsOpen(false)}
            />
          ))}

          <LanguageButton className="self-center" />
        </div>
      )}
    </header>
  );
}
