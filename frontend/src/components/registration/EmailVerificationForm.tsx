"use client";

import { useState } from "react";
import Turnstile from "react-turnstile";
import { Button } from "@/components/common/Button";
import { Checkbox } from "@/components/common/Checkbox";
import { TextField } from "@/components/common/TextField";
import { useEmailVerification } from "@/hooks/useEmailVerification";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const TURNSTILE_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";

interface EmailVerificationFormProps {
  onVerificationSent: (email: string) => void;
}

/** Step 1: email + terms checkbox + Turnstile + "Obter código" button. */
export function EmailVerificationForm({ onVerificationSent }: EmailVerificationFormProps) {
  const [email, setEmail] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState<string | null>(null);
  const { sendVerification, loading, error } = useEmailVerification();

  const isEmailValid = EMAIL_REGEX.test(email);
  const showTurnstile = isEmailValid && acceptedTerms;
  const canSubmit = showTurnstile && !!turnstileToken;

  async function handleSubmit() {
    if (!canSubmit || !turnstileToken) return;

    const result = await sendVerification(email, turnstileToken);
    if (result.success) {
      onVerificationSent(email);
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <div>
        <TextField
          label="Email institucional"
          type="email"
          hint="exemplo@ministerio.gov.mz"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
      </div>

      <div className="rounded-lg bg-blue-50 p-3">
        <Checkbox
          label={
            <span className="text-sm text-blue-800">
              Aceito os{" "}
              <a href="/terms" className="font-medium underline hover:text-blue-900">
                Termos de Serviço
              </a>{" "}
              e{" "}
              <a href="/privacy" className="font-medium underline hover:text-blue-900">
                Política de Privacidade
              </a>
            </span>
          }
          checked={acceptedTerms}
          onChange={(event) => setAcceptedTerms(event.target.checked)}
        />
      </div>

      {showTurnstile && (
        <div className="flex justify-center">
          <Turnstile sitekey={TURNSTILE_SITE_KEY} onVerify={(token) => setTurnstileToken(token)} />
        </div>
      )}

      {error && (
        <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700 border border-red-100">
          {error}
        </div>
      )}

      <Button 
        variant="primary" 
        disabled={!canSubmit} 
        loading={loading} 
        onClick={handleSubmit}
        className="w-full justify-center py-3 text-base font-bold"
      >
        Obter código de verificação
      </Button>
      
      <p className="text-center text-xs text-neutral-500">
        Enviaremos um código de 6 dígitos para o seu email
      </p>
    </div>
  );
}
