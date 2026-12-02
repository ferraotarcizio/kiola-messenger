/**
 * What the dashboard draws, as the props of the cards. Pure functions that turn the summary of the
 * backend into the cards of `.kiro/specs/dashboard-cards`, so they can be read and tested without
 * React (see `.kiro/specs/dashboard-overview`). Every text comes from the dictionary they receive.
 */
import type { Dictionary } from "@/lib/i18n/dictionaries";
import { interpolate } from "@/lib/i18n/format";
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
  grey: "#475569",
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
 * because the status belongs to the conversation, and that is why the axis says "Number of
 * conversations".
 */
export function institutionCards(
  summary: InstitutionSummary,
  dictionary: Dictionary,
): InstitutionCards {
  const { conversations, groups, contacts, messages } = summary;
  const { cards } = dictionary.dashboard;
  return {
    documents: { title: cards.documents, value: summary.documents },
    awaitingAttention: {
      title: cards.awaitingAttention,
      value: conversations.awaiting_attention,
    },
    conversations: {
      title: cards.conversations.title,
      xLegend: cards.conversations.xLegend,
      yLegend: cards.conversations.yLegend,
      items: [
        {
          name: cards.conversations.solved,
          value: conversations.solved_this_year,
          color: COLORS.green,
        },
        {
          name: cards.conversations.unsolved,
          value: conversations.unsolved_this_year,
          color: COLORS.red,
        },
      ],
    },
    groups: {
      title: cards.groups,
      totalNumber: sum(groups.active, groups.inactive),
      items: [
        {
          name: cards.activity.active,
          value: groups.active,
          color: COLORS.green,
        },
        {
          name: cards.activity.inactive,
          value: groups.inactive,
          color: COLORS.grey,
        },
      ],
    },
    contacts: {
      title: cards.contacts,
      totalNumber: sum(contacts.active, contacts.inactive),
      items: [
        {
          name: cards.activity.active,
          value: contacts.active,
          color: COLORS.green,
        },
        {
          name: cards.activity.inactive,
          value: contacts.inactive,
          color: COLORS.grey,
        },
      ],
    },
    messages: {
      title: cards.messagesPerMonth.title,
      xLegend: cards.messagesPerMonth.xLegend,
      yLegend: cards.messagesPerMonth.yLegend,
      // A month that has not started is `null`, so each line stops at the current month.
      series: [
        {
          legend: cards.messageStatus.received,
          color: COLORS.teal,
          values: messages.received,
        },
        {
          legend: cards.messageStatus.sent,
          color: COLORS.blue,
          values: messages.sent,
        },
        {
          legend: cards.messageStatus.failed,
          color: COLORS.red,
          values: messages.failed,
        },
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
export function platformCards(
  summary: PlatformSummary,
  dictionary: Dictionary,
): PlatformCards {
  const { institutions, messages } = summary;
  const { cards } = dictionary.dashboard;
  const total = sum(
    institutions.pending,
    institutions.approved,
    institutions.rejected,
    institutions.suspended,
  );
  return {
    institutions: {
      title: interpolate(cards.institutions.title, { total }),
      xLegend: cards.institutions.xLegend,
      yLegend: cards.institutions.yLegend,
      items: [
        {
          name: cards.institutions.pending,
          value: institutions.pending,
          color: COLORS.amber,
        },
        {
          name: cards.institutions.approved,
          value: institutions.approved,
          color: COLORS.green,
        },
        {
          name: cards.institutions.rejected,
          value: institutions.rejected,
          color: COLORS.darkRed,
        },
        {
          name: cards.institutions.suspended,
          value: institutions.suspended,
          color: COLORS.grey,
        },
      ],
    },
    contacts: { title: cards.contacts, value: summary.contacts_total },
    groups: { title: cards.groups, value: summary.groups_total },
    messages: {
      title: cards.messages,
      totalNumber: sum(messages.received, messages.sent, messages.failed),
      items: [
        {
          name: cards.messageStatus.received,
          value: messages.received,
          color: COLORS.teal,
        },
        {
          name: cards.messageStatus.sent,
          value: messages.sent,
          color: COLORS.blue,
        },
        {
          name: cards.messageStatus.failed,
          value: messages.failed,
          color: COLORS.red,
        },
      ],
    },
  };
}
