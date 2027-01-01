import { describe, expect, it } from "vitest";

import { creditsNeeded, findPlan, type FinderPlan, type HiringNeed } from "./plan-finder";
import type { JobLevel } from "./types";

// The C-11 list.
const PLANS: FinderPlan[] = [
  { id: "trial", name: "Trial", credits: 20, price_inr: 9_999, one_time: true },
  { id: "starter", name: "Starter", credits: 48, price_inr: 24_000, one_time: false },
  { id: "growth", name: "Growth", credits: 110, price_inr: 52_800, one_time: false },
  { id: "scale", name: "Scale", credits: 260, price_inr: 119_600, one_time: false },
  { id: "pro", name: "Pro", credits: 550, price_inr: 242_000, one_time: false },
];

const need = (level: JobLevel, hires: number, candidatesPerHire: number): HiringNeed => ({ level, hires, candidatesPerHire });

describe("plan finder: one plan, the smallest that covers the need", () => {
  it.each([
    // The four cases of the change document of 2026-12-31, section 6.
    ["10 Entry Level hires, 2 candidates each", need("Entry Level", 10, 2), 20, "trial", false],
    ["7 Entry Level hires, 3 candidates each", need("Entry Level", 7, 3), 21, "starter", false],
    ["10 Managerial hires, 5 candidates each", need("Managerial", 10, 5), 100, "growth", false],
    ["10 CXO hires, 15 candidates each", need("CXO", 10, 15), 600, "pro", true],
    ["550 exactly", need("Junior", 110, 5), 550, "pro", false],
    ["551", need("Junior", 551, 1), 551, "pro", true],
  ])("%s", (_name, entered, credits, plan, more) => {
    const advice = findPlan(PLANS, [entered], true);
    expect([advice.creditsNeeded, advice.plan?.id, advice.more]).toEqual([credits, plan, more]);
  });

  it("suggests the Trial only to a company that has not used it", () => {
    expect(findPlan(PLANS, [need("Junior", 2, 5)], false).plan?.id).toBe("starter");
  });

  it("nothing entered suggests nothing; bad input counts as zero", () => {
    expect(findPlan(PLANS, [], true).plan).toBeNull();
    expect(creditsNeeded([need("CXO", -3, 5)])).toBe(0);
    expect(creditsNeeded([need("CXO", Number.NaN, 5)])).toBe(0);
  });
});
