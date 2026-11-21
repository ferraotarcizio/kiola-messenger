/** Shared request/response types for the billing module (countries). */

export type CountryStatus = "active" | "inactive";

export interface Country {
  id: string;
  name: string;
  code: string;
  currency_name: string;
  currency_code: string;
  status: CountryStatus;
}

export interface CountryListResponse {
  success: boolean;
  message: string;
  local: string;
  data: Country[] | null;
}

export interface CountryCreateRequest {
  name: string;
  code: string;
  currency_name: string;
  currency_code: string;
}

export interface CountryDetailResponse {
  success: boolean;
  message: string;
  local: string;
  data: Country | null;
}
