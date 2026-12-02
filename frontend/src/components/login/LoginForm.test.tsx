import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import { LoginForm } from "./LoginForm";

const push = vi.fn();

vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

beforeEach(() => push.mockReset());
afterEach(cleanup);

describe("Forgot my password", () => {
  test("opens a dialog that says that the reset is coming soon, and does not navigate", () => {
    renderWithI18n(<LoginForm />, "en");
    expect(screen.queryByRole("dialog")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Forgot my password" }));

    const dialog = screen.getByRole("dialog");
    expect(dialog.textContent).toContain("coming soon");
    expect(dialog.textContent).toContain("administrator of your institution");
    expect(push).not.toHaveBeenCalled();
  });

  test("speaks Portuguese in Portuguese", () => {
    renderWithI18n(<LoginForm />, "pt");
    fireEvent.click(screen.getByRole("button", { name: "Esqueci-me da palavra-passe" }));

    expect(screen.getByRole("dialog").textContent).toContain("em breve");
  });

  test("closes with Ok", () => {
    renderWithI18n(<LoginForm />, "en");
    fireEvent.click(screen.getByRole("button", { name: "Forgot my password" }));
    fireEvent.click(screen.getByRole("button", { name: /^ok$/i }));

    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
