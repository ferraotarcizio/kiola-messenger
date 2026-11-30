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

// Messaging and group management share one menu. "Testar" (Test Kit, virtual phones)
// is admin-only, so there are two variants: MESSAGES_OPERATOR omits it.
const MESSAGES_OPERATOR: GroupedMenuItem = {
  type: "grouped",
  label: "Mensagens",
  icon: MessageSquare,
  subLinks: [
    { label: "Ver mensagens", href: "/dashboard/messages" },
    { label: "Listar grupos", href: "/dashboard/groups/list" },
    { label: "Criar grupo", href: "/dashboard/groups/create" },
  ],
};

const MESSAGES_ADMIN: GroupedMenuItem = {
  ...MESSAGES_OPERATOR,
  subLinks: [
    ...MESSAGES_OPERATOR.subLinks,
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

// SMS providers of the institution; "Adicionar" opens the add dialog on the list page.
const PROVIDERS: GroupedMenuItem = {
  type: "grouped",
  label: "Providers",
  icon: Radio,
  subLinks: [
    { label: "Adicionar", href: "/dashboard/providers/list?action=add" },
    { label: "Listar", href: "/dashboard/providers/list" },
  ],
};

// AI models (LLMs) used to answer citizens. An admin manages the models of the institution and an
// admin_major manages the platform models; the backend decides the scope from the JWT.
const AI_MODELS: GroupedMenuItem = {
  type: "grouped",
  label: "Modelos IA",
  icon: Bot,
  subLinks: [
    { label: "Adicionar", href: "/dashboard/ai-models/list?action=add" },
    { label: "Listar", href: "/dashboard/ai-models/list" },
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
  operator: [PROFILE, CONTACTS, MESSAGES_OPERATOR, DOCUMENTS, LOGOUT],
  admin: [
    PROFILE,
    CONTACTS,
    MESSAGES_ADMIN,
    DOCUMENTS,
    OPERATORS,
    PROVIDERS,
    AI_MODELS,
    LOGOUT,
  ],
  // Messaging needs an institution membership, so "Mensagens" is not offered here.
  admin_major: [PROFILE, COUNTRIES, INSTITUTIONS, BILLING, AI_MODELS, LOGOUT],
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
