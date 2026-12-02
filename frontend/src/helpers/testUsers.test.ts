import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { DEMO_EMAIL_DOMAIN, TEST_USERS } from "./testUsers";

describe("the demo accounts of the test panel", () => {
  test("there is one platform admin and three institutions with an admin and two operators", () => {
    const roles = TEST_USERS.map((user) => user.role);
    expect(roles.filter((role) => role === "admin_major")).toHaveLength(1);
    expect(roles.filter((role) => role === "admin")).toHaveLength(3);
    expect(roles.filter((role) => role === "operator")).toHaveLength(6);
    expect(roles).toHaveLength(10);
  });

  test("the accounts of one institution share one password, and institutions differ", () => {
    const bySector = new Map<string, Set<string>>();
    for (const user of TEST_USERS.filter(
      (account) => account.role !== "admin_major",
    )) {
      const sector = user.email.split(".")[0];
      bySector.set(
        sector,
        (bySector.get(sector) ?? new Set()).add(user.password),
      );
    }
    expect([...bySector.keys()].sort()).toEqual([
      "agriculture",
      "education",
      "health",
    ]);
    for (const passwords of bySector.values()) expect(passwords.size).toBe(1);
    const all = new Set(
      [...bySector.values()].map((passwords) => [...passwords][0]),
    );
    expect(all.size).toBe(3);
  });

  test("every email is on the demo domain, never a real address", () => {
    for (const user of TEST_USERS) {
      expect(user.email.endsWith(DEMO_EMAIL_DOMAIN), user.email).toBe(true);
    }
    expect(DEMO_EMAIL_DOMAIN).toBe("@kiola.demo");
  });

  test("every password follows the rules of the registration form", () => {
    // 6 to 20 characters and at least one special character (see `validate_password`).
    for (const user of TEST_USERS) {
      expect(user.password.length).toBeGreaterThanOrEqual(6);
      expect(user.password.length).toBeLessThanOrEqual(20);
      expect(user.password).toMatch(/[^A-Za-z0-9]/);
    }
  });

  test("emails and names are unique", () => {
    expect(new Set(TEST_USERS.map((user) => user.email)).size).toBe(
      TEST_USERS.length,
    );
    expect(new Set(TEST_USERS.map((user) => user.name)).size).toBe(
      TEST_USERS.length,
    );
  });

  test("the source holds no personal address or old password", () => {
    // Read as text: a test must not depend on the data it guards.
    const source = readFileSync("src/helpers/testUsers.ts", "utf-8");
    expect(source).not.toMatch(/@gmail\.com|ferraotarcizio|123@456/);
  });
});
