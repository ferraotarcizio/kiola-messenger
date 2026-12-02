"use client";

import { useState } from "react";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import { loginUser } from "@/lib/api/users";
import type { LoginResponse } from "@/types/auth";

export function useLogin() {
  const dictionary = useDictionary();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function login(
    email: string,
    password: string,
  ): Promise<LoginResponse> {
    setLoading(true);
    setError(null);
    try {
      const result = await loginUser(email, password);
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

  return { login, loading, error };
}
