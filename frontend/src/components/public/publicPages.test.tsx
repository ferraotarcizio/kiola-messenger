import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import { LandingContent } from "./LandingContent";
import { LegalDocument } from "./LegalDocument";
import { NotFoundContent } from "./NotFoundContent";

afterEach(cleanup);

const LOCALES = ["pt", "en"] as const;

describe("the home page", () => {
  test.each(LOCALES)("has one h1, the product line, and the two buttons (%s)", (locale) => {
    const dictionary = testDictionary(locale);
    render(<LandingContent dictionary={dictionary} locale={locale} />);

    const headings = screen.getAllByRole("heading", { level: 1 });
    expect(headings).toHaveLength(1);
    expect(headings[0].textContent).toBe(dictionary.landing.hero.title);
    expect(screen.getByText(dictionary.landing.hero.text)).toBeTruthy();

    expect(screen.getByRole("link", { name: dictionary.landing.hero.signIn }).getAttribute("href")).toBe(
      `/${locale}/login`,
    );
    expect(
      screen.getByRole("link", { name: dictionary.landing.hero.register }).getAttribute("href"),
    ).toBe(`/${locale}/register`);
  });

  test("the product line is the one of the brief", () => {
    render(<LandingContent dictionary={testDictionary("en")} locale="en" />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
      "Turn one-way SMS announcements into two-way conversations, answered by AI using your approved documents.",
    );
  });

  test.each(LOCALES)("has the two sections that the menu points to (%s)", (locale) => {
    const { container } = render(<LandingContent dictionary={testDictionary(locale)} locale={locale} />);
    expect(container.querySelector("section#features")).not.toBeNull();
    expect(container.querySelector("section#how-it-works")).not.toBeNull();
  });

  test.each(LOCALES)("shows six features and three steps (%s)", (locale) => {
    const dictionary = testDictionary(locale);
    const { container } = render(<LandingContent dictionary={dictionary} locale={locale} />);

    const features = container.querySelector("#features")!;
    expect(within(features as HTMLElement).getAllByRole("listitem")).toHaveLength(6);
    const steps = container.querySelector("#how-it-works")!;
    expect(within(steps as HTMLElement).getAllByRole("listitem")).toHaveLength(3);

    for (const item of dictionary.landing.features.items) {
      expect(screen.getByRole("heading", { name: item.title, level: 3 })).toBeTruthy();
    }
  });

  test("the steps are numbered 1, 2, 3", () => {
    const { container } = render(<LandingContent dictionary={testDictionary("en")} locale="en" />);
    const numbers = [...container.querySelectorAll("#how-it-works ol li")].map(
      (li) => li.querySelector("span span")?.textContent,
    );
    expect(numbers).toEqual(["1", "2", "3"]);
  });
});

describe("the legal pages", () => {
  test.each(LOCALES)("Terms and Privacy have a title, a date, the notice and numbered sections (%s)", (locale) => {
    const { legal } = testDictionary(locale);

    for (const document of [legal.terms, legal.privacy]) {
      render(<LegalDocument document={document} notice={legal.notice} />);

      expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(document.title);
      expect(screen.getByText(document.updated)).toBeTruthy();
      expect(screen.getByText(legal.notice)).toBeTruthy();
      const sections = screen.getAllByRole("heading", { level: 2 });
      expect(sections).toHaveLength(document.sections.length);
      expect(sections[0].textContent).toBe(`1. ${document.sections[0].heading}`);
      cleanup();
    }
  });

  test("both say that this is a prototype for the hackathon and claim no legal review", () => {
    const { legal } = testDictionary("en");
    expect(legal.notice).toContain("Kiroween");
    expect(legal.notice).toContain("have not had a legal review");
  });

  test("the Terms cover what the service is, the AI, and changes; the Privacy page covers rights", () => {
    const { legal } = testDictionary("en");
    const terms = legal.terms.sections.map((section) => section.heading);
    expect(terms).toEqual(
      expect.arrayContaining(["What the service is", "Answers from the AI", "Changes"]),
    );
    const privacy = legal.privacy.sections.map((section) => section.heading);
    expect(privacy).toEqual(expect.arrayContaining(["What we collect", "Who processes it", "Your rights"]));
  });
});

describe("the not-found page", () => {
  test.each(LOCALES)("has one h1, the light line, the product line and two ways out (%s)", (locale) => {
    const dictionary = testDictionary(locale);
    render(<NotFoundContent dictionary={dictionary} locale={locale} />);

    const headings = screen.getAllByRole("heading", { level: 1 });
    expect(headings).toHaveLength(1);
    expect(headings[0].textContent).toBe(dictionary.notFound.title);
    expect(screen.getByText(dictionary.notFound.text)).toBeTruthy();
    expect(screen.getByText(dictionary.landing.hero.title)).toBeTruthy();

    expect(screen.getByRole("link", { name: dictionary.notFound.home }).getAttribute("href")).toBe(`/${locale}`);
    expect(screen.getByRole("link", { name: dictionary.notFound.signIn }).getAttribute("href")).toBe(
      `/${locale}/login`,
    );
  });

  test("the ghost is decoration, hidden from a screen reader", () => {
    const { container } = render(<NotFoundContent dictionary={testDictionary("en")} locale="en" />);
    expect(container.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
  });

  test("says the title in each language", () => {
    expect(testDictionary("en").notFound.title).toBe("This page has vanished");
    expect(testDictionary("pt").notFound.title).toBe("Esta página desapareceu");
  });
});
