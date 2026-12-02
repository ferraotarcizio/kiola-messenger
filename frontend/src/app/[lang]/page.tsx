import Link from "next/link";
import { localePath } from "@/lib/i18n/config";
import { getDictionary, getLocale } from "@/lib/i18n/server";

/**
 * Fallback shell for "/{locale}". The proxy sends "/" to "/{locale}/login" at the edge, so this
 * content only shows when someone opens the bare locale path, for example "/pt".
 */
export default async function HomePage() {
  const locale = await getLocale();
  const dictionary = await getDictionary();

  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-neutral-50">
      <Link href={localePath(locale, "/login")} className="text-primary underline">
        {dictionary.landing.goToLogin}
      </Link>
    </div>
  );
}
