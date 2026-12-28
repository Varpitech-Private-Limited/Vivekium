import { describe, expect, it } from "vitest";

import { creditsNeeded, findPlan, reportsFor, type FinderPlan } from "./plan-finder";

// The C-11 list (final build document, section 11).
const PLANS: FinderPlan[] = [
  { id: "trial", name: "Trial", credits: 20, price_inr: 9_999, one_time: true },
  { id: "starter", name: "Starter", credits: 48, price_inr: 24_000, one_time: false },
  { id: "growth", name: "Growth", credits: 110, price_inr: 52_800, one_time: false },
  { id: "scale", name: "Scale", credits: 260, price_inr: 119_600, one_time: false },
  { id: "pro", name: "Pro", credits: 550, price_inr: 242_000, one_time: false },
];

describe("plan finder", () => {
  it("10 Junior, 4 Managerial and 1 CXO hire, 5 candidates each, need 110 credits: Growth", () => {
    const needs = [
      { level: "Junior" as const, hires: 10, candidatesPerHire: 5 },
      { level: "Managerial" as const, hires: 4, candidatesPerHire: 5 },
      { level: "CXO" as const, hires: 1, candidatesPerHire: 5 },
    ];
    expect(creditsNeeded(needs)).toBe(110);
    const advice = findPlan(PLANS, needs, false);
    expect(advice.kind).toBe("single");
    expect(advice.options).toHaveLength(1);
    expect(advice.options[0].plans).toEqual([{ id: "growth", name: "Growth", count: 1 }]);
    expect(advice.options[0].extra).toBe(0);
  });

  it("above 550 credits, suggests the cheapest set: 700 is Pro, Growth and Starter, 708 credits, 3,18,800", () => {
    const advice = findPlan(PLANS, [{ level: "Entry Level", hires: 140, candidatesPerHire: 5 }], true);
    expect(advice.creditsNeeded).toBe(700);
    expect(advice.kind).toBe("combination");
    const [best] = advice.options;
    expect(best.plans.map((p) => p.id).sort()).toEqual(["growth", "pro", "starter"]);
    expect(best.credits).toBe(708);
    expect(best.price_inr).toBe(318_800);
    expect(best.extra).toBe(8);
  });

  it("between two plans, shows both with credits short and extra", () => {
    const advice = findPlan(PLANS, [{ level: "Managerial", hires: 10, candidatesPerHire: 5 }], false);
    expect(advice.creditsNeeded).toBe(100);
    expect(advice.kind).toBe("between");
    expect(advice.options.map((o) => [o.plans[0].id, o.short, o.extra])).toEqual([
      ["starter", 52, 0],
      ["growth", 0, 10],
    ]);
  });

  it("suggests the Trial only to a company that has not used it", () => {
    const small = [{ level: "Junior" as const, hires: 2, candidatesPerHire: 5 }];
    expect(findPlan(PLANS, small, true).options[0].plans[0].id).toBe("trial");
    expect(findPlan(PLANS, small, false).options[0].plans[0].id).toBe("starter");
  });

  it("nothing entered suggests nothing; bad input counts as zero", () => {
    expect(findPlan(PLANS, [], true).kind).toBe("none");
    expect(creditsNeeded([{ level: "CXO", hires: -3, candidatesPerHire: 5 }])).toBe(0);
    expect(creditsNeeded([{ level: "CXO", hires: Number.NaN, candidatesPerHire: 5 }])).toBe(0);
  });

  it("reports a balance allows at a level, rounded down", () => {
    expect(reportsFor(110, "Leadership")).toBe(27);
    expect(reportsFor(550, "CXO")).toBe(137);
    expect(reportsFor(20, "Managerial")).toBe(10);
  });
});
