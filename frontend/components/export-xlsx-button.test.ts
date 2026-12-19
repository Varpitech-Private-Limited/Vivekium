import { expect, it } from "vitest";

import { safeFileName } from "./export-xlsx-button";

it("names an export by the local date, at either end of the day", () => {
  expect(safeFileName("demo report", new Date(2026, 11, 20, 0, 30))).toBe("demo-report-2026-12-20.xlsx");
  expect(safeFileName("demo report", new Date(2026, 0, 5, 23, 30))).toBe("demo-report-2026-01-05.xlsx");
});
