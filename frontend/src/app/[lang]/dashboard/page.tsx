import { Suspense } from "react";
import { DashboardContent } from "@/components/dashboard/DashboardContent";
import { getDictionary } from "@/lib/i18n/server";

// The same width as the cards container, so the loading text lines up with the cards.
const CONTENT_WIDTH = "w-[99.6%] md:w-[85%] lg:w-[60%]";

/**
 * The dashboard. `DashboardContent` reads the session cookie and asks the backend for the
 * numbers, so it sits inside `Suspense` (see the comment of that component).
 *
 * There is no visible title: the cards speak for themselves. The heading stays for screen
 * readers, because a page needs one `h1`.
 */
export default async function DashboardPage() {
  const { dashboard, common } = await getDictionary();
  return (
    <div className="flex w-full flex-col items-center gap-5">
      <h1 className="sr-only">{dashboard.title}</h1>
      <Suspense
        fallback={
          <p role="status" className={`text-body text-neutral-500 ${CONTENT_WIDTH}`}>
            {common.loading}
          </p>
        }
      >
        <DashboardContent />
      </Suspense>
    </div>
  );
}
