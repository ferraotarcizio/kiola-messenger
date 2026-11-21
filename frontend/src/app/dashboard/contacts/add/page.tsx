"use client";

import { useRouter } from "next/navigation";
import { AddContact } from "@/components/contacts/AddContact";

/**
 * Route for "Contactos → Adicionar" (contacts are not added to any group).
 * The form is a dialog: the X button and a fully successful save both close it,
 * going to the dashboard.
 */
export default function AddContactPage() {
  const router = useRouter();

  return <AddContact onClose={() => router.push("/dashboard")} />;
}
