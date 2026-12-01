import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Testing Library only cleans up on its own when the test functions are globals. They are not,
// so every test removes what it rendered.
afterEach(() => {
  cleanup();
});
