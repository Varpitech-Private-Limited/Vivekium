import { describe, expect, it } from "vitest";

import { planValidity } from "./plan-terms";

describe("plan terms", () => {
  it("states the term the server publishes, in days or in months", () => {
    expect(planValidity({ one_time: true, validity_months: 1 })).toBe("Valid for one month from purchase, then expire.");
    expect(planValidity({ one_time: false, validity_months: 3 })).toBe(
      "Unused credits carry forward for 3 months, then expire.",
    );
  });
});
