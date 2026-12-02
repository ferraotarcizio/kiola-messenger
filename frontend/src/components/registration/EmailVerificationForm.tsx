"use client";

import { useState } from "react";
import Turnstile from "react-turnstile";
import { Button } from "@/components/common/Button";
import { Checkbox } from "@/components/common/Checkbox";
import { TextField } from "@/components/common/TextField";
import { useEmailVerification } from "@/hooks/useEmailVerification";
import { splitTemplate } from "@/helpers/templateParts";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const TURNSTILE_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";

interface EmailVerificationFormProps {
  onVerificationSent: (email: string) => void;
}

/** Step 1: email + terms checkbox + Turnstile + "Get verification code" button. */
export function EmailVerificationForm({ onVerificationSent }: EmailVerificationFormProps) {
  const [email, setEmail] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const localePath = useLocalePath();
  const { auth } = useDictionary();
  const [turnstileToken, setTurnstileToken] = useState<string | null>(null);
  const { sendVerification, loading, error } = useEmailVerification();

  const isEmailValid = EMAIL_REGEX.test(email);
  const showTurnstile = isEmailValid && acceptedTerms;
  const canSubmit = showTurnstile && !!turnstileToken;

  const links: Record<string, { href: string; text: string }> = {
    terms: { href: "/terms", text: auth.register.termsLink },
    privacy: { href: "/privacy", text: auth.register.privacyLink },
  };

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
          label={auth.register.institutionalEmail}
          type="email"
          hint={auth.register.institutionalEmailHint}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
      </div>

      <div className="rounded-lg bg-blue-50 p-3">
        <Checkbox
          label={
            <span className="text-caption text-blue-800">
              {splitTemplate(auth.register.termsSentence).map((part, index) => {
                if (typeof part === "string") return part;
                const link = links[part.name];
                // A placeholder with no link keeps its written form.
                if (!link) return `{${part.name}}`;
                return (
                  <a
                    key={index}
                    href={localePath(link.href)}
                    className="underline hover:text-blue-900"
                  >
                    {link.text}
                  </a>
                );
              })}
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
        <div className="rounded-lg bg-red-50 p-3 text-caption text-red-700 border border-red-100">
          {error}
        </div>
      )}

      <Button 
        variant="primary" 
        disabled={!canSubmit} 
        loading={loading} 
        onClick={handleSubmit}
        className="w-full justify-center py-3"
      >
        {auth.register.getCode}
      </Button>
      
      <p className="text-center text-caption text-neutral-500">{auth.register.codeNotice}</p>
    </div>
  );
}
