"use client";

import { Suspense } from "react";
import { Sparkles, BookOpen, Mail } from "lucide-react";
import { Menu } from "@/components/common/Menu";
import { OperatorDetailsForm } from "@/components/registration/OperatorDetailsForm";

// Same menu as the public pages, without the "Registrar" / "Login" links.
const MENU_LINKS = [
  { label: "Funcionalidades", href: "#features", icon: Sparkles },
  { label: "Tutoriais", href: "/tutorials", icon: BookOpen },
  { label: "Contacto", href: "/contact", icon: Mail },
];

/** Public page opened from the invitation email: /register/operator?token=<token>. */
export default function OperatorRegistrationPage() {
  return (
    <div className="flex min-h-screen w-full flex-col">
      <Menu links={MENU_LINKS} />

      <main className="flex flex-1 flex-col items-center bg-neutral-50 px-6 py-10">
        <div className="flex w-full flex-1 flex-col items-center justify-center">
          <div className="w-[25%] min-w-80">
            <div className="rounded-2xl border border-neutral-100 bg-white p-8 shadow-xl shadow-neutral-900/5">
              <h1 className="mb-6 text-base font-bold text-blue-900">Registar operador</h1>

              {/* useSearchParams needs a Suspense boundary while cacheComponents is enabled. */}
              <Suspense fallback={null}>
                <OperatorDetailsForm />
              </Suspense>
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
