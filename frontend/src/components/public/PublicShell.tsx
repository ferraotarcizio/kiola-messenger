"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { Menu } from "@/components/common/Menu";
import { getPublicMenuLinks, type PublicMenuAction } from "@/helpers/publicMenuLinks";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

const COPYRIGHT_YEAR = 2026;

interface PublicShellProps {
  /** The highlighted button at the end of the menu. */
  action: PublicMenuAction;
  children: ReactNode;
}

/**
 * The frame of the public pages (home, Terms, Privacy, not found): the public menu on top and a
 * footer with the legal links. It is a Client Component because the menu receives icon
 * components, which a Server Component cannot hand over. The page content stays on the server.
 */
export function PublicShell({ action, children }: PublicShellProps) {
  const dictionary = useDictionary();
  const localePath = useLocalePath();
  const { footer } = dictionary;

  return (
    <div className="flex min-h-screen w-full flex-col">
      <Menu links={getPublicMenuLinks(dictionary, action)} />

      <main className="flex flex-1 flex-col bg-neutral-50">{children}</main>

      <footer className="flex flex-col items-center gap-2 border-t border-neutral-200 bg-white px-6 py-6 text-center text-caption text-neutral-500">
        <nav aria-label={footer.legalLabel} className="flex gap-3">
          <Link href={localePath("/terms")} className="hover:text-secondary">
            {footer.terms}
          </Link>
          <span aria-hidden="true">|</span>
          <Link href={localePath("/privacy")} className="hover:text-secondary">
            {footer.privacy}
          </Link>
        </nav>
        <span>{interpolate(footer.copyright, { year: COPYRIGHT_YEAR })}</span>
      </footer>
    </div>
  );
}
