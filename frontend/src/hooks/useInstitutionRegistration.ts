"use client";

import { useState } from "react";
import { registerInstitution } from "@/lib/api/institutions";
import type {
  InstitutionRegistrationRequest,
  InstitutionRegistrationResponse,
} from "@/types/auth";

export function useInstitutionRegistration() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function register(
    payload: InstitutionRegistrationRequest,
  ): Promise<InstitutionRegistrationResponse> {
    setLoading(true);
    setError(null);
    try {
      const result = await registerInstitution(payload);
      if (!result.success) {
        setError(result.message);
      }
      return result;
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unexpected error";
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }

  return { register, loading, error };
}
