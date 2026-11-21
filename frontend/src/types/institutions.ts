/** Shared types for operator management (institutions module). */

import type { Pagination } from "@/types/pagination";

export type OperatorStatus = "active" | "inactive";

export interface Operator {
  user_id: string;
  full_name: string;
  email: string;
  contact: string | null;
  status_membership: OperatorStatus;
}

export interface OperatorListResponse {
  success: boolean;
  message: string;
  local: string;
  data: Operator[] | null;
  pagination: Pagination | null;
}

export interface OperatorStatusResponse {
  success: boolean;
  message: string;
  local: string;
}

export interface OperatorInviteResponse {
  success: boolean;
  message: string;
  local: string;
  invited: string[];
  already_exists: string[];
}

export interface SearchedUser {
  id: string;
  name: string;
  contact: string | null;
  registered_at: string;
  status_membership: OperatorStatus;
}

export interface SearchUsersResponse {
  success: boolean;
  message: string;
  local: string;
  data: SearchedUser[] | null;
  pagination: Pagination | null;
}
