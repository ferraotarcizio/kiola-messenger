import { LandingContent } from "@/components/public/LandingContent";
import { PublicShell } from "@/components/public/PublicShell";
import { getDictionary, getLocale } from "@/lib/i18n/server";

/** The home page: what Kiola does, for a visitor who has never seen it. */
export default async function HomePage() {
  const locale = await getLocale();
  const dictionary = await getDictionary();

  return (
    <PublicShell action="login">
      <LandingContent dictionary={dictionary} locale={locale} />
    </PublicShell>
  );
}
