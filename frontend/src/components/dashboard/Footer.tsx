import { User } from "lucide-react";
import { getSession } from "@/lib/auth/getSession";
import { localePath } from "@/lib/i18n/config";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import { interpolate } from "@/lib/i18n/format";
import { getDictionary, getLocale } from "@/lib/i18n/server";

const CURRENT_YEAR = new Date().getFullYear();

/**
 * Badge style per institution status: "pending" has a yellow outline, "active" and
 * "approved" (the backend value for an active institution) a light green background.
 * Other statuses keep the neutral style. The text colours are dark enough for a contrast
 * ratio of at least 4.5:1 on their background (checked by `Footer.contrast.test.ts`).
 */
function getStatusClasses(status: string): string {
  switch (status) {
    case "pending":
      return "border-yellow-400 bg-yellow-50 text-yellow-800";
    case "active":
    case "approved":
      return "border-green-400 bg-green-50 text-green-800";
    default:
      return "border-transparent text-blue-700";
  }
}

/**
 * Label of an institution status: the dictionary text for the known statuses, otherwise the raw
 * API value with a capital first letter.
 */
function getStatusLabel(status: string, labels: Dictionary["footer"]["status"]): string {
  if (Object.hasOwn(labels, status)) {
    return labels[status as keyof typeof labels];
  }
  return status.charAt(0).toUpperCase() + status.slice(1);
}

/**
 * Dashboard footer: user/institution identity on the left, legal links +
 * copyright in the center, institution status on the right.
 * Server Component — reads session claims via `getSession()`.
 */
export async function Footer() {
  const session = await getSession();
  const locale = await getLocale();
  const dictionary = await getDictionary();
  const { footer } = dictionary;
  const institution = session?.institution_details ?? null;

  return (
    <footer className="flex w-full items-center justify-between border-t border-neutral-200 bg-white px-6 py-4 text-caption text-neutral-500">
      <div className="flex flex-col">
        <span className="flex items-center gap-1 text-body font-bold text-secondary">
          <User className="h-3.5 w-3.5" />
          {session?.name}
        </span>
        {institution && <span className="text-caption text-blue-700">{institution.name}</span>}
      </div>

      <div className="flex flex-col items-center text-center">
        <div className="flex gap-2">
          <a href={localePath(locale, "/terms")} className="hover:text-secondary">
            {footer.terms}
          </a>
          <span>|</span>
          <a href={localePath(locale, "/privacy")} className="hover:text-secondary">
            {footer.privacy}
          </a>
        </div>
        <span className="text-caption text-neutral-500">
          {interpolate(footer.copyright, { year: CURRENT_YEAR })}
        </span>
      </div>

      <div className="flex min-w-16 justify-end">
        {institution && (
          <span
            className={`rounded-full border px-2 py-0.5 text-caption ${getStatusClasses(institution.status)}`}
          >
            {getStatusLabel(institution.status, footer.status)}
          </span>
        )}
      </div>
    </footer>
  );
}
