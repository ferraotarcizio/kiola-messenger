import type { Dictionary } from "@/lib/i18n/dictionaries";

type LegalText = Dictionary["legal"]["terms"];

interface LegalDocumentProps {
  document: LegalText;
  /** The notice that says this is a prototype without a legal review. */
  notice: string;
}

/** A legal page (Terms or Privacy): title, date, the notice, and numbered sections. */
export function LegalDocument({ document, notice }: LegalDocumentProps) {
  return (
    <article className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-6 py-12">
      <header className="flex flex-col gap-2">
        <h1 className="text-title text-secondary md:text-metric">{document.title}</h1>
        <p className="text-caption text-neutral-500">{document.updated}</p>
      </header>

      <p className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-caption text-secondary">
        {notice}
      </p>

      {document.sections.map((section, index) => (
        <section key={section.heading} className="flex flex-col gap-2">
          <h2 className="text-title text-secondary">
            {index + 1}. {section.heading}
          </h2>
          <p className="text-body text-secondary">{section.body}</p>
        </section>
      ))}
    </article>
  );
}
