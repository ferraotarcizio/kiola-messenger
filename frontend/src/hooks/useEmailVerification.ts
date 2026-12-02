"use client";

import { useState } from "react";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import { requestEmailVerification } from "@/lib/api/users";
import type { EmailVerificationResponse } from "@/types/auth";

export function useEmailVerification() {
  const dictionary = useDictionary();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function sendVerification(
    email: string,
    turnstileCode: string,
  ): Promise<EmailVerificationResponse> {
    setLoading(true);
    setError(null);
    try {
      const result = await requestEmailVerification(email, turnstileCode);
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

  return { sendVerification, loading, error };
}
