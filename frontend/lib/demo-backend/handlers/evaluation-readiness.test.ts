// @vitest-environment jsdom
// AI Matching in the demo: one job that is ready, one a visitor completes until
// matching runs, and one whose inputs changed after its run.
import { beforeEach, describe, expect, it } from "vitest";
import { resetDemo, update } from "@/lib/demo-sim/store";
import type { EvaluationReadiness } from "@/lib/types";
import { handle } from "../backend";
import { signIn } from "../session";

const call = async (method: string, path: string, body?: unknown) => {
  const response = await handle(
    new Request(`http://demo.localhost${path.startsWith("/api/") ? "" : "/api/v1"}${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  );
  return { status: response.status, body: response.status === 204 ? null : await response.json().catch(() => null) };
};

const as = (personaId: string) => {
  signIn({ portal: "company", personaId });
  update((draft) => {
    draft.session.company = personaId;
  });
};

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
});

const check = async (job: string): Promise<EvaluationReadiness> => (await call("GET", `/jobs/${job}/evaluation-readiness`)).body;
const missing = (body: EvaluationReadiness) =>
  body.groups.flatMap((group) => group.items).filter((item) => !item.complete).map((item) => item.key);
const settings = "/api/v2/vhint/jobs/job-onboarding/settings";

describe("AI Matching in the demo", () => {
  it("has a job that is ready, with the cycle its last run froze", async () => {
    as("p-owner");
    const body = await check("job-backend");
    expect(missing(body)).toEqual([]);
    expect(body).toMatchObject({ ready: true, inputs_changed: false, cycle: { version: 1 } });
    expect((await call("POST", "/matching/jobs/job-backend/run")).status).toBe(200);
  });

  it("lets an administrator complete what is missing, until matching runs", async () => {
    as("p-owner");
    const refused = await call("POST", "/matching/jobs/job-onboarding/run");
    expect(refused.status).toBe(409);
    expect(refused.body.detail).toContain("People leadership input");
    expect(missing(refused.body.readiness)).toEqual([
      "department_leadership", "outcomes", "joining_and_stay", "settings_locked",
    ]);
    const seats = (await call("GET", "/leadership/on-behalf")).body.seats;
    expect(seats.map((seat: { label: string }) => seat.label)).toContain("Head of People");
    expect((await call("PUT", "/leadership/on-behalf", { department_id: "People", goals: "Every joiner is ready on day one." })).status).toBe(200);

    await call("PUT", settings, { job_grade: "Junior" });
    expect((await call("POST", `${settings}/suggest-outcomes`)).status).toBe(202);
    await call("POST", `${settings}/suggest-join-stay`);
    const saved = await call("PUT", settings, {
      pay_min_inr: 500000, pay_max_inr: 800000,
      join_stay: { stay_horizon_years: 2, needed_by_date: "2027-03-01", max_notice_days: 45, notice_buyout_allowed: false, decision_days_after_final_round: 5 },
    });
    expect(saved.status).toBe(200);
    expect((await call("POST", `${settings}/lock`)).status).toBe(200);

    const done = await check("job-onboarding");
    expect(missing(done)).toEqual([]);
    const leader = done.groups.flatMap((group) => group.items).find((item) => item.key === "department_leadership");
    expect(leader).toMatchObject({ completed_by: "Asha Sample", on_behalf_of: "Head of People" });
    expect((await call("POST", "/matching/jobs/job-onboarding/run")).status).toBe(200);
    expect((await check("job-onboarding")).cycle?.version).toBe(1);
    const rows = (await call("GET", "/jobs/job-onboarding/candidates")).body;
    expect(JSON.stringify(rows)).toContain('"ai_match_status":"scored"');
  });

  it("names what changed after a run, and starts a new cycle only when asked", async () => {
    as("p-owner");
    expect(await check("job-data")).toMatchObject({ ready: true, inputs_changed: true, changed: ["Leadership input"], cycle: { version: 1 } });
    await call("POST", "/matching/jobs/job-data/run");
    expect((await check("job-data")).cycle?.version).toBe(1);
    await call("POST", "/matching/jobs/job-data/run", { new_cycle: true });
    expect(await check("job-data")).toMatchObject({ inputs_changed: false, cycle: { version: 2 } });
  });

  it("invites nobody a run has not matched, and says to run AI Matching first", async () => {
    as("p-owner");
    const [taken, late] = ["app-manav-data", "app-john-data"];
    update((draft) => {
      draft.applications.find((app) => app.id === late)!.appliedAt = new Date().toISOString();
    });
    const sent = (await call("POST", "/pipeline/jobs/job-data/select-candidates", { link_ids: [taken, late] })).body;
    expect(sent.invited).toBe(1);
    expect(sent.skipped).toEqual([{ link_id: late, reason: expect.stringMatching(/^Run AI Matching first\./) }]);
    const moved = await call("POST", `/pipeline/applications/${late}/change-status`, { status: "assessment_invited" });
    expect(moved).toMatchObject({ status: 409, body: { detail: sent.skipped[0].reason } });

    expect((await call("POST", "/matching/jobs/job-data/run")).status).toBe(200);
    expect((await call("POST", "/pipeline/jobs/job-data/select-candidates", { link_ids: [late] })).body.invited).toBe(1);
  });

  it("keeps the empty role's form for administrators", async () => {
    as("p-recruiter");
    expect((await call("GET", "/leadership/on-behalf")).status).toBe(403);
    as("p-owner");
    const held = await call("PUT", "/leadership/on-behalf", { department_id: "Engineering", goals: "Mine." });
    expect(held.status).toBe(409);
  });
});
