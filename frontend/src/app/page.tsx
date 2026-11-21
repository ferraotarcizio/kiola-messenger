import Link from "next/link";

/**
 * Fallback shell for "/". In normal operation, `middleware.ts` redirects
 * "/" to "/login" at the edge before this ever renders. This content only
 * shows if the middleware is bypassed for some reason.
 */
export default function HomePage() {
  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-neutral-50">
      <Link href="/login" className="text-primary underline">
        Ir para o login
      </Link>
    </div>
  );
}
