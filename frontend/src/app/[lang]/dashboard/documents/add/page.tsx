"use client";

import { useRouter } from "next/navigation";
import { UploadDocuments } from "@/components/documents/UploadDocuments";
import { useLocalePath } from "@/lib/i18n/I18nProvider";

/**
 * Route for "Documents > Add". The form is a dialog: the X button goes to the
 * dashboard. A document being processed keeps running in the background.
 */
export default function AddDocumentPage() {
  const router = useRouter();
  const localePath = useLocalePath();
  return <UploadDocuments onClose={() => router.push(localePath("/dashboard"))} />;
}
