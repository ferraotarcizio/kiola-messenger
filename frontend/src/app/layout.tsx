import type { Metadata } from "next";
import { Geist_Mono, Inter, Noto_Serif_Display } from "next/font/google";
import "./globals.css";

// Body text: Inter, a variable font made for screens. Titles: Noto Serif Display. Both are
// downloaded when the app is built and served from the same domain (next/font), and `latin` and
// `latin-ext` cover the accents of Portuguese. The CSS variables are used in `globals.css`, so to
// change a typeface, change it here and the name of the variable there stays the same.
const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin", "latin-ext"],
  display: "swap",
});

const notoSerifDisplay = Noto_Serif_Display({
  variable: "--font-noto-serif-display",
  subsets: ["latin", "latin-ext"],
  display: "swap",
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Kiola Messenger",
  description: "Kiola Messenger — institutional SMS communication platform",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${notoSerifDisplay.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
