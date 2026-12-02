import type { Metadata } from "next";
import { fontVariables } from "@/lib/fonts";
import { LOCALES, LOCALE_TAGS } from "@/lib/i18n/config";
import { I18nProvider } from "@/lib/i18n/I18nProvider";
import { getDictionary, getLocale } from "@/lib/i18n/server";
import "../globals.css";

// Cache Components needs a value for every root parameter, and both languages are known.
export function generateStaticParams() {
  return LOCALES.map((lang) => ({ lang }));
}

export async function generateMetadata(): Promise<Metadata> {
  const dictionary = await getDictionary();
  return {
    title: dictionary.meta.title,
    description: dictionary.meta.description,
  };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const locale = await getLocale();
  const dictionary = await getDictionary();

  return (
    <html lang={LOCALE_TAGS[locale]} className={`${fontVariables} h-full antialiased`}>
      <body className="min-h-full flex flex-col">
        <I18nProvider locale={locale} dictionary={dictionary}>
          {children}
        </I18nProvider>
      </body>
    </html>
  );
}
