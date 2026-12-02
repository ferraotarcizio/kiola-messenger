"use client";

import { Suspense } from "react";
import { AiProviders } from "@/components/providers/ai/AiProviders";

/** Route for "AI models > List" and, with `?action=add`, "AI models > Add". */
export default function ListAiModelsPage() {
  // useSearchParams needs a Suspense boundary while cacheComponents is enabled.
  return (
    <Suspense fallback={null}>
      <AiProviders />
    </Suspense>
  );
}
