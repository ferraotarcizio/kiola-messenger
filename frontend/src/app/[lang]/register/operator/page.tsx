"use client";

import { Suspense } from "react";
import { Menu } from "@/components/common/Menu";
import { OperatorDetailsForm } from "@/components/registration/OperatorDetailsForm";
import { getPublicMenuLinks } from "@/helpers/publicMenuLinks";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import { interpolate } from "@/lib/i18n/format";

const CURRENT_YEAR = 2026;

/** Public page opened from the invitation email: /register/operator?token=<token>. */
export default function OperatorRegistrationPage() {
  const dictionary = useDictionary();

  return (
    <div className="flex min-h-screen w-full flex-col">
      {/* Same menu as the other public pages, without the Register / Sign in link. */}
      <Menu links={getPublicMenuLinks(dictionary, null)} />

      <main className="flex flex-1 flex-col items-center bg-neutral-50 px-6 py-10">
        <div className="flex w-full flex-1 flex-col items-center justify-center">
          <div className="w-[25%] min-w-80">
            <div className="rounded-2xl border border-neutral-100 bg-white p-8 shadow-xl shadow-neutral-900/5">
              <h1 className="mb-6 text-title text-blue-900">
                {dictionary.auth.operator.title}
              </h1>

              {/* useSearchParams needs a Suspense boundary while cacheComponents is enabled. */}
              <Suspense fallback={null}>
                <OperatorDetailsForm />
              </Suspense>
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
