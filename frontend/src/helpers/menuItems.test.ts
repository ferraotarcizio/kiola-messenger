import { describe, expect, it } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import { getMenuItemsForRole, type MenuItem } from "./menuItems";

const pt = testDictionary("pt");
const en = testDictionary("en");

const ids = (items: MenuItem[]) => items.map((item) => item.id);
const messagesOf = (items: MenuItem[]) => items.find((item) => item.id === "messages");

describe("getMenuItemsForRole", () => {
  it("gives the operator its items, with no Test link", () => {
    const items = getMenuItemsForRole("operator", pt);

    expect(ids(items)).toEqual(["profile", "contacts", "messages", "documents", "logout"]);
    const messages = messagesOf(items);
    expect(messages?.type === "grouped" && messages.subLinks.map((link) => link.label)).toEqual([
      "Ver mensagens",
      "Listar grupos",
      "Criar grupo",
    ]);
  });

  it("gives the admin the Test link under Messages", () => {
    const items = getMenuItemsForRole("admin", pt);

    expect(ids(items)).toEqual([
      "profile",
      "contacts",
      "messages",
      "documents",
      "operators",
      "providers",
      "aiModels",
      "logout",
    ]);
    const messages = messagesOf(items);
    expect(messages?.type === "grouped" && messages.subLinks.at(-1)).toEqual({
      label: "Testar",
      href: "/dashboard/messages/test",
    });
  });

  it("gives the major admin the platform items and no Messages", () => {
    const items = getMenuItemsForRole("admin_major", pt);

    expect(ids(items)).toEqual([
      "profile",
      "countries",
      "institutions",
      "billing",
      "aiModels",
      "logout",
    ]);
  });

  it("labels the items in Portuguese", () => {
    const labels = getMenuItemsForRole("admin", pt).map((item) => item.label);

    expect(labels).toEqual([
      "Perfil",
      "Contactos",
      "Mensagens",
      "Documentos",
      "Operadores",
      "Fornecedores",
      "Modelos IA",
      "Sair",
    ]);
  });

  it("labels the items in English", () => {
    const labels = getMenuItemsForRole("admin_major", en).map((item) => item.label);
    const billing = getMenuItemsForRole("admin_major", en).find((item) => item.id === "billing");

    expect(labels).toEqual([
      "Profile",
      "Countries",
      "Institutions",
      "Billing",
      "AI models",
      "Sign out",
    ]);
    expect(billing?.type === "grouped" && billing.subLinks.map((link) => link.label)).toEqual([
      "Revenue",
      "Coupons",
    ]);
  });

  it("identifies the logout item by id, in both languages", () => {
    for (const dictionary of [pt, en]) {
      const logout = getMenuItemsForRole("operator", dictionary).find((item) => item.id === "logout");

      expect(logout).toMatchObject({ type: "simple", href: "/login" });
    }
  });

  it("gives only the logout item to an unknown, empty or absent role", () => {
    for (const role of ["guest", "", null, undefined, "constructor"]) {
      expect(ids(getMenuItemsForRole(role, en))).toEqual(["logout"]);
    }
  });

  it("keeps every href free of a locale prefix", () => {
    for (const role of ["operator", "admin", "admin_major", undefined]) {
      for (const dictionary of [pt, en]) {
        for (const item of getMenuItemsForRole(role, dictionary)) {
          const hrefs = item.type === "simple" ? [item.href] : item.subLinks.map((link) => link.href);
          for (const href of hrefs) {
            expect(href).toMatch(/^\/(?!pt\/|en\/)/);
          }
        }
      }
    }
  });
});
