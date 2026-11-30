"use client";

import { Suspense } from "react";
import { Providers } from "@/components/providers/messages/Providers";

/** Route for "Providers → Listar" and, with `?action=add`, "Providers → Adicionar". */
export default function ListProvidersPage() {
  // useSearchParams needs a Suspense boundary while cacheComponents is enabled.
  return (
    <Suspense fallback={null}>
      <Providers />
    </Suspense>
  );
}
