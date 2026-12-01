import { render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { GlowBorder, delayFor } from "@/components/dashboard/GlowBorder";
import { CardFrame } from "@/components/dashboard/DashboardCards/CardFrame";

function glow(container: HTMLElement): SVGSVGElement {
  return container.querySelector("svg[data-glow-border]") as SVGSVGElement;
}

describe("GlowBorder", () => {
  test("is a decoration: hidden from assistive technology and never takes a click", () => {
    const { container } = render(<GlowBorder />);
    const svg = glow(container);
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    expect(svg.getAttribute("focusable")).toBe("false");
    expect(svg.getAttribute("class")).toContain("pointer-events-none");
    expect(screen.queryByRole("img")).toBeNull();
  });

  test("covers its parent and its dots can go over the edge", () => {
    const { container } = render(<GlowBorder />);
    const classes = glow(container).getAttribute("class")!;
    expect(classes).toContain("absolute");
    expect(classes).toContain("inset-0");
    expect(classes).toContain("size-full");
    expect(classes).toContain("overflow-visible");
  });

  test("draws the faint line and two layers of dots on the same rounded rectangle", () => {
    const { container } = render(<GlowBorder />);
    const rects = Array.from(glow(container).querySelectorAll("rect"));
    expect(rects).toHaveLength(3);
    for (const rect of rects) {
      // The size is relative, the corners follow the 12 px of the card, and `pathLength` makes
      // the dash pattern mean the same on a small card and on a wide one.
      expect(rect.getAttribute("width")).toBe("100%");
      expect(rect.getAttribute("height")).toBe("100%");
      expect(rect.getAttribute("rx")).toBe("12");
      expect(rect.getAttribute("pathLength")).toBe("100");
      expect(rect.getAttribute("fill")).toBe("none");
    }
  });

  test("the dots are zero-length dashes with round ends, four to a lap", () => {
    const { container } = render(<GlowBorder />);
    const [, halo, core] = Array.from(glow(container).querySelectorAll("rect"));
    for (const dots of [halo, core]) {
      expect(dots.getAttribute("stroke-linecap")).toBe("round");
      const [dash, gap] = dots.getAttribute("stroke-dasharray")!.split(" ").map(Number);
      expect(dash).toBeLessThan(0.01);
      // A period of 25 out of 100 gives four dots, and it has to match the offset of the keyframes.
      expect(dash + gap).toBeCloseTo(25, 6);
      expect(dots.getAttribute("class")).toContain("animate-card-dots");
    }
    expect(Number(halo.getAttribute("stroke-width"))).toBeGreaterThan(
      Number(core.getAttribute("stroke-width")),
    );
  });

  test("the dots stop and hide for people who asked for less motion, and the faint line stays", () => {
    const { container } = render(<GlowBorder />);
    const svg = glow(container);
    const [line, halo, core] = Array.from(svg.querySelectorAll("rect"));
    expect(line.getAttribute("class")).not.toContain("animate");
    expect(svg.querySelector("g")?.getAttribute("class")).toContain("motion-reduce:hidden");
    expect(halo.getAttribute("class")).toContain("motion-reduce:animate-none");
    expect(core.getAttribute("class")).toContain("motion-reduce:animate-none");
  });

  test("moves the dots ahead by the delay it receives", () => {
    const { container } = render(<GlowBorder delaySeconds={7} />);
    const [, halo, core] = Array.from(glow(container).querySelectorAll("rect"));
    expect(halo.getAttribute("style")).toContain("animation-delay: -7s");
    expect(core.getAttribute("style")).toContain("animation-delay: -7s");
  });
});

describe("delayFor", () => {
  test("is a whole number from 0 to 9", () => {
    for (const text of ["", "Documentos", "Por atender", "Estado das conversas", "Mensagens por mês", "ç"]) {
      const delay = delayFor(text);
      expect(Number.isInteger(delay)).toBe(true);
      expect(delay).toBeGreaterThanOrEqual(0);
      expect(delay).toBeLessThan(10);
    }
  });

  test("is always the same for the same text, so the server and the browser agree", () => {
    expect(delayFor("Grupos")).toBe(delayFor("Grupos"));
  });

  test("gives the cards of a dashboard different places in the lap", () => {
    const titles = ["Documentos", "Por atender", "Estado das conversas", "Grupos", "Contactos", "Mensagens por mês"];
    expect(new Set(titles.map(delayFor)).size).toBeGreaterThan(3);
  });
});

describe("CardFrame with the border", () => {
  test("every card has the glowing border, after its content, and a raised shadow", () => {
    const { container } = render(
      <CardFrame title="Grupos">
        <p>body</p>
      </CardFrame>,
    );
    const frame = container.firstElementChild as HTMLElement;
    expect(frame.className).toContain("relative");
    expect(frame.className).toContain("shadow-lg");
    expect(frame.className).not.toContain("shadow-sm");
    expect(frame.className).toContain("hover:-translate-y-0.5");
    expect(frame.className).toContain("motion-reduce:hover:translate-y-0");
    expect(glow(container)).not.toBeNull();
    // The decoration comes last, so what is read stays first.
    expect(frame.lastElementChild).toBe(glow(container));
    expect(screen.getByRole("heading", { name: "Grupos" })).not.toBeNull();
  });

  test("the border does not hide the card from the tests that look for the chart", () => {
    const { container } = render(
      <CardFrame title="Grupos">
        <p>body</p>
      </CardFrame>,
    );
    expect(container.querySelectorAll("svg[data-glow-border]")).toHaveLength(1);
  });
});

describe("the animation in globals.css", () => {
  const css = readFileSync("src/app/globals.css", "utf-8");

  test("defines the keyframes that bring the dash pattern back to where it started", () => {
    expect(css).toMatch(/@keyframes card-dots\s*\{\s*to\s*\{\s*stroke-dashoffset:\s*-25;/);
  });

  test("defines the utility the dots use, as a lap that never stops", () => {
    expect(css).toMatch(/--animate-card-dots:\s*card-dots\s+\d+s\s+linear\s+infinite/);
  });
});
