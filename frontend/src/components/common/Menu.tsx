"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { Menu as MenuIcon, X, type LucideIcon } from "lucide-react";
import { LanguageButton } from "@/components/common/LanguageButton";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

export interface MenuLink {
  label: string;
  href: string;
  highlight?: boolean;
  icon?: LucideIcon;
}

interface MenuProps {
  links: MenuLink[];
}

/** Reusable top navigation bar: logo on the left, links centered, collapses to a hamburger on mobile. */
export function Menu({ links }: MenuProps) {
  const [isOpen, setIsOpen] = useState(false);
  const localePath = useLocalePath();
  const dictionary = useDictionary();

  return (
    <header className="sticky top-0 z-50 w-full border-b border-blue-100 bg-blue-50/95 shadow-sm backdrop-blur-md">
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-4 py-0">
        {/* Logo */}
        <Link href={localePath("/login")} className="flex items-center gap-2 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded-md">
          <Image
            src="/kiola_logo.png"
            alt="Kiola Messenger"
            width={40}
            height={40}
            className="h-10 w-10 object-contain"
          />
          <span className="hidden text-title font-title text-blue-700 md:inline">
            Messenger
          </span>
        </Link>

        {/* Desktop links */}
        <div className="hidden flex-1 items-center justify-center gap-1 md:flex">
          {links.map((link) => {
            const Icon = link.icon;
            return link.highlight ? (
              <Link
                key={link.href}
                href={localePath(link.href)}
                className="flex items-center gap-2 rounded-md border border-blue-300 bg-blue-50 px-5 py-2 text-button font-button text-blue-700 transition-all duration-200 hover:bg-blue-100 hover:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
              >
                {Icon && <Icon className="h-4 w-4" />}
                {link.label}
              </Link>
            ) : (
              <Link
                key={link.href}
                href={localePath(link.href)}
                className="flex items-center gap-2 rounded-md px-4 py-2 text-button font-button text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
              >
                {Icon && <Icon className="h-4 w-4" />}
                {link.label}
              </Link>
            );
          })}
        </div>

        {/* Language selector (desktop; on mobile it is inside the menu) */}
        <LanguageButton className="hidden md:block" />

        {/* Mobile toggle */}
        <button
          type="button"
          aria-label={dictionary.nav.openMenu}
          onClick={() => setIsOpen((open) => !open)}
          className="flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg text-neutral-700 hover:bg-neutral-100 focus:outline-none focus:ring-2 focus:ring-blue-500 md:hidden"
        >
          {isOpen ? <X className="h-6 w-6" /> : <MenuIcon className="h-6 w-6" />}
        </button>
      </nav>

      {/* Mobile menu */}
      {isOpen && (
        <div className="flex flex-col gap-1 border-t border-neutral-100 bg-white px-4 py-4 shadow-lg md:hidden">
          {links.map((link, index) => {
            const Icon = link.icon;
            return (
              <Link
                key={link.href}
                href={localePath(link.href)}
                onClick={() => setIsOpen(false)}
                className={`
                flex items-center justify-center gap-2 rounded-md px-4 py-3 text-center text-button font-button transition-all duration-200
                ${link.highlight 
                  ? "bg-blue-50 border border-blue-300 text-blue-700 hover:bg-blue-100" 
                  : "text-blue-900 hover:bg-blue-100 hover:text-blue-950"
                }
                ${index === links.length - 1 ? "mb-1" : "mb-1"}
              `}
              >
                {Icon && <Icon className="h-4 w-4" />}
                {link.label}
              </Link>
            );
          })}

          <LanguageButton className="self-center" />
        </div>
      )}
    </header>
  );
}
