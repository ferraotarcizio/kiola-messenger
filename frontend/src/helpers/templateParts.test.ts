import { describe, expect, it } from "vitest";
import { splitTemplate } from "./templateParts";

describe("splitTemplate", () => {
  it("puts each placeholder between its text segments", () => {
    expect(splitTemplate("I accept the {terms} and the {privacy}")).toEqual([
      "I accept the ",
      { name: "terms" },
      " and the ",
      { name: "privacy" },
    ]);
  });

  it("keeps the order of a language that puts the placeholders elsewhere", () => {
    expect(splitTemplate("{privacy} e {terms}")).toEqual([
      { name: "privacy" },
      " e ",
      { name: "terms" },
    ]);
  });

  it("returns the whole text when there is no placeholder", () => {
    expect(splitTemplate("No placeholder")).toEqual(["No placeholder"]);
  });

  it("returns nothing for an empty text", () => {
    expect(splitTemplate("")).toEqual([]);
  });
});
