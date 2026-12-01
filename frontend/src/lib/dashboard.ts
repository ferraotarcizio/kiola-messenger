/**
 * What the dashboard draws, as the props of the cards. Pure functions that turn the summary of the
 * backend into the cards of `.kiro/specs/dashboard-cards`, so they can be read and tested without
 * React (see `.kiro/specs/dashboard-overview`).
 */
import type {
  BarCardProps,
  CircularCardProps,
  GraphCardProps,
  NumberCardProps,
} from "@/types/dashboard-cards";
import type { InstitutionSummary, PlatformSummary } from "@/types/dashboard";

/**
 * One colour for one meaning, wherever it appears. They are hexadecimal values (the same as the
 * colour tokens of `globals.css` where there is one), because a CSS variable is not reliable in
 * an SVG attribute.
 */
export const COLORS = {
  /** Resolved, active, approved (`--color-success`). */
  green: "#16a34a",
  /** Not resolved, failed (`--color-error`). */
  red: "#dc2626",
  /** Inactive, suspended (`--color-neutral-500`). */
  grey: "#64748b",
  /** Pending. */
  amber: "#d97706",
  /** Rejected. */
  darkRed: "#991b1b",
  /** Received (`--color-primary`). */
  teal: "#0f766e",
  /** Sent. */
  blue: "#2563eb",
} as const;

export function sum(...values: number[]): number {
  return values.reduce((total, value) => total + value, 0);
}

export interface InstitutionCards {
  documents: NumberCardProps;
  awaitingAttention: NumberCardProps;
  conversations: BarCardProps;
  groups: CircularCardProps;
  contacts: CircularCardProps;
  messages: GraphCardProps;
}

/**
 * The cards of an `admin` or an `operator`. The resolved and unresolved bars count conversations,
 * because the status belongs to the conversation, and that is why the axis says "conversas".
 */
export function institutionCards(summary: InstitutionSummary): InstitutionCards {
  const { conversations, groups, contacts, messages } = summary;
  return {
    documents: { title: "Documentos", value: summary.documents },
    awaitingAttention: { title: "Por atender", value: conversations.awaiting_attention },
    conversations: {
      title: "Estado das conversas",
      xLegend: "Valores deste ano",
      yLegend: "Número de conversas",
      items: [
        { name: "Resolvidas", value: conversations.solved_this_year, color: COLORS.green },
        { name: "Não resolvidas", value: conversations.unsolved_this_year, color: COLORS.red },
      ],
    },
    groups: {
      title: "Grupos",
      totalNumber: sum(groups.active, groups.inactive),
      items: [
        { name: "Activos", value: groups.active, color: COLORS.green },
        { name: "Inactivos", value: groups.inactive, color: COLORS.grey },
      ],
    },
    contacts: {
      title: "Contactos",
      totalNumber: sum(contacts.active, contacts.inactive),
      items: [
        { name: "Activos", value: contacts.active, color: COLORS.green },
        { name: "Inactivos", value: contacts.inactive, color: COLORS.grey },
      ],
    },
    messages: {
      title: "Mensagens por mês",
      xLegend: "Meses",
      yLegend: "Número de mensagens",
      // A month that has not started is `null`, so each line stops at the current month.
      series: [
        { legend: "Recebidas", color: COLORS.teal, values: messages.received },
        { legend: "Enviadas", color: COLORS.blue, values: messages.sent },
        { legend: "Falhadas", color: COLORS.red, values: messages.failed },
      ],
    },
  };
}

export interface PlatformCards {
  institutions: BarCardProps;
  contacts: NumberCardProps;
  groups: NumberCardProps;
  messages: CircularCardProps;
}

/** The cards of an `admin_major`: the whole platform. The total of institutions is in the title. */
export function platformCards(summary: PlatformSummary): PlatformCards {
  const { institutions, messages } = summary;
  const total = sum(
    institutions.pending,
    institutions.approved,
    institutions.rejected,
    institutions.suspended,
  );
  return {
    institutions: {
      title: `Instituições (${total})`,
      xLegend: "Estado",
      yLegend: "Número de instituições",
      items: [
        { name: "Pendentes", value: institutions.pending, color: COLORS.amber },
        { name: "Aprovadas", value: institutions.approved, color: COLORS.green },
        { name: "Rejeitadas", value: institutions.rejected, color: COLORS.darkRed },
        { name: "Suspensas", value: institutions.suspended, color: COLORS.grey },
      ],
    },
    contacts: { title: "Contactos", value: summary.contacts_total },
    groups: { title: "Grupos", value: summary.groups_total },
    messages: {
      title: "Mensagens",
      totalNumber: sum(messages.received, messages.sent, messages.failed),
      items: [
        { name: "Recebidas", value: messages.received, color: COLORS.teal },
        { name: "Enviadas", value: messages.sent, color: COLORS.blue },
        { name: "Falhadas", value: messages.failed, color: COLORS.red },
      ],
    },
  };
}
