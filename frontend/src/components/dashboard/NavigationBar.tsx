"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, Menu as MenuIcon, X } from "lucide-react";
import { getMenuItemsForRole, type MenuItem, type MenuSubLink } from "@/helpers/menuItems";
import { LanguageButton } from "@/components/common/LanguageButton";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

interface NavigationBarProps {
  role: string | null | undefined;
}

/**
 * The bar shows its items in a row from one width up, and a menu button below it. The row needs
 * about 1100 px for four to six items and about 1440 px for the seven items of an administrator
 * (measured in a browser, in both languages), so a bar with many items switches later. The classes
 * are written in full for each set, so that Tailwind finds them.
 */
const BAR_CLASSES = {
  /** Up to six items: the row from 1280 px, the word "Messenger" from 1280 px. */
  normal: {
    row: "hidden min-w-0 flex-1 items-center justify-center gap-1 xl:flex",
    language: "mr-2 hidden shrink-0 xl:block",
    logout: "xl:inline-flex",
    toggle: "xl:hidden",
    mobileMenu: "xl:hidden",
    wordmark: "hidden text-title font-title text-blue-700 xl:inline",
  },
  /** More than six items: the row from 1536 px, the word "Messenger" from 1600 px. */
  wide: {
    row: "hidden min-w-0 flex-1 items-center justify-center gap-1 2xl:flex",
    language: "mr-2 hidden shrink-0 2xl:block",
    logout: "2xl:inline-flex",
    toggle: "2xl:hidden",
    mobileMenu: "2xl:hidden",
    wordmark: "hidden text-title font-title text-blue-700 min-[1600px]:inline",
  },
} as const;

/** More items than this need the wide bar. */
const MAX_ITEMS_IN_NORMAL_BAR = 6;

interface SubLinkProps {
  sub: MenuSubLink;
  /** Classes of the entry, whatever it is. */
  layout: string;
  /** Classes added when it is a link. */
  linkClasses: string;
  onNavigate: () => void;
}

/** A sub-link of a grouped item: a link, or a Coming soon entry that is shown and is not a link. */
function SubLink({ sub, layout, linkClasses, onNavigate }: SubLinkProps) {
  const localePath = useLocalePath();
  const { common } = useDictionary();

  if (sub.comingSoon) {
    return (
      <span
        role="link"
        aria-disabled="true"
        aria-label={interpolate(common.comingSoonLabel, { name: sub.label })}
        className={`${layout} flex cursor-not-allowed items-center justify-between gap-3 text-neutral-500`}
      >
        {sub.label}
        <span className="rounded-full border border-neutral-300 bg-white px-2 text-caption text-neutral-500">
          {common.soon}
        </span>
      </span>
    );
  }

  return (
    <Link href={localePath(sub.href)} onClick={onNavigate} className={`${layout} ${linkClasses}`}>
      {sub.label}
    </Link>
  );
}

