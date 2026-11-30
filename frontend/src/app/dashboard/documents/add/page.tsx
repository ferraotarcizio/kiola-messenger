"use client";

import { useRouter } from "next/navigation";
import { UploadDocuments } from "@/components/documents/UploadDocuments";

/**
 * Route for "Documentos → Adicionar". The form is a dialog: the X button goes to the
 * dashboard. A document being processed keeps running in the background.
 */
export default function AddDocumentPage() {
  const router = useRouter();
  return <UploadDocuments onClose={() => router.push("/dashboard")} />;
}
