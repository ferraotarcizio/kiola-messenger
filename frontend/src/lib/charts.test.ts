import { describe, expect, test } from "vitest";
import {
  MAX_CHART_ITEMS,
  MONTHS_PER_YEAR,
  chartSummary,
  cleanValue,
  donutSegments,
  finiteOrZero,
  limitItems,
  niceScale,
  percentages,
} from "@/lib/charts";
import { formatNumber } from "@/lib/i18n/format";
import { testDictionary } from "@/lib/i18n/renderWithI18n";

describe("cleanValue and finiteOrZero", () => {
  test("a value that cannot be drawn counts as 0", () => {
    for (const bad of [-5, NaN, Infinity, -Infinity, undefined, null, "12", {}]) {
      expect(cleanValue(bad)).toBe(0);
    }
    expect(cleanValue(0)).toBe(0);
    expect(cleanValue(7.5)).toBe(7.5);
  });

  test("a number shown as it is may be negative, and only a bad value becomes 0", () => {
    expect(finiteOrZero(-5)).toBe(-5);
    expect(finiteOrZero(NaN)).toBe(0);
    expect(finiteOrZero(Infinity)).toBe(0);
    expect(finiteOrZero("3")).toBe(0);
  });
});

describe("limitItems", () => {
  test("keeps the first 8 by default and ignores the rest", () => {
    const list = Array.from({ length: 12 }, (_, index) => index);
    expect(limitItems(list)).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(MAX_CHART_ITEMS).toBe(8);
  });

  test("returns a shorter list as it is", () => {
    expect(limitItems([1, 2])).toEqual([1, 2]);
    expect(limitItems([])).toEqual([]);
  });
});

describe("niceScale", () => {
  test("ends at a round number at or above the largest value, from 0", () => {
    expect(niceScale(20)).toEqual({ max: 20, ticks: [0, 5, 10, 15, 20] });
    expect(niceScale(47)).toEqual({ max: 60, ticks: [0, 20, 40, 60] });
    expect(niceScale(100)).toEqual({ max: 100, ticks: [0, 50, 100] });
    expect(niceScale(8)).toEqual({ max: 8, ticks: [0, 2, 4, 6, 8] });
    expect(niceScale(1234).max).toBe(1500);
  });

  test("the top is never below the largest value, and the steps are 1, 2 or 5 times a power of ten", () => {
    for (const value of [1, 3, 7, 9, 13, 26, 99, 101, 480, 999, 5000, 123456, 0.3, 0.07, 2.5]) {
      const scale = niceScale(value);
      expect(scale.max).toBeGreaterThanOrEqual(value);
      expect(scale.ticks[0]).toBe(0);
      expect(scale.ticks.at(-1)).toBe(scale.max);
      const step = scale.ticks[1] - scale.ticks[0];
      const mantissa = step / 10 ** Math.floor(Math.log10(step));
      expect([1, 2, 5, 10].some((allowed) => Math.abs(mantissa - allowed) < 1e-6)).toBe(true);
      // The ticks are evenly spaced.
      scale.ticks.slice(1).forEach((tick, index) => {
        expect(tick - scale.ticks[index]).toBeCloseTo(step, 9);
      });
    }
  });

  test("a small decimal does not collect floating point noise", () => {
    expect(niceScale(0.3)).toEqual({ max: 0.3, ticks: [0, 0.1, 0.2, 0.3] });
  });

  test("with integers only the step is never below 1", () => {
    expect(niceScale(2).ticks).toEqual([0, 0.5, 1, 1.5, 2]);
    expect(niceScale(2, 4, true).ticks).toEqual([0, 1, 2]);
    expect(niceScale(3, 4, true)).toEqual({ max: 3, ticks: [0, 1, 2, 3] });
  });

  test("with nothing above 0 the axis is 0 to 1", () => {
    for (const value of [0, -4, NaN, Infinity]) {
      expect(niceScale(value)).toEqual({ max: 1, ticks: [0, 1] });
    }
  });
});

describe("donutSegments", () => {
  test("each value takes its share of the circumference, in order, each starting where the last ended", () => {
    const segments = donutSegments([50, 25, 25]);
    expect(segments.map((segment) => segment.length)).toEqual([0.5, 0.25, 0.25]);
    expect(segments.map((segment) => segment.start)).toEqual([0, 0.5, 0.75]);
  });

  test("the slices fill the whole ring", () => {
    const segments = donutSegments([3, 5, 11, 1, 7]);
    const total = segments.reduce((sum, segment) => sum + segment.length, 0);
    expect(total).toBeCloseTo(1, 12);
    expect(segments.at(-1)!.start + segments.at(-1)!.length).toBeCloseTo(1, 12);
  });

  test("a value of 0 takes no part of the ring", () => {
    expect(donutSegments([0, 10]).map((segment) => segment.length)).toEqual([0, 1]);
  });

  test("a sum of 0 gives no slices", () => {
    expect(donutSegments([0, 0])).toEqual([]);
    expect(donutSegments([])).toEqual([]);
  });
});

