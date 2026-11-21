/** Shared request/response types for the registration flow (users + institutions modules). */

export interface EmailVerificationRequest {
  email: string;
  turnstile_code: string;
}

export interface EmailVerificationResponse {
  success: boolean;
  message: string;
  local: string;
}

export type InstitutionType =
  | "government"
  | "ngo"
  | "healthcare"
  | "education"
  | "other";

export interface InstitutionRegistrationRequest {
  full_name: string;
  contact: string;
  email: string;
  password: string;
  confirm_password: string;
  verification_code: string;
  institution_name: string;
  institution_type: InstitutionType;
  institution_country_id: string;
  institution_description?: string;
}

export interface InstitutionRegistrationResponse {
  success: boolean;
  message: string;
  local: string;
  access_token?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  success: boolean;
  message: string;
  local: string;
  access_token?: string;
}

export interface OperatorRegistrationRequest {
  token: string;
  name: string;
  contact: string;
  password: string;
  confirm_password: string;
}

export interface OperatorRegistrationResponse {
  success: boolean;
  message: string;
  local: string;
  access_token?: string;
}
