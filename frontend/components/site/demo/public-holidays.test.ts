import { describe, expect, it } from "vitest";

import { addDays, istDay, MAX_DAYS_AHEAD } from "@/components/calendar/ist-days";

import { HOLIDAYS_LISTED_UNTIL, INDIAN_PUBLIC_HOLIDAYS, isPublicHoliday } from "./public-holidays";

describe("Indian public holidays", () => {
  it("lists real days for 2026 and 2027 only", () => {
    for (const day of Object.keys(INDIAN_PUBLIC_HOLIDAYS)) {
      expect(new Date(day).toISOString().slice(0, 10)).toBe(day);
      expect(day >= "2026-01-01" && day <= HOLIDAYS_LISTED_UNTIL).toBe(true);
    }
  });

  it("knows the fixed national days and a festival", () => {
    for (const day of ["2026-01-26", "2026-08-15", "2026-10-02", "2026-12-25", "2027-01-26", "2027-10-29"]) {
      expect(isPublicHoliday(day)).toBe(true);
    }
    expect(isPublicHoliday("2026-12-28")).toBe(false);
  });

  it("still covers the whole booking window: add the next year when this fails", () => {
    expect(addDays(istDay(Date.now()), MAX_DAYS_AHEAD) <= HOLIDAYS_LISTED_UNTIL).toBe(true);
  });
});
