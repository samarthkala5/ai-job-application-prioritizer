import { expect, it } from "vitest";
import { percent, safeUrl, twoDecimals } from "../src/format";
import { addHistory, addToTracker, emptyRow } from "../src/state";
import { shortlist } from "./fixtures";

// Expected strings are what Python prints for f"{x:.2f}" and round(x * 100).
it.each([
  [0.125, "0.12", 12],
  [0.375, "0.38", 38],
  [0.625, "0.62", 62],
  [0.875, "0.88", 88],
  [0.4714, "0.47", 47],
  [0.005, "0.01", 0],
  [1, "1.00", 100],
])("rounds %f like Python", (value, fixed, pct) => {
  expect(twoDecimals(value)).toBe(fixed);
  expect(percent(value)).toBe(pct);
});

it("prints n/a for a missing score and rejects non-web links", () => {
  expect(twoDecimals(null)).toBe("n/a");
  expect(safeUrl("javascript:alert(1)")).toBeUndefined();
  expect(safeUrl("https://example.com")).toBe("https://example.com");
});

it("keeps three runs, replacing a rerun of the same resume and lanes", () => {
  const entry = (origin: string) => ({ when: "10:00", origin, shortlist });
  let history = ["a", "b", "c", "d"].reduce(
    (h, o) => addHistory(h, entry(o)),
    [] as ReturnType<typeof addHistory>,
  );
  expect(history.map((h) => h.origin)).toEqual(["d", "c", "b"]);
  history = addHistory(history, entry("c"));
  expect(history.map((h) => h.origin)).toEqual(["c", "d", "b"]);
});

it("skips a job already in the tracker", () => {
  const item = { title: "T", company: "C", url: "https://x", lane: "L" };
  const rows = addToTracker([emptyRow()], [item, item]);
  expect(rows).toHaveLength(2);
  expect(addToTracker(rows, [item])).toHaveLength(2);
});
