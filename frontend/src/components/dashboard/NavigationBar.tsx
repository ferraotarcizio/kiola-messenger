"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, Menu as MenuIcon, X } from "lucide-react";
import { getMenuItemsForRole, type MenuItem } from "@/helpers/menuItems";

interface NavigationBarProps {
  role: string | null | undefined;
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
        className="flex cursor-pointer items-center gap-2 rounded-md px-4 py-2 text-base font-bold text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
      >
        <Icon className="h-4 w-4" />
        {item.label}
      </button>

      {open && (
        <div className="absolute left-1/2 top-full z-50 mt-1 w-40 -translate-x-1/2 rounded-lg border border-neutral-200 bg-white p-1 shadow-lg">
          {item.subLinks.map((sub) => (
            <Link
              key={sub.href}
              href={sub.href}
              onClick={() => setOpen(false)}
              className="block rounded-md px-3 py-2 text-sm font-medium text-blue-900 hover:bg-blue-50"
            >
              {sub.label}
            </Link>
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
        className="flex cursor-pointer items-center justify-end gap-2 rounded-md px-4 py-2 text-right text-base font-bold text-blue-900 hover:bg-blue-100"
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
            <Link
              key={sub.href}
              href={sub.href}
              onClick={onNavigate}
              className="rounded-md px-4 py-2 text-right text-sm font-medium text-blue-900 hover:bg-blue-100"
            >
              {sub.label}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/** Role-aware dashboard top navigation bar. Mirrors `Menu`'s visual style. */
export function NavigationBar({ role }: NavigationBarProps) {
  const router = useRouter();
  const [isOpen, setIsOpen] = useState(false);
  const items = getMenuItemsForRole(role);

  // "Sair" is pinned to the far right (same margin as the logo); the rest
  // of the items are centered between the logo and "Sair".
  const centerItems = items.filter((item) => item.label !== "Sair");
  const logoutItem = items.find((item) => item.label === "Sair");

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
  }

  return (
    <header className="sticky top-0 z-50 w-full border-b border-blue-100 bg-blue-50/95 shadow-sm backdrop-blur-md">
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-4 py-0">
        {/* Logo */}
        <Link href="/dashboard" className="flex items-center gap-2 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded-md">
          <Image
            src="/kiola_logo.png"
            alt="Kiola Messenger"
            width={40}
            height={40}
            className="h-10 w-10 object-contain"
          />
          <span className="hidden text-xl font-bold text-blue-700 md:inline">
            Messenger
          </span>
        </Link>

        {/* Desktop items */}
        <div className="hidden flex-1 items-center justify-center gap-1 md:flex">
          {centerItems.map((item) => {
            if (item.type === "grouped") {
              return <GroupedMenuButton key={item.label} item={item} />;
            }
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className="flex items-center gap-2 rounded-md px-4 py-2 text-base font-bold text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </div>

        {/* "Sair", pinned to the far right (desktop only), subtle red highlight (destructive/exit action) */}
        {logoutItem && (
          <button
            type="button"
            onClick={handleLogout}
            className="hidden cursor-pointer items-center gap-2 rounded-md border border-red-800 bg-transparent px-5 py-2 text-base font-semibold text-red-800 transition-all duration-200 hover:border-red-900 hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2 md:inline-flex"
          >
            <logoutItem.icon className="h-4 w-4" />
            {logoutItem.label}
          </button>
        )}

        {/* Mobile toggle */}
        <button
          type="button"
          aria-label="Abrir menu"
          onClick={() => setIsOpen((open) => !open)}
          className="flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg text-neutral-700 hover:bg-neutral-100 focus:outline-none focus:ring-2 focus:ring-blue-500 md:hidden"
        >
          {isOpen ? <X className="h-6 w-6" /> : <MenuIcon className="h-6 w-6" />}
        </button>
      </nav>

      {/* Mobile menu */}
      {isOpen && (
        <div className="flex flex-col gap-1 border-t border-neutral-100 bg-white px-4 py-4 shadow-lg md:hidden">
          {centerItems.map((item) => {
            if (item.type === "grouped") {
              return (
                <MobileGroupedMenuItem
                  key={item.label}
                  item={item}
                  onNavigate={() => setIsOpen(false)}
                />
              );
            }
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setIsOpen(false)}
                className="mb-1 flex items-center justify-end gap-2 rounded-md px-4 py-3 text-right text-base font-bold text-blue-900 transition-all duration-200 hover:bg-blue-100 hover:text-blue-950"
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}

          {logoutItem && (
            <button
              type="button"
              onClick={async () => {
                setIsOpen(false);
                await handleLogout();
              }}
              className="mb-1 flex cursor-pointer items-center justify-end gap-2 rounded-md border border-red-800 bg-transparent px-4 py-3 text-right text-base font-semibold text-red-800 transition-all duration-200 hover:border-red-900 hover:bg-red-50"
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
