// @vitest-environment jsdom
// The demo's older report keeps the product's rules for one
// (backend/tests/test_vhint_earlier_reports.py): recorded grades stay, nothing
// is invented, and what was never collected reads Not assessed.
import { describe, expect, it } from "vitest";

import { EARLIER } from "@/lib/demo-backend/content/reports";
import { buildReport } from "./hiring-report";
import { createSeed } from "./seed";
import { isInterviewItem } from "@/lib/vhint-report";

const state = createSeed();
const application = state.applications.find((item) => item.id === "app-suraj-ops")!;
const report = buildReport(state, application)!;

describe("the older report of the demo", () => {
  it("has the layout of today and says that it is older", () => {
    expect(report).toMatchObject({ report_version: "4.0", from_earlier_assessment: true });
    expect(report.parameters.map(({ key, grade }) => [key, grade])).toEqual([
      ["job_requirements", "Matching"], ["functional_alignment", "Partly Matching"], ["business_match", "Partly Matching"], ["performance_outcomes", "Partly Matching"],
    ]);
    expect(report.overall).toMatchObject({ grade: "Partly Matching", recommendation: "Hold" });
  });

  it("names every skill and every outcome of the job", () => {
    const setup = state.hiring.setups[application.jobId];
    const [first, , , last] = report.parameters;
    const names = first.groups.flatMap((group) => group.lines.map((line) => line.name));
    for (const skill of [...setup.skills.must, ...setup.skills.nice, ...setup.skills.behavioural]) expect(names).toContain(skill);
    expect(last.groups[0].lines.map((line) => line.name)).toEqual(setup.analysis.outcomes);
    for (const line of last.groups[0].lines) expect(line.finding).toMatch(/^(Reached|Not clear|Not reached)\. /);
  });

  it("says what was never collected and never counts it against the candidate", () => {
    const business = report.parameters[2];
    expect(business.groups.find((group) => group.grade === "Not assessed")?.label).toBe("Working environment");
    expect(business.coverage).toContain("Not assessed: Working environment.");
    expect([...business.gaps, ...business.partial]).not.toContain("Working environment");
    expect(business).toMatchObject({ confidence: "Limited evidence", assumptions: [expect.stringContaining("did not record how strong the evidence was")] });
    expect(report.joining.checks).toEqual([]);
  });

  it("keeps the recorded answers in order, and calls only an objective answer right or wrong", () => {
    const items = report.transcript.sections.flatMap((section) => section.items).flatMap((item) => (isInterviewItem(item) ? [] : [item]));
    expect(items.map((item) => item.number)).toEqual(items.map((_, index) => index + 1));
    expect(items.some((item) => item.kind === "Case study" || item.case_title)).toBe(false);
    for (const item of items) expect(item.result === null, item.question).toBe(/^(Written|Follow-up)/.test(item.kind));
    expect(JSON.stringify(EARLIER)).not.toMatch(/\u2014|\d\s*%/);
  });
});
