/** Types of the dashboard summary (mirrors backend `app/modules/dashboard/schemas.py`). */

export interface ConversationCounts {
  solved_this_year: number;
  unsolved_this_year: number;
  /** Every conversation that is UNSOLVED now, from any year: what waits for a person. */
  awaiting_attention: number;
}

export interface ActivityCounts {
  active: number;
  inactive: number;
}

/** Twelve values, January first. A month that has not started yet is `null`, not 0. */
export interface MonthlyMessages {
  received: Array<number | null>;
  sent: Array<number | null>;
  failed: Array<number | null>;
}

/** The numbers of one institution, for an `admin` or an `operator`. */
export interface InstitutionSummary {
  scope: "institution";
  year: number;
  conversations: ConversationCounts;
  groups: ActivityCounts;
  contacts: ActivityCounts;
  messages: MonthlyMessages;
  documents: number;
}

export interface InstitutionStatusCounts {
  pending: number;
  approved: number;
  rejected: number;
  suspended: number;
}

export interface MessageTotals {
  received: number;
  sent: number;
  failed: number;
}

/** The numbers of the whole platform, for an `admin_major`. */
export interface PlatformSummary {
  scope: "platform";
  institutions: InstitutionStatusCounts;
  contacts_total: number;
  groups_total: number;
  messages: MessageTotals;
}

export type DashboardSummary = InstitutionSummary | PlatformSummary;

/**
 * The texts that the frontend writes when the backend gives no envelope of its own (the service is
 * unreachable, or the answer is not the Kiola envelope). The caller takes them from the dictionary
 * of the page, so the wrapper does not depend on the locale.
 */
export interface DashboardFailureTexts {
  unavailable: string;
  unexpectedResponse: string;
}

/** The Kiola envelope of `GET /dashboard/summary`. */
export interface DashboardResponse {
  success: boolean;
  message: string;
  local: string;
  data: DashboardSummary | null;
}
