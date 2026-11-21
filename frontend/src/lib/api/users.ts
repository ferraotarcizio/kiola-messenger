import { apiPost } from "@/lib/api/client";
import type {
  EmailVerificationRequest,
  EmailVerificationResponse,
  LoginRequest,
  LoginResponse,
} from "@/types/auth";

/** Calls POST /users/email-verification. */
export function requestEmailVerification(
  email: string,
  turnstileCode: string,
): Promise<EmailVerificationResponse> {
  const body: EmailVerificationRequest = {
    email,
    turnstile_code: turnstileCode,
  };
  return apiPost<EmailVerificationResponse, EmailVerificationRequest>(
    "/users/email-verification",
    body,
  );
}

/** Calls POST /users/login. */
export function loginUser(
  email: string,
  password: string,
): Promise<LoginResponse> {
  const body: LoginRequest = { email, password };
  return apiPost<LoginResponse, LoginRequest>("/users/login", body);
}
