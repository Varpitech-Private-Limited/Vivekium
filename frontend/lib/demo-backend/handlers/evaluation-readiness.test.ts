// @vitest-environment jsdom
// AI Matching in the demo: one job that is ready, one a visitor completes until
// matching runs, and one whose inputs changed after its run.
import { beforeEach, describe, expect, it } from "vitest";
import { apply } from "@/lib/demo-sim/actions";
import { inputsFor } from "@/lib/demo-sim/hiring";
import { buildReport } from "@/lib/demo-sim/hiring-report";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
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
    // The five agreed results confirmed with every field, and the grade meanings agreed (build document sections 3 and 7).
    const outcomes = ((await call("GET", settings)).body.outcomes as { text: string }[]).map((item) => ({
      ...item, definition: "What counts as done.", how_checked: "The monthly report.", result_type: "Number", target: "Ten a month", importance: "High",
    }));
    expect((await call("PUT", settings, { outcomes, results_confirmed: true, grades_agreed: true })).status).toBe(200);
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
      delete draft.hiring.matchedIn![late];
    });
    expect((await check("job-data")).waiting).toBeNull();
    const sent = (await call("POST", "/pipeline/jobs/job-data/select-candidates", { link_ids: [taken, late] })).body;
    expect(sent.invited).toBe(1);
    expect(sent.skipped).toEqual([{ link_id: late, name: "John Doe", reason: expect.stringMatching(/^Run AI Matching first\./) }]);
    const moved = await call("POST", `/pipeline/applications/${late}/change-status`, { status: "assessment_invited" });
    expect(moved).toMatchObject({ status: 409, body: { detail: sent.skipped[0].reason } });

    expect((await call("POST", "/matching/jobs/job-data/run")).status).toBe(200);
    expect((await call("POST", "/pipeline/jobs/job-data/select-candidates", { link_ids: [late] })).body.invited).toBe(1);
  });

  it("names everybody it did not invite, as the server does", async () => {
    as("p-owner");
    const sent = (await call("POST", "/pipeline/jobs/job-data/select-candidates", { link_ids: ["app-meena-data", "app-sam-backend", "app-nobody"] })).body;
    expect(sent).toEqual({
      invited: 0,
      skipped: [
        { link_id: "app-meena-data", name: "Meena Example", reason: "The assessment email was already sent to this candidate for this job." },
        { link_id: "app-sam-backend", reason: "Application belongs to another job" },
        { link_id: "app-nobody", reason: "Application not found" },
      ],
    });
  });

  it("says when an invited candidate waits for a run, and the run takes them in", async () => {
    as("p-owner");
    update((draft) => {
      delete draft.hiring.matchedIn!["app-riya-data"];
    });
    expect((await check("job-data")).waiting).toMatch(/^1 invited candidate is waiting for AI Matching\. Run it,/);
    await call("POST", "/matching/jobs/job-data/run");
    expect((await check("job-data")).waiting).toBeNull();
  });

  it("asks for the approved framework where the company's policy does", async () => {
    as("p-owner");
    update((draft) => {
      draft.access.approvals.unshift({
        id: "ask-again", jobId: "job-data", applicationId: null, workflow: "framework", sequence: 1, approverId: "p-hr",
        requestedBy: "Divya Sample", requestedAt: new Date().toISOString(), status: "pending", reason: null,
      });
    });
    const refused = await call("POST", "/matching/jobs/job-data/run");
    expect(refused).toMatchObject({ status: 409, body: { detail: "AI Matching cannot start yet. Still needed: Skills and outcomes approved." } });
    const skills = refused.body.readiness.groups.find((group: { key: string }) => group.key === "skills");
    expect(skills.items.map((item: { key: string }) => item.key)).toEqual(["skills_saved", "skills_approved"]);
    expect(skills.items[1]).toMatchObject({ owner: "Divya Sample", owner_role: "Hiring Manager", href: "/org/jobs/job-data#job-skills", detail: expect.stringMatching(/^Your company asks for the skills and outcomes to be approved/) });
    update((draft) => {
      draft.access.approvals[0].status = "approved";
    });
    expect((await call("POST", "/matching/jobs/job-data/run")).status).toBe(200);
  });

  it("does not count a Hiring Manager who may not set the evaluation", async () => {
    as("p-owner");
    const manager = async () => (await check("job-onboarding")).groups.flatMap((group) => group.items).find((item) => item.key === "hiring_manager");
    expect(await manager()).toMatchObject({ complete: true, detail: null });
    update((draft) => {
      draft.access.assignments.find((item) => item.id === "seat-onboarding-manager")!.permissions = { edit_job_philosophy: false };
    });
    expect(await manager()).toMatchObject({
      complete: false, owner: "Divya Sample", href: "/org/jobs/job-onboarding#job-people",
      detail: "Divya Sample is the Hiring Manager but may not edit the V-HINT settings. Allow it on the job's team.",
    });
    expect((await call("POST", "/matching/jobs/job-onboarding/run")).body.detail).toContain("Hiring Manager who may set the evaluation");
  });

  it("keeps every cycle, and an earlier result on the inputs of its own", async () => {
    as("p-owner");
    const JANE = "app-jane-backend";
    const app = (id: string) => getState().applications.find((item) => item.id === id)!;
    const report = () => JSON.stringify(buildReport(getState(), app(JANE)));
    const row = async () => (await call("GET", "/jobs/job-backend/candidates")).body.results.find((item: { link_id: string }) => item.link_id === JANE);
    const [before, matched] = [report(), (await row()).ai_match_label];
    let late = "";
    update((draft) => {
      const setup = draft.hiring.setups["job-backend"];
      setup.skills.must = ["Rust"];
      setup.analysis.outcomes[0] = "Another outcome.";
      setup.grade = setup.analysis.grade = "Leadership";
      draft.jobs.find((job) => job.id === "job-backend")!.title = "Another title";
      late = apply(draft, "cand-meena", "job-backend");
    });
    expect(await check("job-backend")).toMatchObject({ inputs_changed: true, cycle: { version: 1 } });
    expect(report()).toBe(before);
    expect((await row()).ai_match_label).toBe(matched);

    await call("POST", "/matching/jobs/job-backend/run", { new_cycle: true });
    expect(await check("job-backend")).toMatchObject({ inputs_changed: false, cycle: { version: 2 } });
    const { cycles, matchedIn } = getState().hiring;
    expect(cycles!["job-backend"].map((cycle) => cycle.version)).toEqual([1, 2]);
    expect([matchedIn![JANE], matchedIn![late]]).toEqual([1, 2]);
    expect(report()).toBe(before);
    expect(inputsFor(getState(), app(JANE)).setup.skills.must).not.toContain("Rust");
    expect(inputsFor(getState(), app(late))).toMatchObject({ job: { title: "Another title" }, setup: { grade: "Leadership", skills: { must: ["Rust"] } } });
  });

  it("creates, publishes and takes an application while the inputs are missing", async () => {
    as("p-owner");
    update((draft) => {
      draft.companies.find((company) => company.id === draft.jobs[0].companyId)!.about = "";
    });
    const { id } = (await call("POST", "/jobs", {
      title: "Support Engineer", department_id: "Engineering", grade: "Junior", jd_markdown: "## About the role\n\nHelp customers.\n\n## Skills\n\n- Linux\n- SQL", hiring_team: [],
    })).body;
    await call("POST", `/api/v2/assessments/jobs/${id}/skills/save`);
    expect((await check(id)).ready).toBe(false);
    expect((await call("POST", `/jobs/${id}/publish`)).status).toBe(409);
    // The company confirms its five agreed results before publishing (build document section 3).
    update((draft) => {
      draft.hiring.setups[id].analysis.resultsConfirmed = true;
    });
    expect((await call("POST", `/jobs/${id}/publish`)).status).toBe(200);

    signIn({ portal: "candidate", personaId: "cand-john" });
    update((draft) => {
      draft.session.candidate = "cand-john";
    });
    const form = new FormData();
    form.set("reuse_previous", "true");
    form.set("validation", JSON.stringify({ role_interest: "I have run support for small teams, and I want to do it for larger ones with more to learn." }));
    const applied = await handle(new Request(`http://demo.localhost/api/v1/portal/jobs/${id}/apply`, { method: "POST", body: form }));
    expect(applied.status).toBe(201);

    as("p-owner");
    const still = missing(await check(id));
    expect(still).toEqual(["company_about", "hiring_manager", "outcomes", "joining_and_stay", "skills_approved", "settings_locked"]);
    expect((await call("GET", `/jobs/${id}/candidates`)).body.results.map((item: { full_name: string }) => item.full_name)).toEqual(["John Doe"]);
    const refused = await call("POST", `/matching/jobs/${id}/run`);
    expect([refused.status, missing(refused.body.readiness)]).toEqual([409, still]);
  });

  it("keeps the empty role's form for administrators", async () => {
    as("p-recruiter");
    expect((await call("GET", "/leadership/on-behalf")).status).toBe(403);
    as("p-owner");
    const held = await call("PUT", "/leadership/on-behalf", { department_id: "Engineering", goals: "Mine." });
    expect(held.status).toBe(409);
  });
});