/** A single grouped item: label + dropdown with its two sub-links. Closes on outside click. */
function GroupedMenuButton({ item }: { item: Extract<MenuItem, { type: "grouped" }> }) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  const Icon = item.icon;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex shrink-0 cursor-pointer items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-button text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
      >
        <Icon className="h-4 w-4" />
        {item.label}
      </button>

      {open && (
        <div className="absolute left-1/2 top-full z-50 mt-1 w-max min-w-40 -translate-x-1/2 rounded-lg border border-neutral-200 bg-white p-1 shadow-lg">
          {item.subLinks.map((sub) => (
            <SubLink
              key={sub.href}
              sub={sub}
              layout="block whitespace-nowrap rounded-md px-3 py-2 text-button font-button"
              linkClasses="text-blue-900 hover:bg-blue-50"
              onNavigate={() => setOpen(false)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/** Mobile grouped item: tapping the main button toggles its sub-links (accordion). */
function MobileGroupedMenuItem({
  item,
  onNavigate,
}: {
  item: Extract<MenuItem, { type: "grouped" }>;
  onNavigate: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const GroupIcon = item.icon;

  return (
    <div className="mb-1 flex flex-col">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex cursor-pointer items-center justify-end gap-2 rounded-md px-4 py-2 text-right text-button text-blue-900 hover:bg-blue-100"
      >
        <ChevronDown
          className={`h-4 w-4 transition-transform duration-200 ${expanded ? "rotate-180" : ""}`}
        />
        <span className="flex items-center gap-2">
          <GroupIcon className="h-4 w-4" />
          {item.label}
        </span>
      </button>

      {expanded && (
        <div className="flex flex-col gap-1 pr-6">
          {item.subLinks.map((sub) => (
            <SubLink
              key={sub.href}
              sub={sub}
              layout="rounded-md px-4 py-2 text-right text-button font-button"
              linkClasses="text-blue-900 hover:bg-blue-100"
              onNavigate={onNavigate}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/** Role-aware dashboard top navigation bar. Mirrors `Menu`'s visual style. */
export function NavigationBar({ role }: NavigationBarProps) {
  const router = useRouter();
  const localePath = useLocalePath();
  const dictionary = useDictionary();
  const [isOpen, setIsOpen] = useState(false);
  const items = getMenuItemsForRole(role, dictionary);

  // The logout item is pinned to the far right (same margin as the logo); the rest
  // of the items are centered between the logo and it. Items are told apart by `id`, never by label.
  const centerItems = items.filter((item) => item.id !== "logout");
  const logoutItem = items.find((item) => item.id === "logout");
  const bar = BAR_CLASSES[centerItems.length > MAX_ITEMS_IN_NORMAL_BAR ? "wide" : "normal"];

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push(localePath("/login"));
  }

  return (
    <header className="sticky top-0 z-50 w-full border-b border-blue-100 bg-blue-50/95 shadow-sm backdrop-blur-md">
      <nav className="mx-auto flex items-center justify-between px-4 py-0">
        {/* Logo */}
        <Link href={localePath("/dashboard")} className="flex shrink-0 items-center gap-2 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded-md">
          <Image
            src="/kiola_logo.png"
            alt="Kiola Messenger"
            width={40}
            height={40}
            className="h-10 w-10 object-contain"
          />
          <span className={bar.wordmark}>
            Messenger
          </span>
        </Link>

        {/* Desktop items */}
        <div className={bar.row}>
          {centerItems.map((item) => {
            if (item.type === "grouped") {
              return <GroupedMenuButton key={item.id} item={item} />;
            }
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={localePath(item.href)}
                className="flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-button font-button text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </div>

        {/* Language selector, next to the logout button on desktop (on mobile it is inside the menu) */}
        <LanguageButton className={bar.language} />

        {/* Logout, pinned to the far right (desktop only), subtle red highlight (destructive/exit action) */}
        {logoutItem && (
          <button
            type="button"
            onClick={handleLogout}
            className={`hidden shrink-0 cursor-pointer items-center gap-2 whitespace-nowrap rounded-md border border-red-800 bg-transparent px-4 py-2 text-button text-red-800 transition-all duration-200 hover:border-red-900 hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2 ${bar.logout}`}
          >
            <logoutItem.icon className="h-4 w-4" />
            {logoutItem.label}
          </button>
        )}

        {/* Mobile toggle */}
        <button
          type="button"
          aria-label={dictionary.nav.openMenu}
          onClick={() => setIsOpen((open) => !open)}
          className={`flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg text-neutral-700 hover:bg-neutral-100 focus:outline-none focus:ring-2 focus:ring-blue-500 ${bar.toggle}`}
        >
          {isOpen ? <X className="h-6 w-6" /> : <MenuIcon className="h-6 w-6" />}
        </button>
      </nav>

      {/* Mobile menu */}
      {isOpen && (
        <div className={`flex flex-col gap-1 border-t border-neutral-100 bg-white px-4 py-4 shadow-lg ${bar.mobileMenu}`}>
          {centerItems.map((item) => {
            if (item.type === "grouped") {
              return (
                <MobileGroupedMenuItem
                  key={item.id}
                  item={item}
                  onNavigate={() => setIsOpen(false)}
                />
              );
            }
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={localePath(item.href)}
                onClick={() => setIsOpen(false)}
                className="mb-1 flex items-center justify-end gap-2 rounded-md px-4 py-3 text-right text-button font-button text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950"
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}

          <LanguageButton className="mb-1 self-end" />

          {logoutItem && (
            <button
              type="button"
              onClick={async () => {
                setIsOpen(false);
                await handleLogout();
              }}
              className="mb-1 flex cursor-pointer items-center justify-end gap-2 rounded-md border border-red-800 bg-transparent px-4 py-3 text-right text-button text-red-800 transition-all duration-200 hover:border-red-900 hover:bg-red-50"
            >
              <logoutItem.icon className="h-4 w-4" />
              {logoutItem.label}
            </button>
          )}
        </div>
      )}
    </header>
  );
}
