import type {
  InstitutionDetailResponse,
  InstitutionListResponse,
  InstitutionStatus,
} from "@/types/admin";

/**
 * Calls GET /api/admin/institutions?page=&status= (Next.js proxy, attaches the
 * admin_major JWT server-side). `status` is optional; omit it for all institutions.
 */
export async function listInstitutions(
  page: number,
  status?: InstitutionStatus,
): Promise<InstitutionListResponse> {
  const query = new URLSearchParams({ page: String(page) });
  if (status) query.set("status", status);

  const response = await fetch(`/api/admin/institutions?${query}`);
  return response.json() as Promise<InstitutionListResponse>;
}

/** Calls PATCH /api/admin/institutions/{id}/approve (also used to reactivate). */
export async function approveInstitution(
  id: string,
): Promise<InstitutionDetailResponse> {
  const response = await fetch(`/api/admin/institutions/${id}/approve`, {
    method: "PATCH",
  });
  return response.json() as Promise<InstitutionDetailResponse>;
}

/** Calls PATCH /api/admin/institutions/{id}/reject. */
export async function rejectInstitution(
  id: string,
): Promise<InstitutionDetailResponse> {
  const response = await fetch(`/api/admin/institutions/${id}/reject`, {
    method: "PATCH",
  });
  return response.json() as Promise<InstitutionDetailResponse>;
}

/** Calls PATCH /api/admin/institutions/{id}/deactivate. */
export async function deactivateInstitution(
  id: string,
): Promise<InstitutionDetailResponse> {
  const response = await fetch(`/api/admin/institutions/${id}/deactivate`, {
    method: "PATCH",
  });
  return response.json() as Promise<InstitutionDetailResponse>;
}
