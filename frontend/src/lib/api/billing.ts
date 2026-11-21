import type {
  Country,
  CountryCreateRequest,
  CountryDetailResponse,
  CountryListResponse,
} from "@/types/billing";

/**
 * Calls GET /api/billing/countries (Next.js proxy). Public endpoint, but the
 * proxy attaches the session JWT when present so `admin_major` callers also
 * receive inactive countries.
 */
export async function listCountries(): Promise<CountryListResponse> {
  const response = await fetch("/api/billing/countries");
  return response.json() as Promise<CountryListResponse>;
}

/** Calls POST /api/billing/countries (Next.js proxy, attaches the admin_major JWT server-side). */
export async function addCountry(
  payload: CountryCreateRequest,
): Promise<CountryDetailResponse> {
  const response = await fetch("/api/billing/countries", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return response.json() as Promise<CountryDetailResponse>;
}

/** Calls PATCH /api/billing/countries/{id}/reactivate (Next.js proxy). */
export async function reactivateCountry(
  id: string,
): Promise<CountryDetailResponse> {
  const response = await fetch(`/api/billing/countries/${id}/reactivate`, {
    method: "PATCH",
  });
  return response.json() as Promise<CountryDetailResponse>;
}

/** Calls PATCH /api/billing/countries/{id}/deactivate (Next.js proxy). */
export async function deactivateCountry(
  id: string,
): Promise<CountryDetailResponse> {
  const response = await fetch(`/api/billing/countries/${id}/deactivate`, {
    method: "PATCH",
  });
  return response.json() as Promise<CountryDetailResponse>;
}

export type { Country };
