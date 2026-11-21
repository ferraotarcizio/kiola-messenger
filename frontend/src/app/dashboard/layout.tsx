import { ReactNode, Suspense } from "react";
import { DashboardMenu } from "@/components/dashboard/DashboardMenu";
import { Footer } from "@/components/dashboard/Footer";
import { getSession } from "@/lib/auth/getSession";

/**
 * `getSession()` reads `cookies()`, a dynamic API: it must be read inside
 * a `<Suspense>` boundary, otherwise it blocks this layout's static shell
 * (see Next.js "blocking-prerender-runtime", relevant because
 * `cacheComponents` is enabled in next.config.ts). Both the menu and the
 * footer depend on the session, so each gets its own small async Server
 * Component wrapped in Suspense below.
 */
async function DashboardMenuWithSession() {
  const session = await getSession();
  return <DashboardMenu role={session?.role} />;
}

const MENU_FALLBACK = <div className="h-16 w-full border-b border-blue-100 bg-blue-50/95" />;
const FOOTER_FALLBACK = <div className="h-16 w-full border-t border-neutral-200 bg-white" />;

/**
 * Shared chrome for every /dashboard/** route: role-aware menu at the top,
 * footer at the bottom. Without this layout, each dashboard page rendered
 * in isolation and lost the menu/footer when navigating to sub-routes
 * (e.g. /dashboard/countries/list).
 */
export default function DashboardLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen w-full flex-col">
      <Suspense fallback={MENU_FALLBACK}>
        <DashboardMenuWithSession />
      </Suspense>

      <main className="flex flex-1 flex-col items-center bg-neutral-50 px-6 py-10">
        {children}
      </main>

      <Suspense fallback={FOOTER_FALLBACK}>
        <Footer />
      </Suspense>
    </div>
  );
}
