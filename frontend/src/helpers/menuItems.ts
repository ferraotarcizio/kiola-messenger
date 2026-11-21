/** Role -> dashboard menu item mapping. */

import {
  User,
  Users,
  MessageSquare,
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

const MESSAGES: GroupedMenuItem = {
  type: "grouped",
  label: "Mensagens",
  icon: MessageSquare,
  subLinks: [
    { label: "Recebidas", href: "/dashboard/messages/received" },
    { label: "Enviadas", href: "/dashboard/messages/sent" },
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
  operator: [PROFILE, GROUPS, MESSAGES, DOCUMENTS, LOGOUT],
  admin: [PROFILE, GROUPS, MESSAGES, DOCUMENTS, OPERATORS, LOGOUT],
  admin_major: [PROFILE, COUNTRIES, INSTITUTIONS, MESSAGES, BILLING, LOGOUT],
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
