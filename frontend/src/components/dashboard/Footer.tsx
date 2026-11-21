import { User } from "lucide-react";
import { getSession } from "@/lib/auth/getSession";

const CURRENT_YEAR = new Date().getFullYear();

/**
 * Badge style per institution status: "pending" has a yellow outline, "active" and
 * "approved" (the backend value for an active institution) a bright light green.
 * Other statuses keep the neutral style.
 */
function getStatusClasses(status: string): string {
  switch (status) {
    case "pending":
      return "border-yellow-400 bg-yellow-50 text-yellow-700";
    case "active":
    case "approved":
      return "border-green-400 bg-green-50 text-green-500";
    default:
      return "border-transparent text-blue-700";
  }
}

/**
 * Dashboard footer: user/institution identity on the left, legal links +
 * copyright in the center, institution status on the right.
 * Server Component — reads session claims via `getSession()`.
 */
export async function Footer() {
  const session = await getSession();
  const institution = session?.institution_details ?? null;

  return (
    <footer className="flex w-full items-center justify-between border-t border-neutral-200 bg-white px-6 py-4 text-sm text-neutral-500">
      <div className="flex flex-col">
        <span className="flex items-center gap-1 font-medium text-secondary">
          <User className="h-3.5 w-3.5" />
          {session?.name}
        </span>
        {institution && <span className="text-xs text-blue-700">{institution.name}</span>}
      </div>

      <div className="flex flex-col items-center text-center">
        <div className="flex gap-2">
          <a href="/terms" className="hover:text-secondary">
            Termos
          </a>
          <span>|</span>
          <a href="/privacy" className="hover:text-secondary">
            Privacidade
          </a>
        </div>
        <span className="text-xs text-neutral-400">
          © {CURRENT_YEAR} Kiola Messenger. Todos os direitos reservados.
        </span>
      </div>

      <div className="flex min-w-16 justify-end">
        {institution && (
          <span
            className={`rounded-full border px-2 py-0.5 text-xs ${getStatusClasses(institution.status)}`}
          >
            {institution.status.charAt(0).toUpperCase() + institution.status.slice(1)}
          </span>
        )}
      </div>
    </footer>
  );
}
