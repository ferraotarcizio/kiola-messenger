import type { Metadata } from "next";
import { LegalDocument } from "@/components/public/LegalDocument";
import { PublicShell } from "@/components/public/PublicShell";
import { getDictionary } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const { legal, meta } = await getDictionary();
  return { title: `${legal.terms.title} · ${meta.title}` };
}

export default async function TermsPage() {
  const { legal } = await getDictionary();

  return (
    <PublicShell action="login">
      <LegalDocument document={legal.terms} notice={legal.notice} />
    </PublicShell>
  );
}
