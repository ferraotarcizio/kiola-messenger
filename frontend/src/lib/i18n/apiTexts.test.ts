import { afterEach, describe, expect, test } from "vitest";
import { apiFailureText, registerApiFailureTexts } from "./apiTexts";
import { testDictionary } from "./renderWithI18n";

afterEach(() => registerApiFailureTexts(null));

describe("apiFailureText", () => {
  test("returns the key, never a text in a wrong language, when nothing is registered", () => {
    expect(apiFailureText("unreachable")).toBe("unreachable");
  });

  test("returns the registered texts of the language of the page", () => {
    registerApiFailureTexts(testDictionary("pt").common.apiFailures);
    expect(apiFailureText("unreachable")).toBe("Não foi possível contactar o servidor. Tente novamente.");

    registerApiFailureTexts(testDictionary("en").common.apiFailures);
    expect(apiFailureText("unreachable")).toBe("Could not reach the server. Try again.");
    expect(apiFailureText("invalidName")).toBe("Invalid request. Check the name.");
  });

  test("a registration replaces the previous one", () => {
    registerApiFailureTexts(testDictionary("pt").common.apiFailures);
    registerApiFailureTexts(testDictionary("en").common.apiFailures);
    expect(apiFailureText("invalidEmails")).toBe("Invalid request. Check the emails.");
  });
});