describe("percentages", () => {
  test("add up to exactly 100, whatever the values", () => {
    for (const values of [
      [1, 1, 1],
      [1, 1, 1, 1, 1, 1, 1],
      [33, 33, 34],
      [2, 3, 5],
      [1, 2, 3, 4, 5, 6, 7, 8],
      [999, 1],
      [0.1, 0.2, 0.7],
    ]) {
      const result = percentages(values);
      expect(result.reduce((sum, value) => sum + value, 0)).toBe(100);
      result.forEach((value) => expect(Number.isInteger(value)).toBe(true));
    }
  });

  test("the points that are missing go to the biggest remainders, the first one on a tie", () => {
    expect(percentages([1, 1, 1])).toEqual([34, 33, 33]);
    expect(percentages([2, 3, 5])).toEqual([20, 30, 50]);
  });

  test("a value of 0 stays at 0 and a sum of 0 gives all zeros", () => {
    expect(percentages([0, 5])).toEqual([0, 100]);
    expect(percentages([0, 0, 0])).toEqual([0, 0, 0]);
    expect(percentages([])).toEqual([]);
  });
});

describe("formatNumber and chartSummary", () => {
  const pt = testDictionary("pt").dashboard.charts;
  const en = testDictionary("en").dashboard.charts;

  test("numbers are in the pt-PT format under the Portuguese tag", () => {
    // The group separator of pt-PT is a no-break space, so the spaces are compared as plain ones.
    expect(formatNumber("pt-PT", 12345).replace(/\s/g, " ")).toBe("12 345");
    expect(formatNumber("pt-PT", 1.5)).toBe("1,5");
    expect(formatNumber("pt-PT", 0)).toBe("0");
  });

  test("numbers are in the en-GB format under the English tag", () => {
    expect(formatNumber("en-GB", 12345)).toBe("12,345");
    expect(formatNumber("en-GB", 1234)).toBe("1,234");
    expect(formatNumber("en-GB", 1.5)).toBe("1.5");
  });

  test("the summary lists the title and every name with its value", () => {
    expect(
      chartSummary(
        "Mensagens",
        [
          { label: "Enviadas", value: 1200 },
          { label: "Recebidas", value: 300 },
        ],
        "pt-PT",
        pt.noDataSummary,
      ),
    ).toBe("Mensagens: Enviadas 1200; Recebidas 300");
  });

  test("the summary groups the thousands the way the locale does", () => {
    const entries = [{ label: "Sent", value: 12345 }];
    expect(chartSummary("Messages", entries, "en-GB", en.noDataSummary)).toBe("Messages: Sent 12,345");
    expect(chartSummary("Mensagens", entries, "pt-PT", pt.noDataSummary).replace(/\s/g, " ")).toBe(
      "Mensagens: Sent 12 345",
    );
  });

  test("the summary says so when there is nothing to list", () => {
    expect(chartSummary("Mensagens", [], "pt-PT", pt.noDataSummary)).toBe("Mensagens: sem dados");
  });

  test("the summary says so in English when there is nothing to list", () => {
    expect(chartSummary("Messages", [], "en-GB", en.noDataSummary)).toBe("Messages: no data");
  });
});

describe("month labels", () => {
  test("a year has twelve months, and each dictionary names them January first", () => {
    const pt = testDictionary("pt").common.months;
    const en = testDictionary("en").common.months;
    expect(MONTHS_PER_YEAR).toBe(12);
    expect(pt).toHaveLength(MONTHS_PER_YEAR);
    expect(en).toHaveLength(MONTHS_PER_YEAR);
    expect([pt[0], pt[1], pt[11]]).toEqual(["Jan", "Fev", "Dez"]);
    expect([en[0], en[1], en[11]]).toEqual(["Jan", "Feb", "Dec"]);
  });

  test("the English months that differ from the Portuguese ones", () => {
    const en = testDictionary("en").common.months;
    expect([en[3], en[4], en[7], en[8], en[9]]).toEqual(["Apr", "May", "Aug", "Sep", "Oct"]);
  });
});