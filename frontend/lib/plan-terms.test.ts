import { describe, expect, it } from "vitest";

import { FIRST_TIME_PURCHASE, planTerm, planValidity } from "./plan-terms";

describe("plan terms", () => {
  it("names the Trial a First Time Purchase and every other plan by its roll-over", () => {
    expect(planTerm({ one_time: true })).toBe(FIRST_TIME_PURCHASE);
    expect(planTerm({ one_time: false })).toBe("Unused credits carry forward for three months");
  });

  it("states the term the server publishes, in days or in months", () => {
    expect(planValidity({ one_time: true, validity_months: 1 })).toBe("Valid for one month from purchase, then expire.");
    expect(planValidity({ one_time: false, validity_months: 3 })).toBe(
      "Unused credits carry forward for 3 months, then expire.",
    );
  });
});
