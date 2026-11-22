/** Role -> dashboard menu item mapping. */

import {
  User,
  Users,
  MessageSquare,
  BookUser,
  FileText,
  UserCog,
  Globe,
  Building2,
  CircleDollarSign,
  LogOut,
  type LucideIcon,
} from "lucide-react";

export interface SimpleMenuItem {
  type: "simple";
  label: string;
  href: string;
  icon: LucideIcon;
}

export interface GroupedMenuItem {
  type: "grouped";
  label: string;
  icon: LucideIcon;
  subLinks: { label: string; href: string }[];
}

export type MenuItem = SimpleMenuItem | GroupedMenuItem;

const PROFILE: SimpleMenuItem = {
  type: "simple",
  label: "Perfil",
  href: "/dashboard/profile",
  icon: User,
};
const LOGOUT: SimpleMenuItem = {
  type: "simple",
  label: "Sair",
  href: "/login",
  icon: LogOut,
};

const GROUPS: GroupedMenuItem = {
  type: "grouped",
  label: "Grupos",
  icon: Users,
  subLinks: [
    { label: "Criar", href: "/dashboard/groups/create" },
    { label: "Listar", href: "/dashboard/groups/list" },
  ],
};

const CONTACTS: GroupedMenuItem = {
  type: "grouped",
  label: "Contactos",
  icon: BookUser,
  subLinks: [
    { label: "Adicionar", href: "/dashboard/contacts/add" },
    { label: "Pesquisar", href: "/dashboard/contacts/search" },
    { label: "Listar", href: "/dashboard/contacts/list" },
  ],
};

// "Abrir" is the operator view; "Testar" is the Test Kit page (virtual phones).
const MESSAGES: GroupedMenuItem = {
  type: "grouped",
  label: "Mensagens",
  icon: MessageSquare,
  subLinks: [
    { label: "Abrir", href: "/dashboard/messages" },
    { label: "Testar", href: "/dashboard/messages/test" },
  ],
};

const DOCUMENTS: GroupedMenuItem = {
  type: "grouped",
  label: "Documentos",
  icon: FileText,
  subLinks: [
    { label: "Adicionar", href: "/dashboard/documents/add" },
    { label: "Listar", href: "/dashboard/documents/list" },
  ],
};

const OPERATORS: GroupedMenuItem = {
  type: "grouped",
  label: "Operadores",
  icon: UserCog,
  subLinks: [
    { label: "Adicionar", href: "/dashboard/operators/list?action=add" },
    { label: "Pesquisar", href: "/dashboard/operators/list?action=search" },
    { label: "Listar", href: "/dashboard/operators/list" },
  ],
};

const COUNTRIES: GroupedMenuItem = {
  type: "grouped",
  label: "Países",
  icon: Globe,
  subLinks: [
    { label: "Adicionar", href: "/dashboard/countries/add" },
    { label: "Listar", href: "/dashboard/countries/list" },
  ],
};

const INSTITUTIONS: GroupedMenuItem = {
  type: "grouped",
  label: "Instituições",
  icon: Building2,
  subLinks: [
    { label: "Pesquisar", href: "/dashboard/institutions/search" },
    { label: "Listar", href: "/dashboard/institutions/list" },
  ],
};

const BILLING: GroupedMenuItem = {
  type: "grouped",
  label: "Billing",
  icon: CircleDollarSign,
  subLinks: [
    { label: "Receita", href: "/dashboard/billing/revenue" },
    { label: "Cupons", href: "/dashboard/billing/coupons" },
  ],
};

const MENU_BY_ROLE: Record<string, MenuItem[]> = {
  operator: [PROFILE, GROUPS, CONTACTS, MESSAGES, DOCUMENTS, LOGOUT],
  admin: [PROFILE, GROUPS, CONTACTS, MESSAGES, DOCUMENTS, OPERATORS, LOGOUT],
  // Messaging needs an institution membership, so "Mensagens" is not offered here.
  admin_major: [PROFILE, COUNTRIES, INSTITUTIONS, BILLING, LOGOUT],
};

/** Returns the dashboard menu items for a given role. Unknown/absent role -> only "Sair". */
export function getMenuItemsForRole(
  role: string | null | undefined,
): MenuItem[] {
  if (role && MENU_BY_ROLE[role]) {
    return MENU_BY_ROLE[role];
  }
  return [LOGOUT];
}
