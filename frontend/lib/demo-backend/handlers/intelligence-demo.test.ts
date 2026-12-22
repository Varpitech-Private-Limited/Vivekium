// The demo's Intelligence Dashboard counts from its sample data and honours the filters.
import { describe, expect, it } from "vitest";
import { STATUS_LABEL } from "@/lib/intelligence";
import { addConfiguration, addExpense, configuration, context, detail, endSlot, expenses, filterChoices, overview, readFilters, requisition } from "@/lib/demo-sim/intelligence";
import { getState, resetDemo } from "@/lib/demo-sim/store";
import { findStaff } from "@/lib/demo-sim/workspace";
import { METRICS } from "./intelligence-dictionary";

// The writes go to the demo's one store, so every check starts from the seed.
const fresh = () => {
  resetDemo();
  const state = getState();
  return { state, me: findStaff(state, "p-owner")! };
};
const cards = (query = "") => {
  const { state, me } = fresh();
  return overview(context(state, me, readFilters(new URLSearchParams(query)))).sections.flatMap((section) => section.metrics);
};
const card = (id: string, query = "") => cards(query).find((metric) => metric.id === id)!;

describe("the demo Intelligence Dashboard", () => {
  it("shows every measure of the dictionary, every status, and a number only with a result", () => {
    const all = cards();
    expect(all.map((metric) => metric.id)).toEqual(METRICS.map((metric) => metric.id));
    expect(new Set(all.map((metric) => metric.status))).toEqual(new Set(Object.keys(STATUS_LABEL)));
    for (const metric of all) {
      expect(metric.value !== null, metric.id).toBe(metric.status === "available" || metric.status === "partial");
      if (metric.value === null) expect(metric.status_reason, metric.id).toBeTruthy();
      expect(JSON.stringify(metric)).not.toContain("\u2014");
    }
    // Most measures have a real result for Northwind.
    expect(all.filter((metric) => metric.value !== null).length).toBeGreaterThan(45);
  });

  it("counts less for one job, one department or a short period", () => {
    const whole = Number(card("applications_received").value);
    expect(Number(card("applications_received", "job_id=job-frontend").value)).toBeLessThan(whole);
    expect(Number(card("applications_received", "department_id=Planning").value)).toBeLessThan(whole);
    const since = new Date(Date.now() - 14 * 86_400_000).toISOString().slice(0, 10);
    expect(Number(card("applications_received", `since=${since}`).value)).toBeLessThan(whole);
    expect(card("approved_positions", "job_id=job-data").value).toBe(2);
    expect(() => readFilters(new URLSearchParams("since=2026-05-01&until=2026-04-01"))).toThrow(/before its start/);
  });

  it("opens every measure with its definition, and names grades only as words", () => {
    const { state, me } = fresh();
    const ctx = context(state, me);
    for (const metric of METRICS) expect(detail(ctx, metric.id, null).definition, metric.id).toBeTruthy();
    const words = detail(ctx, "vhint_overall_result", null);
    expect(words.segments.every((segment) => ["Highly Matching", "Matching", "Partly Matching", "Not Matching"].includes(segment.label))).toBe(true);
    expect(detail(ctx, "time_to_shortlist", "channel").segment_by).toBe("channel");
    expect(detail(ctx, "offer_acceptance_rate", null).target?.value).toBe(85);
    expect(filterChoices(ctx).jobs.map((job) => job.value)).toContain("job-backend");
  });

  it("unlocks a measure when HR adds what it needs, and records expenses", () => {
    const { state, me } = fresh();
    expect(card("cost_of_vacancy").status).toBe("needs_hr_input");
    addConfiguration(state, me, { kind: "vacancy_assumption", values: { daily_contribution_loss: 8000, source: "Approved by finance" }, effective_from: "2026-01-01" });
    const after = configuration(context(getState(), me)).kinds.find((kind) => kind.kind === "vacancy_assumption")!;
    expect(after.missing).toBe(false);
    expect(() => addExpense(state, me, { kind: "actual", category: "advertising", amount: 100, spent_on: "2026-01-02", job_id: "job-backend" })).toThrow(/invoice/);
    addExpense(getState(), me, { kind: "actual", category: "advertising", amount: 100, spent_on: "2026-01-02", job_id: "job-backend", evidence_reference: "INV-1" });
    expect(expenses(context(getState(), me)).items.some((item) => item.evidence_reference === "INV-1")).toBe(true);
  });

  it("reads a requisition with its positions, and refuses ending a filled one", () => {
    const { state, me } = fresh();
    const view = requisition(context(state, me), "job-backend");
    expect(view.slots.length).toBe(4);
    expect(view.changes.length).toBeGreaterThan(0);
    const filled = view.slots.find((slot) => slot.status === "filled");
    if (filled) expect(() => endSlot(state, me, "job-backend", filled.id, "close", "No longer needed")).toThrow(/already filled/);
  });

});
