import {
  Bot,
  Building2,
  ChartColumn,
  FileSearch,
  MessageCircleQuestion,
  MessageSquareReply,
  Send,
  Smartphone,
  UserRoundCheck,
  type LucideIcon,
} from "lucide-react";
import { ButtonLink } from "@/components/common/ButtonLink";
import { localePath, type Locale } from "@/lib/i18n/config";
import type { Dictionary } from "@/lib/i18n/dictionaries";

/** One icon for each feature, in the order of `landing.features.items`. */
const FEATURE_ICONS: LucideIcon[] = [
  MessageSquareReply,
  FileSearch,
  UserRoundCheck,
  ChartColumn,
  Building2,
  Smartphone,
];

/** One icon for each step, in the order of `landing.steps.items`. */
const STEP_ICONS: LucideIcon[] = [Send, MessageCircleQuestion, Bot];

interface LandingContentProps {
  dictionary: Dictionary;
  locale: Locale;
}

/**
 * The home page: the product line, the features and how it works. A plain component that takes
 * the dictionary, so a test can render it without the Next.js server.
 */
export function LandingContent({ dictionary, locale }: LandingContentProps) {
  const { hero, features, steps } = dictionary.landing;

  return (
    <>
      <section className="mx-auto flex w-full max-w-5xl flex-col items-center gap-6 px-6 py-16 text-center md:py-24">
        <h1 className="max-w-4xl text-title text-secondary md:text-metric">{hero.title}</h1>
        <p className="max-w-3xl text-body text-neutral-500">{hero.text}</p>
        <div className="flex flex-wrap justify-center gap-3">
          <ButtonLink href={localePath(locale, "/login")}>{hero.signIn}</ButtonLink>
          <ButtonLink href={localePath(locale, "/register")} variant="action">
            {hero.register}
          </ButtonLink>
        </div>
      </section>

      <section id="features" className="scroll-mt-20 border-y border-neutral-200 bg-white px-6 py-14">
        <div className="mx-auto flex max-w-6xl flex-col gap-8">
          <div className="flex flex-col gap-2 text-center">
            <h2 className="text-title text-secondary">{features.title}</h2>
            <p className="text-body text-neutral-500">{features.subtitle}</p>
          </div>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {features.items.map((item, index) => {
              const Icon = FEATURE_ICONS[index];
              return (
                <li
                  key={item.title}
                  className="flex flex-col gap-3 rounded-xl border border-neutral-200 bg-white p-5 shadow-sm"
                >
                  <span className="flex size-11 items-center justify-center rounded-full bg-blue-50 text-blue-700">
                    <Icon className="size-6" aria-hidden="true" />
                  </span>
                  <h3 className="text-body text-secondary">{item.title}</h3>
                  <p className="text-caption text-neutral-500">{item.text}</p>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <section id="how-it-works" className="scroll-mt-20 px-6 py-14">
        <div className="mx-auto flex max-w-5xl flex-col gap-8">
          <h2 className="text-center text-title text-secondary">{steps.title}</h2>
          <ol className="grid gap-4 md:grid-cols-3">
            {steps.items.map((item, index) => {
              const Icon = STEP_ICONS[index];
              return (
                <li
                  key={item.title}
                  className="flex flex-col gap-3 rounded-xl border border-neutral-200 bg-white p-5 shadow-sm"
                >
                  <span className="flex items-center gap-3">
                    <span className="flex size-9 items-center justify-center rounded-full bg-primary text-body font-title text-white">
                      {index + 1}
                    </span>
                    <Icon className="size-6 text-blue-700" aria-hidden="true" />
                  </span>
                  <h3 className="text-body text-secondary">{item.title}</h3>
                  <p className="text-caption text-neutral-500">{item.text}</p>
                </li>
              );
            })}
          </ol>
        </div>
      </section>
    </>
  );
}
