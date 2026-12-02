"use client";

import { useState } from "react";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import { registerOperator } from "@/lib/api/institutions";
import type {
  OperatorRegistrationRequest,
  OperatorRegistrationResponse,
} from "@/types/auth";

export function useOperatorRegistration() {
  const dictionary = useDictionary();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function register(
    payload: OperatorRegistrationRequest,
  ): Promise<OperatorRegistrationResponse> {
    setLoading(true);
    setError(null);
    try {
      const result = await registerOperator(payload);
      if (!result.success) {
        setError(result.message);
      }
      return result;
    } catch (err) {
      const message = err instanceof Error ? err.message : dictionary.common.errors.unexpected;
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }

  return { register, loading, error };
}
