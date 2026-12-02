/** Menu links of the public pages (login, register, operator registration). */

import { BookOpen, LogIn, Mail, Sparkles, UserPlus } from "lucide-react";
import type { MenuLink } from "@/components/common/Menu";
import type { Dictionary } from "@/lib/i18n/dictionaries";

/** The highlighted call to action at the end of the menu, or `null` for none. */
export type PublicMenuAction = "register" | "login" | null;

/**
 * Returns the menu links of a public page with the labels of `dictionary`. Hrefs have no locale:
 * `Menu` adds it when it renders the link.
 */
export function getPublicMenuLinks(dictionary: Dictionary, action: PublicMenuAction): MenuLink[] {
  const { menu } = dictionary.auth;
  const links: MenuLink[] = [
    { label: menu.features, href: "#features", icon: Sparkles },
    { label: menu.tutorials, href: "/tutorials", icon: BookOpen },
    { label: menu.contact, href: "/contact", icon: Mail },
  ];

  if (action === "register") {
    links.push({ label: menu.register, href: "/register", highlight: true, icon: UserPlus });
  } else if (action === "login") {
    links.push({ label: menu.login, href: "/login", highlight: true, icon: LogIn });
  }

  return links;
}
