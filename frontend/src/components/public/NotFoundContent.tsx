import { Ghost } from "lucide-react";
import { ButtonLink } from "@/components/common/ButtonLink";
import { localePath, type Locale } from "@/lib/i18n/config";
import type { Dictionary } from "@/lib/i18n/dictionaries";

interface NotFoundContentProps {
  dictionary: Dictionary;
  locale: Locale;
}

/** The page for an address that does not exist: a light touch, the product line, and two ways out. */
export function NotFoundContent({ dictionary, locale }: NotFoundContentProps) {
  const { notFound, landing } = dictionary;

  return (
    <section className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center gap-5 px-6 py-16 text-center">
      <Ghost className="size-20 text-blue-700" aria-hidden="true" />
      <h1 className="text-title text-secondary md:text-metric">{notFound.title}</h1>
      <p className="text-body text-secondary">{notFound.text}</p>
      <p className="text-caption text-neutral-500">{landing.hero.title}</p>
      <div className="flex flex-wrap justify-center gap-3">
        <ButtonLink href={localePath(locale, "/")}>{notFound.home}</ButtonLink>
        <ButtonLink href={localePath(locale, "/login")} variant="action">
          {notFound.signIn}
        </ButtonLink>
      </div>
    </section>
  );
}
