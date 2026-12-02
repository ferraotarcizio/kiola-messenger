import { NotFoundContent } from "@/components/public/NotFoundContent";
import { PublicShell } from "@/components/public/PublicShell";
import { getDictionary, getLocale } from "@/lib/i18n/server";

/** Shown inside the layout of the language, for `notFound()` and for any address with no page. */
export default async function NotFound() {
  const locale = await getLocale();
  const dictionary = await getDictionary();

  return (
    <PublicShell action="login">
      <NotFoundContent dictionary={dictionary} locale={locale} />
    </PublicShell>
  );
}
