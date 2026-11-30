"use client";

import { Suspense } from "react";
import { AiProviders } from "@/components/providers/ai/AiProviders";

/** Route for "Modelos IA → Listar" and, with `?action=add`, "Modelos IA → Adicionar". */
export default function ListAiModelsPage() {
  // useSearchParams needs a Suspense boundary while cacheComponents is enabled.
  return (
    <Suspense fallback={null}>
      <AiProviders />
    </Suspense>
  );
}
