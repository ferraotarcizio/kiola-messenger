"use client";

import { useRouter } from "next/navigation";
import { AddContact } from "@/components/contacts/AddContact";
import { useLocalePath } from "@/lib/i18n/I18nProvider";

/**
 * Route for "Contacts > Add" (contacts are not added to any group).
 * The form is a dialog: the X button and a fully successful save both close it,
 * going to the dashboard.
 */
export default function AddContactPage() {
  const router = useRouter();
  const localePath = useLocalePath();

  return <AddContact onClose={() => router.push(localePath("/dashboard"))} />;
}
