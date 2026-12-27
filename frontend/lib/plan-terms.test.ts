import { describe, expect, it } from "vitest";

import { FIRST_TIME_PURCHASE, planTerm, planValidity } from "./plan-terms";

describe("plan terms", () => {
  it("names the Trial a First Time Purchase and every other plan by its roll-over", () => {
    expect(planTerm({ one_time: true })).toBe(FIRST_TIME_PURCHASE);
    expect(planTerm({ one_time: false })).toBe("Unused credits carry forward for three months");
  });

  it("states the term the server publishes, in days or in months", () => {
    expect(planValidity({ validity_days: 30, validity_months: null })).toBe("Valid for 30 days, then expire.");
    expect(planValidity({ validity_days: null, validity_months: 3 })).toBe(
      "Unused credits carry forward for 3 months, then expire.",
    );
  });
});
