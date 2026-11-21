"use client";

import { useRef } from "react";
import { Sparkles, BookOpen, Mail, UserPlus } from "lucide-react";
import { Menu } from "@/components/common/Menu";
import { LoginForm, type LoginFormHandle } from "@/components/login/LoginForm";
import { LoginSideBar } from "@/components/login/LoginSideBar";
import { UsersTest } from "@/components/login/UsersTest";

const CURRENT_YEAR = 2026;

const MENU_LINKS = [
  { label: "Funcionalidades", href: "#features", icon: Sparkles },
  { label: "Tutoriais", href: "/tutorials", icon: BookOpen },
  { label: "Contacto", href: "/contact", icon: Mail },
  { label: "Registrar", href: "/register", highlight: true, icon: UserPlus },
];

export default function LoginPage() {
  const loginFormRef = useRef<LoginFormHandle>(null);

  return (
    <div className="flex min-h-screen w-full flex-col">
      <Menu links={MENU_LINKS} />

      <main className="flex flex-1 flex-col items-center bg-neutral-50 px-6 py-10">
        <div className="flex w-full flex-1 flex-col items-center justify-center">
          <div className="w-[25%] min-w-80">
            <div className="rounded-2xl border border-neutral-100 bg-white p-8 shadow-xl shadow-neutral-900/5">
              <LoginForm ref={loginFormRef} />
            </div>

            <div className="mt-4 flex justify-center">
              <UsersTest
                onSelect={(email, password) => {
                  loginFormRef.current?.fillCredentials(email, password);
                }}
              />
            </div>
          </div>
        </div>

        <div className="mt-auto w-[60%] min-w-72">
          <LoginSideBar />
        </div>
      </main>

      <footer className="py-6 text-center text-xs text-neutral-400">
        © {CURRENT_YEAR} Kiola Messenger. Todos os direitos reservados.
      </footer>
    </div>
  );
}
