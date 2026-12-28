// The demo suggests a job level by the server's fixed rules (job_settings.suggest_level).
import { describe, expect, it } from "vitest";

import { suggestLevel } from "./level";

describe("suggestLevel", () => {
  it.each([
    ["Data Analyst", "", "", "Junior"],
    ["Graduate Trainee", "", "", "Entry Level"],
    ["Engineering Manager", "", "", "Managerial"],
    ["Analyst", "Lead a team of 6 analysts", "", "Managerial"],
    ["Vice President, Sales", "", "", "Leadership"],
    ["Head of Finance", "Own the entire function", "Board of Directors", "CXO"],
    ["Chief Technology Officer", "", "", "CXO"],
    ["Programme lead", "", "CEO", "Leadership"],
    ["Programme lead", "", "", null],
  ])("%s / %s / %s reads %s", (title, duties, reporting, level) => {
    expect(suggestLevel(title, duties, reporting)).toBe(level);
  });
});
