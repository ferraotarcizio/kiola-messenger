import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { COLORS, institutionCards, platformCards, sum } from "@/lib/dashboard";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import type { InstitutionSummary, PlatformSummary } from "@/types/dashboard";

const INSTITUTION: InstitutionSummary = {
  scope: "institution",
  year: 2026,
  conversations: {
    solved_this_year: 40,
    unsolved_this_year: 7,
    awaiting_attention: 12,
  },
  groups: { active: 5, inactive: 2 },
  contacts: { active: 300, inactive: 20 },
  messages: {
    received: [
      10,
      20,
      30,
      null,
      null,
      null,
      null,
      null,
      null,
      null,
      null,
      null,
    ],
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

describe("sum", () => {
  test("adds the numbers it receives", () => {
    expect(sum(1, 2, 3)).toBe(6);
    expect(sum()).toBe(0);
  });
});

describe("institutionCards", () => {
  const cards = institutionCards(INSTITUTION, testDictionary("pt"));

  test("the two numbers", () => {
    expect(cards.documents).toEqual({ title: "Documentos", value: 3 });
    expect(cards.awaitingAttention).toEqual({
      title: "Por atender",
      value: 12,
    });
  });

  test("the bars count conversations of this year, resolved in green and not resolved in red", () => {
    expect(cards.conversations.xLegend).toBe("Valores deste ano");
    expect(cards.conversations.yLegend).toBe("Número de conversas");
    expect(cards.conversations.items).toEqual([
      { name: "Resolvidas", value: 40, color: COLORS.green },
      { name: "Não resolvidas", value: 7, color: COLORS.red },
    ]);
  });

  test("'Por atender' is not the red bar: one counts now and the other this year", () => {
    expect(cards.awaitingAttention.value).not.toBe(
      cards.conversations.items[1].value,
    );
  });

  test("the rings have the total in the centre and Activos and Inactivos around it", () => {
    expect(cards.groups).toEqual({
      title: "Grupos",
      totalNumber: 7,
      items: [
        { name: "Activos", value: 5, color: COLORS.green },
        { name: "Inactivos", value: 2, color: COLORS.grey },
      ],
    });
    expect(cards.contacts.title).toBe("Contactos");
    expect(cards.contacts.totalNumber).toBe(320);
    expect(cards.contacts.items.map((item) => item.name)).toEqual([
      "Activos",
      "Inactivos",
    ]);
  });

  test("the line chart has the three series in order and its legends", () => {
    expect(cards.messages.xLegend).toBe("Meses");
    expect(cards.messages.yLegend).toBe("Número de mensagens");
    expect(cards.messages.series.map((series) => series.legend)).toEqual([
      "Recebidas",
      "Enviadas",
      "Falhadas",
    ]);
    expect(cards.messages.series.map((series) => series.color)).toEqual([
      COLORS.teal,
      COLORS.blue,
      COLORS.red,
    ]);
  });

  test("months that have not started stay null, so the lines stop at the current month", () => {
    for (const series of cards.messages.series) {
      expect(series.values).toHaveLength(12);
      expect(series.values.slice(3).every((value) => value === null)).toBe(
        true,
      );
    }
    expect(cards.messages.series[0].values.slice(0, 3)).toEqual([10, 20, 30]);
  });
});

describe("platformCards", () => {
  const cards = platformCards(PLATFORM, testDictionary("pt"));

  test("the institutions are a bar chart with the total in the title", () => {
    expect(cards.institutions.title).toBe("Instituições (15)");
    expect(cards.institutions.xLegend).toBe("Estado");
    expect(cards.institutions.yLegend).toBe("Número de instituições");
    expect(cards.institutions.items).toEqual([
      { name: "Pendentes", value: 2, color: COLORS.amber },
      { name: "Aprovadas", value: 9, color: COLORS.green },
      { name: "Rejeitadas", value: 1, color: COLORS.darkRed },
      { name: "Suspensas", value: 3, color: COLORS.grey },
    ]);
  });

  test("contacts and groups are the totals of the system", () => {
    expect(cards.contacts).toEqual({ title: "Contactos", value: 5000 });
    expect(cards.groups).toEqual({ title: "Grupos", value: 80 });
  });

  test("the messages ring has the sum of the three in the centre", () => {
    expect(cards.messages.title).toBe("Mensagens");
    expect(cards.messages.totalNumber).toBe(1400);
    expect(cards.messages.items).toEqual([
      { name: "Recebidas", value: 700, color: COLORS.teal },
      { name: "Enviadas", value: 650, color: COLORS.blue },
      { name: "Falhadas", value: 50, color: COLORS.red },
    ]);
  });

  test("the title says 0 institutions when there are none", () => {
    const empty = platformCards(
      {
        ...PLATFORM,
        institutions: { pending: 0, approved: 0, rejected: 0, suspended: 0 },
      },
      testDictionary("pt"),
    );
    expect(empty.institutions.title).toBe("Instituições (0)");
  });
});

describe("the cards in English", () => {
  const dictionary = testDictionary("en");

  test("the institution cards use the English titles, legends and names", () => {
    const cards = institutionCards(INSTITUTION, dictionary);
    expect(cards.documents).toEqual({ title: "Documents", value: 3 });
    expect(cards.awaitingAttention).toEqual({
      title: "Awaiting attention",
      value: 12,
    });
    expect(cards.conversations.title).toBe("Conversation status");
    expect(cards.conversations.xLegend).toBe("This year's values");
    expect(cards.conversations.yLegend).toBe("Number of conversations");
    expect(cards.conversations.items).toEqual([
      { name: "Solved", value: 40, color: COLORS.green },
      { name: "Unsolved", value: 7, color: COLORS.red },
    ]);
    expect(cards.groups.title).toBe("Groups");
    expect(cards.groups.items.map((item) => item.name)).toEqual([
      "Active",
      "Inactive",
    ]);
    expect(cards.contacts.title).toBe("Contacts");
    expect(cards.contacts.items.map((item) => item.name)).toEqual([
      "Active",
      "Inactive",
    ]);
    expect(cards.messages.title).toBe("Messages per month");
    expect(cards.messages.xLegend).toBe("Months");
    expect(cards.messages.yLegend).toBe("Number of messages");
    expect(cards.messages.series.map((series) => series.legend)).toEqual([
      "Received",
      "Sent",
      "Failed",
    ]);
  });

  test("the numbers and the colours do not depend on the language", () => {
    const pt = institutionCards(INSTITUTION, testDictionary("pt"));
    const en = institutionCards(INSTITUTION, dictionary);
    expect(en.groups.totalNumber).toBe(pt.groups.totalNumber);
    expect(
      en.conversations.items.map((item) => [item.value, item.color]),
    ).toEqual(pt.conversations.items.map((item) => [item.value, item.color]));
    expect(en.messages.series.map((series) => series.values)).toEqual(
      pt.messages.series.map((series) => series.values),
    );
  });

  test("the platform cards use the English titles, legends and names", () => {
    const cards = platformCards(PLATFORM, dictionary);
    expect(cards.institutions.title).toBe("Institutions (15)");
    expect(cards.institutions.xLegend).toBe("State");
    expect(cards.institutions.yLegend).toBe("Number of institutions");
    expect(cards.institutions.items.map((item) => item.name)).toEqual([
      "Pending",
      "Approved",
      "Rejected",
      "Suspended",
    ]);
    expect(cards.contacts.title).toBe("Contacts");
    expect(cards.groups.title).toBe("Groups");
    expect(cards.messages.title).toBe("Messages");
    expect(cards.messages.items.map((item) => item.name)).toEqual([
      "Received",
      "Sent",
      "Failed",
    ]);
  });
});

describe("COLORS", () => {
  test("the colours that have a token are the values of globals.css", () => {
    const css = readFileSync("src/app/globals.css", "utf-8");
    const token = (name: string) =>
      new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`)
        .exec(css)?.[1]
        .toLowerCase();
    expect(COLORS.green).toBe(token("color-success"));
    expect(COLORS.red).toBe(token("color-error"));
    expect(COLORS.grey).toBe(token("color-neutral-500"));
    expect(COLORS.teal).toBe(token("color-primary"));
  });

  test("every colour is a six-digit hexadecimal value, and no two meanings share one", () => {
    const values = Object.values(COLORS);
    values.forEach((value) => expect(value).toMatch(/^#[0-9a-f]{6}$/));
    expect(new Set(values).size).toBe(values.length);
  });
});
