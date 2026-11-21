/** Shared types for the logged-in user's profile (users module, GET/PATCH /users/me). */

export interface Profile {
  full_name: string;
  email: string | null;
  contact: string | null;
  institution_name: string | null;
  institution_description: string | null;
  institution_status: string | null;
  country_name: string | null;
  admin_status: string | null;
  /** Fields the caller's role may change (decided by the backend). */
  editable_fields: string[];
}

/** Fields that can be sent to PATCH /users/me. */
export interface UpdateProfileRequest {
  contact?: string;
  institution_description?: string;
}

export interface ProfileResponse {
  success: boolean;
  message: string;
  local: string;
  data: Profile | null;
}
