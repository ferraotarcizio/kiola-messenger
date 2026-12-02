/** Menu links of the public pages (home, login, register, Terms, Privacy, not found). */

import { BookOpen, Code, LogIn, Route, Sparkles, UserPlus } from "lucide-react";
import type { MenuLink } from "@/components/common/Menu";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import { REPOSITORY_URL } from "@/lib/site";

/** The highlighted call to action at the end of the menu, or `null` for none. */
export type PublicMenuAction = "register" | "login" | null;

/**
 * Returns the menu links of a public page with the labels of `dictionary`. Hrefs have no locale:
 * `Menu` adds it when it renders the link, and sends an anchor (`#features`) to the home page.
 *
 * Tutorials is planned and not built: it is a Coming soon item, shown and marked, never a link.
 */
export function getPublicMenuLinks(
  dictionary: Dictionary,
  action: PublicMenuAction,
): MenuLink[] {
  const { menu } = dictionary.auth;
  const links: MenuLink[] = [
    { label: menu.features, href: "#features", icon: Sparkles },
    { label: menu.howItWorks, href: "#how-it-works", icon: Route },
    { label: menu.source, href: REPOSITORY_URL, external: true, icon: Code },
    {
      label: menu.tutorials,
      href: "/tutorials",
      comingSoon: true,
      icon: BookOpen,
    },
  ];

  if (action === "register") {
    links.push({
      label: menu.register,
      href: "/register",
      highlight: true,
      icon: UserPlus,
    });
  } else if (action === "login") {
    links.push({
      label: menu.login,
      href: "/login",
      highlight: true,
      icon: LogIn,
    });
  }

  return links;
}
