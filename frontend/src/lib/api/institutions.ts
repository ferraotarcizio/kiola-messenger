import { apiPost } from "@/lib/api/client";
import type {
  InstitutionRegistrationRequest,
  InstitutionRegistrationResponse,
  OperatorRegistrationRequest,
  OperatorRegistrationResponse,
} from "@/types/auth";

/** Calls POST /institutions/institution-registration. */
export function registerInstitution(
  payload: InstitutionRegistrationRequest,
): Promise<InstitutionRegistrationResponse> {
  return apiPost<
    InstitutionRegistrationResponse,
    InstitutionRegistrationRequest
  >("/institutions/institution-registration", payload);
}

/** Calls POST /institutions/operators/register (public: the invitation token is the credential). */
export function registerOperator(
  payload: OperatorRegistrationRequest,
): Promise<OperatorRegistrationResponse> {
  return apiPost<OperatorRegistrationResponse, OperatorRegistrationRequest>(
    "/institutions/operators/register",
    payload,
  );
}
