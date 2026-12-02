"use client";

import { useState } from "react";
import { Menu } from "@/components/common/Menu";
import { EmailVerificationForm } from "@/components/registration/EmailVerificationForm";
import { InstitutionDetailsForm } from "@/components/registration/InstitutionDetailsForm";
import { VerificationCodeDialog } from "@/components/registration/VerificationCodeDialog";
import { getPublicMenuLinks } from "@/helpers/publicMenuLinks";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import { interpolate } from "@/lib/i18n/format";

type Step = "email" | "code" | "details";

const CURRENT_YEAR = 2026;

export default function RegisterPage() {
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [verificationCode, setVerificationCode] = useState("");
  const dictionary = useDictionary();

  return (
    <div className="flex min-h-screen w-full flex-col">
      <Menu links={getPublicMenuLinks(dictionary, "login")} />

      <main className="flex flex-1 flex-col items-center bg-neutral-50 px-6 py-10">
        <div className="flex w-full flex-1 flex-col items-center justify-center">
          <div className="w-[25%] min-w-80">
            <div className="rounded-2xl border border-neutral-100 bg-white p-8 shadow-xl shadow-neutral-900/5">
              <h1 className="mb-6 text-title text-blue-900">
                {dictionary.auth.register.title}
              </h1>

              {step === "email" && (
                <EmailVerificationForm
                  onVerificationSent={(sentEmail) => {
                    setEmail(sentEmail);
                    setStep("code");
                  }}
                />
              )}

              {step === "code" && (
                <VerificationCodeDialog
                  onContinue={(code) => {
                    setVerificationCode(code);
                    setStep("details");
                  }}
                />
              )}

              {step === "details" && (
                <InstitutionDetailsForm email={email} verificationCode={verificationCode} />
              )}
            </div>
          </div>
        </div>
      </main>

      <footer className="py-6 text-center text-caption text-neutral-500">
        {interpolate(dictionary.footer.copyright, { year: CURRENT_YEAR })}
      </footer>
    </div>
  );
}
