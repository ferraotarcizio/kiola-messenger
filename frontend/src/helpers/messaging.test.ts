import { describe, expect, it } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import {
  contactStateLabel,
  contactTitle,
  conversationBadge,
  deliveryIndicator,
  pendingCount,
} from "./messaging";

const pt = testDictionary("pt");
const en = testDictionary("en");

describe("deliveryIndicator", () => {
  it("labels each status in Portuguese", () => {
    expect(deliveryIndicator("delivered", pt)).toMatchObject({ icon: "double-tick", label: "Entregue" });
    expect(deliveryIndicator("failed", pt)).toMatchObject({ icon: "alert", label: "Falhou" });
    expect(deliveryIndicator("sent", pt)).toMatchObject({ icon: "tick", label: "Enviada" });
    expect(deliveryIndicator("pending", pt)).toMatchObject({ icon: "tick", label: "Pendente" });
    expect(deliveryIndicator(null, pt).label).toBe("Pendente");
  });

  it("labels each status in English", () => {
    expect(deliveryIndicator("delivered", en).label).toBe("Delivered");
    expect(deliveryIndicator("failed", en).label).toBe("Failed");
    expect(deliveryIndicator("sent", en).label).toBe("Sent");
    expect(deliveryIndicator(null, en).label).toBe("Pending");
  });

  it("keeps the icon and colour whatever the language", () => {
    expect(deliveryIndicator("failed", en)).toMatchObject({ icon: "alert", className: "text-error" });
    expect(deliveryIndicator("delivered", pt).className).toBe("text-success");
  });
});

describe("conversationBadge", () => {
  it("labels a solved and an unsolved conversation in both languages", () => {
    expect(conversationBadge("unsolved", pt)).toMatchObject({
      label: "Não resolvida",
      textClass: "text-error",
    });
    expect(conversationBadge("solved", pt).label).toBe("Resolvida");
    expect(conversationBadge("unsolved", en).label).toBe("Unsolved");
    expect(conversationBadge("solved", en)).toMatchObject({
      label: "Solved",
      borderClass: "border-2 border-success",
    });
  });
});

describe("contactStateLabel", () => {
  const active = { opted_out_at: null, is_active: true };

  it("gives the state in Portuguese, with the project spelling", () => {
    expect(contactStateLabel(active, pt)).toBe("Activo");
    expect(contactStateLabel({ ...active, is_active: false }, pt)).toBe("Inactivo");
    expect(contactStateLabel({ ...active, opted_out_at: "2026-01-01T00:00:00Z" }, pt)).toBe(
      "Cancelou (STOP)",
    );
    expect(contactStateLabel(active, pt, false)).toBe("Removido do grupo");
  });

  it("gives the state in English", () => {
    expect(contactStateLabel(active, en)).toBe("Active");
    expect(contactStateLabel({ ...active, is_active: false }, en)).toBe("Inactive");
    expect(contactStateLabel({ ...active, opted_out_at: "2026-01-01T00:00:00Z" }, en)).toBe(
      "Opted out (STOP)",
    );
    expect(contactStateLabel(active, en, false)).toBe("Removed from group");
  });

  it("shows an active member as active and ranks STOP above the other states", () => {
    expect(contactStateLabel(active, en, true)).toBe("Active");
    expect(
      contactStateLabel({ opted_out_at: "2026-01-01T00:00:00Z", is_active: false }, en, false),
    ).toBe("Opted out (STOP)");
  });
});

describe("pendingCount and contactTitle", () => {
  it("counts the recipients that are neither delivered nor failed", () => {
    expect(pendingCount({ recipient_count: 10, delivered_count: 6, failed_count: 1 })).toBe(3);
    expect(pendingCount({ recipient_count: 2, delivered_count: 2, failed_count: 1 })).toBe(0);
  });

  it("joins name and phone, or shows the phone alone", () => {
    expect(contactTitle("Ana", "+244923456789")).toBe("Ana · +244923456789");
    expect(contactTitle(null, "+244923456789")).toBe("+244923456789");
  });
});
