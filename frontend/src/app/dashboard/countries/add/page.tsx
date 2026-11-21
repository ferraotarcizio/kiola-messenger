"use client";

import { AddCountryDialog } from "@/components/admin/countries/AddCountryDialog";
import { useRouter } from "next/navigation";


/** Standalone route for "Países → Adicionar", independent from "Listar". */
export default function AddCountryPage() {
  const router = useRouter();

  return (
    <AddCountryDialog
      onClose={() => router.push("/dashboard")}
      onCreated={() => router.push("/dashboard/countries/list")}
    />
  );
}
