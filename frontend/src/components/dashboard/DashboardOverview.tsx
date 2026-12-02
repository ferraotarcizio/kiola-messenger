"use client";

import { DashboardCards } from "@/components/dashboard/DashboardCards";
import { BarCard } from "@/components/dashboard/DashboardCards/BarCard";
import { CircularCard } from "@/components/dashboard/DashboardCards/CircularCard";
import { GraphCard } from "@/components/dashboard/DashboardCards/GraphCard";
import { NumberCard } from "@/components/dashboard/DashboardCards/NumberCard";
import { institutionCards, platformCards } from "@/lib/dashboard";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { DashboardSummary } from "@/types/dashboard";

/**
 * The cards of the dashboard for one summary. What is drawn follows the `scope` that the backend
 * decided from the verified JWT, never a role decoded in the browser.
 *
 * Spans, on a 4 column grid (1024 px and up): an institution has two numbers of two columns, the
 * bars of two columns, two rings of one column and the line chart on the whole row. The platform
 * has the bars of two columns and one column for each of the other cards. On two columns (768 px)
 * the bars and the line chart take the whole row.
 *
 * It is a Client Component because the cards read the dictionary and the locale of the page with
 * hooks; the summary it receives is plain data, so the Server Component above can pass it.
 */
export function DashboardOverview({ summary }: { summary: DashboardSummary }) {
  const dictionary = useDictionary();
  if (summary.scope === "platform") {
    const cards = platformCards(summary, dictionary);
    return (
      <DashboardCards ariaLabel={dictionary.dashboard.overview.platformRegion}>
        <BarCard {...cards.institutions} className="md:col-span-2" />
        <NumberCard {...cards.contacts} />
        <NumberCard {...cards.groups} />
        <CircularCard {...cards.messages} />
      </DashboardCards>
    );
  }
  const cards = institutionCards(summary, dictionary);
  return (
    <DashboardCards ariaLabel={dictionary.dashboard.overview.institutionRegion}>
      <NumberCard {...cards.documents} className="lg:col-span-2" />
      <NumberCard {...cards.awaitingAttention} className="lg:col-span-2" />
      <BarCard {...cards.conversations} className="md:col-span-2" />
      <CircularCard {...cards.groups} />
      <CircularCard {...cards.contacts} />
      <GraphCard {...cards.messages} className="md:col-span-2 lg:col-span-4" />
    </DashboardCards>
  );
}
