import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { Button } from "./Button";

afterEach(cleanup);

function classesOf(name: string): string[] {
  return screen.getByRole("button", { name }).className.split(/\s+/);
}

describe("Button sizes", () => {
  test("the default size uses the button text token and a minimum height for it", () => {
    render(<Button>Save</Button>);
    const classes = classesOf("Save");
    expect(classes).toContain("text-button");
    expect(classes).toContain("min-h-10");
    expect(classes).not.toContain("text-caption");
  });

  test("the small size uses the caption token and a lower height, and never both sizes", () => {
    render(<Button size="small">Forgot</Button>);
    const classes = classesOf("Forgot");
    expect(classes).toContain("text-caption");
    expect(classes).toContain("min-h-8");
    expect(classes).not.toContain("text-button");
    expect(classes).not.toContain("min-h-10");
  });

  test("the label stays on one line", () => {
    render(<Button>Save</Button>);
    expect(classesOf("Save")).toContain("whitespace-nowrap");
  });

  test("a caller's class is added and the variant is kept", () => {
    render(
      <Button variant="action" className="w-full">
        Wide
      </Button>,
    );
    const classes = classesOf("Wide");
    expect(classes).toContain("w-full");
    expect(classes).toContain("bg-neutral-100");
  });

  test("loading disables the button", () => {
    render(<Button loading>Busy</Button>);
    expect((screen.getByRole("button", { name: "Busy" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
