"use client";

import { AddCountryDialog } from "@/components/admin/countries/AddCountryDialog";
import { useRouter } from "next/navigation";
import { useLocalePath } from "@/lib/i18n/I18nProvider";

/** Standalone route for "Countries > Add", independent from "List". */
export default function AddCountryPage() {
  const router = useRouter();
  const localePath = useLocalePath();

  return (
    <AddCountryDialog
      onClose={() => router.push(localePath("/dashboard"))}
      onCreated={() => router.push(localePath("/dashboard/countries/list"))}
    />
  );
}
