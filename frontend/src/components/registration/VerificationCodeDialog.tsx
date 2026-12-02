"use client";

import { ChangeEvent, KeyboardEvent, useRef, useState } from "react";
import { Button } from "@/components/common/Button";
import { useDictionary } from "@/lib/i18n/I18nProvider";

const CODE_LENGTH = 6;

interface VerificationCodeDialogProps {
  onContinue: (code: string) => void;
}

/** Step 2: dialog with 6 individual digit inputs, "Continue" button appears once filled. */
export function VerificationCodeDialog({ onContinue }: VerificationCodeDialogProps) {
  const { auth } = useDictionary();
  const [digits, setDigits] = useState<string[]>(Array(CODE_LENGTH).fill(""));
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);

  const code = digits.join("");
  const isComplete = code.length === CODE_LENGTH;

  function handleChange(index: number, event: ChangeEvent<HTMLInputElement>) {
    const value = event.target.value.replace(/\D/g, "").slice(-1);
    const next = [...digits];
    next[index] = value;
    setDigits(next);

    if (value && index < CODE_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus();
    }
  }

  function handleKeyDown(index: number, event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Backspace" && !digits[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    }
  }

  function handlePaste(event: React.ClipboardEvent<HTMLInputElement>) {
    event.preventDefault();
    const pastedData = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, CODE_LENGTH);
    
    if (pastedData.length > 0) {
      const next = [...digits];
      for (let i = 0; i < pastedData.length; i++) {
        next[i] = pastedData[i];
      }
      setDigits(next);
      
      // Focus last filled input or first input if all filled
      const focusIndex = Math.min(pastedData.length, CODE_LENGTH - 1);
      inputRefs.current[focusIndex]?.focus();
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-md bg-white p-6 shadow-lg">
      <h2 className="text-title text-secondary">{auth.verification.title}</h2>

      <div className="flex gap-2">
        {digits.map((digit, index) => (
          <input
            key={index}
            ref={(el) => {
              inputRefs.current[index] = el;
            }}
            type="text"
            inputMode="numeric"
            maxLength={1}
            value={digit}
            onChange={(event) => handleChange(index, event)}
            onKeyDown={(event) => handleKeyDown(index, event)}
            onPaste={index === 0 ? handlePaste : undefined}
            className="h-12 w-12 rounded-md border border-neutral-300 text-center text-body focus:outline-none focus:ring-2 focus:ring-primary-light"
          />
        ))}
      </div>

      {isComplete && (
        <Button variant="primary" onClick={() => onContinue(code)}>
          {auth.verification.continue}
        </Button>
      )}
    </div>
  );
}
