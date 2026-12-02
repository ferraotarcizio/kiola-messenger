/** Role -> dashboard menu item mapping. */

import {
  User,
  MessageSquare,
  BookUser,
  FileText,
  UserCog,
  Radio,
  Bot,
  Globe,
  Building2,
  CircleDollarSign,
  LogOut,
  type LucideIcon,
} from "lucide-react";
import type { Dictionary } from "@/lib/i18n/dictionaries";

/** Stable identifier of a menu item. Code decides by `id`, never by the translated `label`. */
export type MenuItemId =
  | "profile"
  | "contacts"
  | "messages"
  | "documents"
  | "operators"
  | "providers"
  | "aiModels"
  | "countries"
  | "institutions"
  | "billing"
  | "logout";

export interface SimpleMenuItem {
  type: "simple";
  id: MenuItemId;
  label: string;
  /** Path without a locale: the menu components add it when they render the link. */
  href: string;
  icon: LucideIcon;
}

export interface GroupedMenuItem {
  type: "grouped";
  id: MenuItemId;
  label: string;
  icon: LucideIcon;
  subLinks: MenuSubLink[];
}

export interface MenuSubLink {
  label: string;
  /** Path without a locale. */
  href: string;
  /** Planned and not built yet: shown with a "Soon" label, never a link. */
  comingSoon?: boolean;
}

export type MenuItem = SimpleMenuItem | GroupedMenuItem;

type NavDictionary = Dictionary["nav"];

function buildProfile(nav: NavDictionary): SimpleMenuItem {
  return {
    type: "simple",
    id: "profile",
    label: nav.profile,
    href: "/dashboard/profile",
    icon: User,
  };
}

function buildLogout(nav: NavDictionary): SimpleMenuItem {
  return {
    type: "simple",
    id: "logout",
    label: nav.logout,
    href: "/login",
    icon: LogOut,
  };
}

function buildContacts(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "contacts",
    label: nav.contacts,
    icon: BookUser,
    subLinks: [
      { label: nav.add, href: "/dashboard/contacts/add" },
      { label: nav.search, href: "/dashboard/contacts/search" },
      { label: nav.list, href: "/dashboard/contacts/list" },
    ],
  };
}

// Messaging and group management share one menu. "Test" (Test Kit, virtual phones)
// is admin-only, so the operator variant omits it.
function buildMessages(
  nav: NavDictionary,
  includeTest: boolean,
): GroupedMenuItem {
  const subLinks = [
    { label: nav.viewMessages, href: "/dashboard/messages" },
    { label: nav.listGroups, href: "/dashboard/groups/list" },
    { label: nav.createGroup, href: "/dashboard/groups/create" },
  ];
  if (includeTest) {
    subLinks.push({ label: nav.test, href: "/dashboard/messages/test" });
  }
  return {
    type: "grouped",
    id: "messages",
    label: nav.messages,
    icon: MessageSquare,
    subLinks,
  };
}

function buildDocuments(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "documents",
    label: nav.documents,
    icon: FileText,
    subLinks: [
      { label: nav.add, href: "/dashboard/documents/add" },
      { label: nav.list, href: "/dashboard/documents/list" },
    ],
  };
}

function buildOperators(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "operators",
    label: nav.operators,
    icon: UserCog,
    subLinks: [
      { label: nav.add, href: "/dashboard/operators/list?action=add" },
      { label: nav.search, href: "/dashboard/operators/list?action=search" },
      { label: nav.list, href: "/dashboard/operators/list" },
    ],
  };
}

// SMS providers of the institution; "Add" opens the add dialog on the list page.
function buildProviders(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "providers",
    label: nav.providers,
    icon: Radio,
    subLinks: [
      { label: nav.add, href: "/dashboard/providers/list?action=add" },
      { label: nav.list, href: "/dashboard/providers/list" },
    ],
  };
}

// AI models (LLMs) used to answer citizens. An admin manages the models of the institution and an
// admin_major manages the platform models; the backend decides the scope from the JWT.
function buildAiModels(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "aiModels",
    label: nav.aiModels,
    icon: Bot,
    subLinks: [
      { label: nav.add, href: "/dashboard/ai-models/list?action=add" },
      { label: nav.list, href: "/dashboard/ai-models/list" },
    ],
  };
}

function buildCountries(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "countries",
    label: nav.countries,
    icon: Globe,
    subLinks: [
      { label: nav.add, href: "/dashboard/countries/add" },
      { label: nav.list, href: "/dashboard/countries/list" },
    ],
  };
}

function buildInstitutions(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "institutions",
    label: nav.institutions,
    icon: Building2,
    subLinks: [
      { label: nav.search, href: "/dashboard/institutions/search", comingSoon: true },
      { label: nav.list, href: "/dashboard/institutions/list" },
    ],
  };
}

function buildBilling(nav: NavDictionary): GroupedMenuItem {
  return {
    type: "grouped",
    id: "billing",
    label: nav.billing,
    icon: CircleDollarSign,
    subLinks: [
      { label: nav.revenue, href: "/dashboard/billing/revenue", comingSoon: true },
      { label: nav.coupons, href: "/dashboard/billing/coupons", comingSoon: true },
    ],
  };
}

/**
 * Returns the dashboard menu items for a given role, with the labels of `dictionary`.
 * Unknown or absent role -> only the logout item.
 */
export function getMenuItemsForRole(
  role: string | null | undefined,
  dictionary: Dictionary,
): MenuItem[] {
  const nav = dictionary.nav;

  switch (role) {
    case "operator":
      return [
        buildProfile(nav),
        buildContacts(nav),
        buildMessages(nav, false),
        buildDocuments(nav),
        buildLogout(nav),
      ];
    case "admin":
      return [
        buildProfile(nav),
        buildContacts(nav),
        buildMessages(nav, true),
        buildDocuments(nav),
        buildOperators(nav),
        buildProviders(nav),
        buildAiModels(nav),
        buildLogout(nav),
      ];
    // Messaging needs an institution membership, so "Messages" is not offered here.
    case "admin_major":
      return [
        buildProfile(nav),
        buildCountries(nav),
        buildInstitutions(nav),
        buildBilling(nav),
        buildAiModels(nav),
        buildLogout(nav),
      ];
    default:
      return [buildLogout(nav)];
  }
}
