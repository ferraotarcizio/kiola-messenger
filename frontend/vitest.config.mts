import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Unit tests of the pure functions and of the synchronous components (see the Next.js guide
// "How to set up Vitest"). `async` Server Components are not covered: they need an E2E test.
// Vite resolves the `@/` alias of tsconfig.json by itself, so no plugin is needed for it.
export default defineConfig({
  plugins: [react()],
  resolve: { tsconfigPaths: true },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["./vitest.setup.ts"],
  },
});
