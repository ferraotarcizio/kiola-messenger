/** Shared response types for the admin module (institutions). */

import type { Pagination } from "@/types/pagination";

export type InstitutionStatus =
  | "pending"
  | "approved"
  | "rejected"
  | "suspended";

export type InstitutionType =
  | "government"
  | "ngo"
  | "healthcare"
  | "education"
  | "other";

export interface Institution {
  id: string;
  name: string;
  type: InstitutionType;
  country_name: string;
  description: string | null;
  status: InstitutionStatus;
}

export interface InstitutionListResponse {
  success: boolean;
  message: string;
  local: string;
  data: Institution[] | null;
  pagination: Pagination | null;
}

export interface InstitutionDetailResponse {
  success: boolean;
  message: string;
  local: string;
  data: Institution | null;
}
