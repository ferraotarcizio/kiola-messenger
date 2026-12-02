"use client";

import { useRef } from "react";
import { Menu } from "@/components/common/Menu";
import { LoginForm, type LoginFormHandle } from "@/components/login/LoginForm";
import { LoginSideBar } from "@/components/login/LoginSideBar";
import { UsersTest } from "@/components/login/UsersTest";
import { getPublicMenuLinks } from "@/helpers/publicMenuLinks";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import { interpolate } from "@/lib/i18n/format";

const CURRENT_YEAR = 2026;

export default function LoginPage() {
  const loginFormRef = useRef<LoginFormHandle>(null);
  const dictionary = useDictionary();

  return (
    <div className="flex min-h-screen w-full flex-col">
      <Menu links={getPublicMenuLinks(dictionary, "register")} />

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

      <footer className="py-6 text-center text-caption text-neutral-500">
        {interpolate(dictionary.footer.copyright, { year: CURRENT_YEAR })}
      </footer>
    </div>
  );
}
