import { screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { DashboardOverview } from "@/components/dashboard/DashboardOverview";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import type { InstitutionSummary, PlatformSummary } from "@/types/dashboard";

/** jsdom has no ResizeObserver: this one reports a width as soon as an element is observed. */
class FakeResizeObserver {
  constructor(private readonly callback: ResizeObserverCallback) {}
  observe(target: Element) {
    this.callback(
      [{ target, contentRect: { width: 800 } } as unknown as ResizeObserverEntry],
      this as unknown as ResizeObserver,
    );
  }
  unobserve() {}
  disconnect() {}
}

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const INSTITUTION: InstitutionSummary = {
  scope: "institution",
  year: 2026,
  conversations: { solved_this_year: 40, unsolved_this_year: 7, awaiting_attention: 12 },
  groups: { active: 5, inactive: 2 },
  contacts: { active: 300, inactive: 20 },
  messages: {
    received: [10, 20, 30, null, null, null, null, null, null, null, null, null],
    sent: [8, 18, 25, null, null, null, null, null, null, null, null, null],
    failed: [1, 0, 2, null, null, null, null, null, null, null, null, null],
  },
  documents: 3,
};

const PLATFORM: PlatformSummary = {
  scope: "platform",
  institutions: { pending: 2, approved: 9, rejected: 1, suspended: 3 },
  contacts_total: 5000,
  groups_total: 80,
  messages: { received: 700, sent: 650, failed: 50 },
};

/** The titles of the cards, in the order they appear. */
function titles(): string[] {
  return screen.getAllByRole("heading").map((heading) => heading.textContent ?? "");
}

/** The frame of the card with this title. */
function frameOf(title: string): HTMLElement {
  return screen.getByRole("heading", { name: title }).parentElement as HTMLElement;
}

describe("DashboardOverview of an institution", () => {
  test("draws the six cards in order, in a region named for the institution", () => {
    renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    expect(screen.getByRole("region", { name: "Resumo da instituição" })).not.toBeNull();
    expect(titles()).toEqual([
      "Documentos",
      "Por atender",
      "Estado das conversas",
      "Grupos",
      "Contactos",
      "Mensagens por mês",
    ]);
  });

  test("the number cards show documents and what waits for a person", () => {
    renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    expect(within(frameOf("Documentos")).getByText("3")).not.toBeNull();
    expect(within(frameOf("Por atender")).getByText("12")).not.toBeNull();
  });

  test("the rings have the total of groups and of contacts in the centre", () => {
    renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    expect(within(frameOf("Grupos")).getByText("7", { selector: "span" })).not.toBeNull();
    expect(within(frameOf("Contactos")).getByText("320", { selector: "span" })).not.toBeNull();
    expect(within(frameOf("Grupos")).getByText("Inactivos")).not.toBeNull();
  });

  test("the bar chart has the legends and both bars", () => {
    renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    const bars = frameOf("Estado das conversas");
    expect(within(bars).getByText("Valores deste ano")).not.toBeNull();
    expect(within(bars).getByText("Número de conversas")).not.toBeNull();
    expect(within(bars).getByTitle("Resolvidas: 40")).not.toBeNull();
    expect(within(bars).getByTitle("Não resolvidas: 7")).not.toBeNull();
  });

  test("the line chart has its legends and stops at the current month", () => {
    const { container } = renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    const graph = frameOf("Mensagens por mês");
    expect(within(graph).getByText("Meses")).not.toBeNull();
    expect(within(graph).getByText("Número de mensagens")).not.toBeNull();
    for (const legend of ["Recebidas", "Enviadas", "Falhadas"]) {
      expect(within(graph).getByText(legend)).not.toBeNull();
    }
    // Three months with values, in three series, give nine points and no more.
    expect(container.querySelectorAll("svg circle title")).toHaveLength(9);
  });

  test("the spans: numbers of two columns, bars of two, rings of one, the chart on the whole row", () => {
    renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    expect(frameOf("Documentos").className).toContain("lg:col-span-2");
    expect(frameOf("Por atender").className).toContain("lg:col-span-2");
    expect(frameOf("Estado das conversas").className).toContain("md:col-span-2");
    expect(frameOf("Grupos").className).not.toContain("col-span");
    expect(frameOf("Contactos").className).not.toContain("col-span");
    expect(frameOf("Mensagens por mês").className).toContain("lg:col-span-4");
    expect(frameOf("Mensagens por mês").className).toContain("md:col-span-2");
  });

  test("does not draw the cards of the platform", () => {
    renderWithI18n(<DashboardOverview summary={INSTITUTION} />);
    expect(screen.queryByRole("heading", { name: /Instituições/ })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Mensagens" })).toBeNull();
  });
});

describe("DashboardOverview of the platform", () => {
  test("draws the four cards in order, in a region named for the platform", () => {
    renderWithI18n(<DashboardOverview summary={PLATFORM} />);
    expect(screen.getByRole("region", { name: "Resumo da plataforma" })).not.toBeNull();
    expect(titles()).toEqual(["Instituições (15)", "Contactos", "Grupos", "Mensagens"]);
  });

  test("the institutions are bars by state", () => {
    renderWithI18n(<DashboardOverview summary={PLATFORM} />);
    const bars = frameOf("Instituições (15)");
    for (const [name, value] of [
      ["Pendentes", 2],
      ["Aprovadas", 9],
      ["Rejeitadas", 1],
      ["Suspensas", 3],
    ] as const) {
      expect(within(bars).getByTitle(`${name}: ${value}`)).not.toBeNull();
    }
    expect(within(bars).getByText("Estado")).not.toBeNull();
  });

  test("contacts and groups are numbers, and the messages ring has the sum in the centre", () => {
    renderWithI18n(<DashboardOverview summary={PLATFORM} />);
    const compact = (text: string | null) => (text ?? "").replace(/\s/g, "");
    expect(compact(frameOf("Contactos").textContent)).toContain("5000");
    expect(within(frameOf("Grupos")).getByText("80")).not.toBeNull();
    const ring = frameOf("Mensagens");
    expect(compact(ring.textContent)).toContain("1400");
    for (const name of ["Recebidas", "Enviadas", "Falhadas"]) {
      expect(within(ring).getByText(name)).not.toBeNull();
    }
  });

  test("the spans: the bars take two columns and the others one", () => {
    renderWithI18n(<DashboardOverview summary={PLATFORM} />);
    expect(frameOf("Instituições (15)").className).toContain("md:col-span-2");
    for (const title of ["Contactos", "Grupos", "Mensagens"]) {
      expect(frameOf(title).className).not.toContain("col-span");
    }
  });

  test("does not draw the cards of an institution", () => {
    renderWithI18n(<DashboardOverview summary={PLATFORM} />);
    expect(screen.queryByRole("heading", { name: "Documentos" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Por atender" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Mensagens por mês" })).toBeNull();
  });
});

describe("DashboardOverview in English", () => {
  test("an institution: the region, the six titles and the legends are in English", () => {
    const { container } = renderWithI18n(<DashboardOverview summary={INSTITUTION} />, "en");
    expect(screen.getByRole("region", { name: "Institution summary" })).not.toBeNull();
    expect(titles()).toEqual([
      "Documents",
      "Awaiting attention",
      "Conversation status",
      "Groups",
      "Contacts",
      "Messages per month",
    ]);
    const bars = frameOf("Conversation status");
    expect(within(bars).getByText("This year's values")).not.toBeNull();
    expect(within(bars).getByText("Number of conversations")).not.toBeNull();
    expect(within(bars).getByTitle("Solved: 40")).not.toBeNull();
    expect(within(bars).getByTitle("Unsolved: 7")).not.toBeNull();
    expect(within(frameOf("Groups")).getByText("Inactive")).not.toBeNull();
    const graph = frameOf("Messages per month");
    expect(within(graph).getByText("Months")).not.toBeNull();
    expect(within(graph).getByText("Number of messages")).not.toBeNull();
    for (const legend of ["Received", "Sent", "Failed"]) {
      expect(within(graph).getByText(legend)).not.toBeNull();
    }
    // The line chart names its months in English.
    const months = Array.from(container.querySelectorAll("svg text")).map((node) => node.textContent);
    for (const month of ["Feb", "Apr", "May", "Aug", "Sep", "Oct", "Dec"]) {
      expect(months).toContain(month);
    }
    expect(screen.queryByText("Resolvidas")).toBeNull();
  });

  test("the platform: the region, the titles and the names are in English", () => {
    renderWithI18n(<DashboardOverview summary={PLATFORM} />, "en");
    expect(screen.getByRole("region", { name: "Platform summary" })).not.toBeNull();
    expect(titles()).toEqual(["Institutions (15)", "Contacts", "Groups", "Messages"]);
    const bars = frameOf("Institutions (15)");
    for (const [name, value] of [
      ["Pending", 2],
      ["Approved", 9],
      ["Rejected", 1],
      ["Suspended", 3],
    ] as const) {
      expect(within(bars).getByTitle(`${name}: ${value}`)).not.toBeNull();
    }
    expect(within(bars).getByText("State")).not.toBeNull();
    expect(within(bars).getByText("Number of institutions")).not.toBeNull();
  });

  test("numbers are grouped the English way", () => {
    renderWithI18n(<DashboardOverview summary={{ ...PLATFORM, contacts_total: 12345 }} />, "en");
    expect(within(frameOf("Contacts")).getByText("12,345")).not.toBeNull();
  });

  test("the same numbers are grouped the Portuguese way in Portuguese", () => {
    renderWithI18n(<DashboardOverview summary={{ ...PLATFORM, contacts_total: 12345 }} />, "pt");
    const text = (frameOf("Contactos").textContent ?? "").replace(/\s/g, " ");
    expect(text).toContain("12 345");
  });
});
