import { AlertCircle } from "lucide-react";
import { DashboardOverview } from "@/components/dashboard/DashboardOverview";
import { getDashboardSummary } from "@/lib/api/dashboard";
import { getSessionToken } from "@/lib/auth/getSession";

function ErrorBlock({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="flex w-[99.6%] items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error md:w-[85%] lg:w-[60%]"
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

/**
 * The body of the dashboard page: reads the session, asks the backend for the numbers and draws
 * the cards, or says why it cannot.
 *
 * It is an `async` Server Component that reads `cookies()`, so the page has to render it inside a
 * `Suspense` (with `cacheComponents` on, it would block the static shell otherwise). The token is
 * in an httpOnly cookie, which the server can read, so no route handler is needed.
 */
export async function DashboardContent() {
  const token = await getSessionToken();
  if (!token) {
    return <ErrorBlock message="Sessão inválida. Inicie sessão novamente." />;
  }
  const result = await getDashboardSummary(token);
  if (!result.success || !result.data) {
    return <ErrorBlock message={result.message} />;
  }
  return <DashboardOverview summary={result.data} />;
}
