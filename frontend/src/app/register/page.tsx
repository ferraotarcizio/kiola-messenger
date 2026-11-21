"use client";

import { useState } from "react";
import { EmailVerificationForm } from "@/components/registration/EmailVerificationForm";
import { InstitutionDetailsForm } from "@/components/registration/InstitutionDetailsForm";
import { VerificationCodeDialog } from "@/components/registration/VerificationCodeDialog";

type Step = "email" | "code" | "details";

import { Sparkles, BookOpen, Mail, LogIn } from "lucide-react";
import { Menu } from "@/components/common/Menu";

const MENU_LINKS = [
  { label: "Funcionalidades", href: "#features", icon: Sparkles },
  { label: "Tutoriais", href: "/tutorials", icon: BookOpen },
  { label: "Contacto", href: "/contact", icon: Mail },
  { label: "Login", href: "/login", highlight: true, icon: LogIn },
];

export default function RegisterPage() {
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [verificationCode, setVerificationCode] = useState("");

  return (
    <div className="flex min-h-screen w-full flex-col">
      <Menu links={MENU_LINKS} />

      <main className="flex flex-1 flex-col items-center bg-neutral-50 px-6 py-10">
        <div className="flex w-full flex-1 flex-col items-center justify-center">
          <div className="w-[25%] min-w-80">
            <div className="rounded-2xl border border-neutral-100 bg-white p-8 shadow-xl shadow-neutral-900/5">
              <h1 className="mb-6 text-base font-bold text-blue-900">Registar instituição</h1>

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

      <footer className="py-6 text-center text-xs text-neutral-400">
        © 2026 Kiola Messenger. Todos os direitos reservados.
      </footer>
    </div>
  );
}
