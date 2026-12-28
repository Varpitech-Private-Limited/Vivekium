// @vitest-environment jsdom
// The company hiring routes answer in the server's shapes, scope jobs the way
// the server does, and move candidates through the product's pipeline.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { holds } from "@/lib/demo-sim/workspace";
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

describe("company hiring routes", () => {
  it("says why a stage cannot be moved in the server's words, and offers no move", async () => {
    const server = readFileSync(resolve(process.cwd(), "../backend/app/api/dashboard.py"), "utf-8");
    const reason = [...server.match(/STAGE_DISABLED_REASON = \(([^)]*)\)/)![1].matchAll(/"([^"]*)"/g)].map(([, words]) => words).join("");
    const stage = async () => (await call("GET", "/dashboard/jobs/job-backend/candidates/app-jane-backend/stage")).body;
    as("p-staff-ceo");
    expect(await stage()).toMatchObject({ can_move: false, allowed_transitions: [], disabled_reason: reason });
    as("p-owner");
    expect(await stage()).toMatchObject({ can_move: true, disabled_reason: null });
  });

  it("lists the approvals of the jobs a person may open, and no others", async () => {
    // Divya Sample asked for approvals on many jobs and is on the team of a few of them.
    as("p-manager");
    const { items } = (await call("GET", "/approvals")).body;
    expect(items.length).toBeGreaterThan(0);
    for (const { job_id } of items) expect((await call("GET", `/jobs/${job_id}`)).status, job_id).toBe(200);
    as("p-owner");
    const all = (await call("GET", "/approvals?mine=false")).body.items;
    expect(all.length).toBeGreaterThan(items.length);
  });

  it("lists every job status for the owner, and only the assigned jobs for a recruiter", async () => {
    as("p-owner");
    const all = await call("GET", "/jobs?include_archived=true");
    const posting = (id: string) => all.body.find((job: { id: string }) => job.id === id);
    expect(posting("job-fleet").status).toBe("draft");
    expect(posting("job-backend").posting_status).toBe("active");
    expect(posting("job-ops").posting_status).toBe("grace_period");
    expect(posting("job-devops").posting_status).toBe("expired");
    expect(posting("job-accounts").posting_status).toBe("closed");
    expect(posting("job-talent").archived_at).not.toBeNull();
    expect((await call("GET", "/jobs")).body.some((job: { id: string }) => job.id === "job-talent")).toBe(false);

    as("p-recruiter");
    expect((await call("GET", "/jobs")).body.map((job: { id: string }) => job.id)).toEqual(["job-backend", "job-frontend"]);
    expect((await call("GET", "/jobs/job-data")).status).toBe(404);
  });

  it("ranks candidates in words, and moves one forward with an email", async () => {
    as("p-owner");
    const table = await call("GET", "/jobs/job-backend/candidates?page=1");
    expect(table.status).toBe(200);
    expect(JSON.stringify(table.body)).not.toMatch(/"(score|percent|rank)"/i);
    const words = new Set(table.body.results.map((row: { ai_match_label: string | null }) => row.ai_match_label));
    expect([...words].every((word) => word === null || ["Highly Matching", "Matching", "Partly Matching", "Not Matching"].includes(word as string))).toBe(true);
    // Ten to a page (section 10): read every page for the stages.
    const statuses = new Set<string>();
    for (let page = 1; page <= table.body.total_pages; page += 1) {
      const rows = (await call("GET", `/jobs/job-backend/candidates?page=${page}`)).body.results;
      rows.forEach((row: { status: string }) => statuses.add(row.status));
    }
    for (const status of ["sourced", "applied", "assessment_invited", "assessment_in_progress", "assessment_completed", "shortlisted", "interview_scheduled", "interview_completed", "offer_extended", "hold", "rejected"]) {
      expect(statuses).toContain(status);
    }

    const moved = await call("POST", "/pipeline/applications/app-anita-backend/change-status", { status: "interview_scheduled", remarks: null });
    expect(moved.body).toMatchObject({ status: "interview_scheduled", email_queued: true });
    const refused = await call("POST", "/pipeline/applications/app-anita-backend/change-status", { status: "assessment_completed" });
    expect(refused.status).toBe(409);

    const invited = await call("POST", "/pipeline/jobs/job-backend/select-candidates", { link_ids: ["app-sam-backend", "app-anita-backend"] });
    expect(invited.body).toMatchObject({ invited: 1 });
  });

  it("sends the assessment email with no credits left, and creates no job at zero", async () => {
    as("p-owner");
    const leave = (reports: number) =>
      update((draft) => {
        const pool = draft.workspaces.find((item) => item.companyId === "co-northwind")!;
        Object.assign(pool, { lots: [], ledger: [{ id: "led-one", at: "2026-12-01T00:00:00.000Z", event: "added", delta: reports, note: "Test" }] });
      });
    leave(0);
    // Sending uses no credits (build document 2026-12-27, section 10).
    const sent = await call("POST", "/pipeline/jobs/job-backend/select-candidates", { link_ids: ["app-sam-backend"] });
    expect(sent.status).toBe(200);
    for (const path of ["/jobs", "/jobs/generate-jd"]) {
      expect(await call("POST", path, { title: "Support Engineer", grade: "Junior" })).toMatchObject({ status: 402, body: { detail: expect.stringContaining("credits are used up") } });
    }
  });

  it("creates a draft, saves its skills and publishes it", async () => {
    as("p-owner");
    const created = await call("POST", "/jobs", {
      title: "Support Engineer", department_id: "Engineering", grade: "Junior", requirement_period: "Within three months",
      experience_min_years: 2, experience_max_years: 4, requisition: { positions: 2 }, jd_markdown: "## About the role\n\nHelp customers.\n\n## Skills\n\n- Linux\n- SQL", hiring_team: [],
    });
    expect(created.status).toBe(201);
    const id = created.body.id;
    expect((await call("POST", `/jobs/${id}/publish`)).status).toBe(409);
    const saved = await call("POST", `/api/v2/assessments/jobs/${id}/skills/save`);
    expect(saved.body.saved).toBe(true);
    const refused = await call("POST", `/jobs/${id}/publish`);
    expect(refused.body.detail).toMatch(/confirm the 5 agreed results/);
    update((draft) => {
      draft.hiring.setups[id].analysis.resultsConfirmed = true;
    });
    const published = await call("POST", `/jobs/${id}/publish`);
    expect(published.body).toMatchObject({ status: "ratified", posting_status: "active" });
    expect((await call("POST", `/jobs/${id}/archive`)).body.archived_at).not.toBeNull();
  });

  it.each(["recruiter", "hiring_manager"])("lets a %s open the job they created", async (role) => {
    const maker = getState().staff.find((item) => item.role === role && item.status === "active" && holds(item, "create_job"))!;
    as(maker.id);
    const created = await call("POST", "/jobs", { title: "Support Engineer", grade: "Junior", department_id: "Engineering" });
    expect(created.status).toBe(201);
    expect((await call("GET", `/jobs/${created.body.id}`)).status).toBe(200);
    expect((await call("GET", `/jobs/${created.body.id}/access`)).body).toMatchObject({ job_role: role, reach: "assigned" });
  });

  it("puts a colleague named on the form in their seat", async () => {
    as("p-owner");
    const named = getState().staff.find((item) => item.role === "recruiter" && item.status === "active" && item.companyId === getState().staff.find((one) => one.id === "p-owner")!.companyId)!;
    const created = await call("POST", "/jobs", {
      title: "Support Engineer", grade: "Junior", department_id: "Engineering",
      hiring_team: [{ role: "recruiter", name: named.name, email: named.email.toUpperCase() }, { role: "hr_head", name: "Nobody", email: "nobody@example.com" }],
    });
    expect(getState().access.assignments.filter((item) => item.jobId === created.body.id).map((item) => [item.staffId, item.role])).toEqual([[named.id, "recruiter"]]);
  });

  it("puts the person who creates a job on its team, and the colleagues the form names", async () => {
    const draft = { title: "Support Engineer", department_id: "Engineering", grade: "Junior", jd_markdown: "## About the role\n\nHelp customers.\n\n## Skills\n\n- Linux" };
    as("p-recruiter");
    const id = (await call("POST", "/jobs", { ...draft, hiring_team: [] })).body.id;
    expect((await call("GET", `/jobs/${id}`)).status).toBe(200);
    expect((await call("GET", `/jobs/${id}/access`)).body).toMatchObject({ job_role: "recruiter", reach: "assigned" });
    as("p-hr");
    const manager = getState().staff.find((item) => item.id === "p-manager")!;
    const named = (await call("POST", "/jobs", { ...draft, hiring_team: [{ role: "hiring_manager", name: manager.name, email: manager.email }] })).body.id;
    expect((await call("GET", `/jobs/${named}/team`)).body.members.map((item: { job_role: string }) => item.job_role).sort()).toEqual(["head_hr", "hiring_manager"]);
  });

  it("holds the stage of a candidate with an open integrity finding, with the server's two sentences", async () => {
    as("p-owner");
    const at = (app: string, what: string) => `/dashboard/jobs/job-backend/candidates/${app}/${what}`;
    const shared = "Pending integrity review, HR Manager only";
    const hidden = "An HR Manager must record a decision before this stage can change.";
    for (const [app, sentence] of [["app-manav-backend", shared], ["app-harsh-backend", hidden]]) {
      expect((await call("GET", at(app, "stage"))).body, app).toMatchObject({ can_move: false, allowed_transitions: [], disabled_reason: sentence, under_integrity_review: true });
      expect(await call("POST", at(app, "stage"), { status: "rejected" }), app).toMatchObject({ status: 403, body: { detail: sentence } });
      expect(await call("POST", `/pipeline/applications/${app}/change-status`, { status: "rejected" }), app).toMatchObject({ status: 403, body: { detail: sentence } });
      expect(await call("POST", `/intelligence/applications/${app}/offer`, { event: "joined", on: "2026-12-23" }), app).toMatchObject({ status: 403, body: { detail: sentence } });
    }
    expect((await call("GET", at("app-manav-backend", "profile"))).body).toMatchObject({ under_integrity_review: true, open_flags: [{ gate: "G3_integrity", blocking: false }] });
    // A recruiter is not told of a finding the candidate no longer shares.
    as("p-recruiter");
    expect((await call("GET", at("app-harsh-backend", "stage"))).body).toMatchObject({ disabled_reason: hidden, under_integrity_review: false });
    as("p-owner");
    expect((await call("POST", at("app-manav-backend", "integrity-disposition"), { disposition: "auto_cleared" })).status).toBe(422);
    const decided = (await call("POST", at("app-manav-backend", "integrity-disposition"), { disposition: "cleared" })).body;
    expect(decided).toMatchObject({ disposition: "cleared", under_integrity_review: false, stage: { can_move: true, disabled_reason: null } });
  });

  it("closes the report, its file, the transcript and the video once the consent to share is withdrawn", async () => {
    as("p-owner");
    const NO_REPORT = "This V-HINT Analysis is not available, because there is no current consent to share it with the hiring team for this job.";
    const NO_VIDEO = "This session video is not available, because there is no current consent to share it with the hiring team for this job.";
    const id = "app-harsh-backend";
    for (const path of [`/api/v2/vhint/links/${id}`, `/api/v2/vhint/links/${id}/state`, `/api/v2/vhint/links/${id}/pdf`, `/api/v2/assessments/transcripts/links/${id}`, `/dashboard/jobs/job-backend/candidates/${id}/profile`]) {
      expect(await call("GET", path), path).toMatchObject({ status: 403, body: { detail: NO_REPORT } });
    }
    expect((await call("GET", `/api/v2/report-access/links/${id}`)).body).toMatchObject({ consent: { status: "Withdrawn" }, access: { viewable: false, download_open: false, message: NO_REPORT } });
    expect((await call("GET", `/videos/links/${id}`)).body).toMatchObject({ video_status: "Not shared", video_status_detail: NO_VIDEO, preview_available: false });
    expect(await call("POST", `/videos/links/${id}/preview`)).toMatchObject({ status: 403, body: { detail: NO_VIDEO } });
    // Kiran refused under the earlier wording: read on screen, no file and no video.
    expect((await call("GET", "/api/v2/vhint/links/app-kiran-backend")).status).toBe(200);
    expect((await call("GET", "/videos/links/app-kiran-backend")).body.video_status).toBe("Not shared");
  });

  it("answers a request for approval with the approvals it made", async () => {
    as("p-recruiter");
    const [approver] = (await call("GET", "/jobs/job-backend/approvers")).body as { user_id: string }[];
    const asked = await call("POST", "/jobs/job-backend/approvals", { workflow_type: "requisition", approver_user_ids: [approver.user_id] });
    expect(asked).toMatchObject({ status: 201, body: { items: [{ job_id: "job-backend", status: "pending" }] } });
    expect(asked.body.items).toHaveLength(1);
  });

  it("gives no public link once the posting's 30 days have ended, and has no Extend", async () => {
    as("p-owner");
    const jobs = (await call("GET", "/jobs?include_archived=true")).body as { id: string; posting_status: string | null; public_application_url: string | null }[];
    for (const job of jobs) expect(Boolean(job.public_application_url), job.id).toBe(job.posting_status === "active");
    const ended = jobs.find((job) => job.posting_status === "expired" || job.posting_status === "grace_period")!;
    expect((await call("POST", `/jobs/${ended.id}/renew`)).status).toBe(404);
  });

  it("adds, renames and moves a skill by the server's rules", async () => {
    as("p-owner");
    const id = (await call("POST", "/jobs", { title: "Support Engineer", department_id: "Engineering", grade: "Junior", jd_markdown: "## About the role\n\nHelp customers.\n\n## Skills\n\n- Linux\n- SQL", hiring_team: [] })).body.id;
    const skills = `/api/v2/assessments/jobs/${id}/skills`;
    const names = (body: { buckets: Record<string, { name: string }[]> }, bucket: string) => body.buckets[bucket].map((item) => item.name);
    // A list with a name the bucket holds already keeps the rest.
    expect(names((await call("POST", `${skills}/bulk`, { bucket: "must_have", names: ["linux", "Docker", " docker "] })).body, "must_have")).toEqual(["Linux", "SQL", "Docker"]);
    expect(await call("POST", skills, { bucket: "nice_to_have", name: "sql" })).toMatchObject({ status: 409, body: { detail: '"SQL" is already an entry under Must-have on this job.' } });
    expect(await call("POST", `${skills}/bulk`, { bucket: "must_have", names: ["A", "B", "C"] })).toMatchObject({ status: 409, body: { detail: "Must-have can take two more skills (the limit is five). Nothing was added." } });
    expect((await call("PATCH", `${skills}/must_have:SQL`, { name: "Docker" })).status).toBe(409);
    expect(names((await call("PATCH", `${skills}/must_have:SQL`, { bucket: "nice_to_have" })).body, "nice_to_have")).toEqual(["SQL"]);
    expect((await call("POST", skills, { bucket: "behavioural", name: "Culture fit" })).status).toBe(422);
  });

  it("verifies an employer from start to decision", async () => {
    as("p-owner");
    const before = await call("GET", "/bgv/candidates/cand-nitin");
    const waiting = before.body.verifications.find((item: { status: string }) => item.status === "pending");
    const draft = await call("POST", `/bgv/verifications/${waiting.id}/draft`, {});
    expect((await call("POST", `/bgv/verifications/${waiting.id}/decision`, { verified: true })).status).toBe(409);
    await call("POST", `/bgv/verifications/${waiting.id}/send`, { subject: draft.body.subject, body: draft.body.body });
    await call("POST", `/bgv/verifications/${waiting.id}/decision`, { verified: true, note: null });
    const after = await call("GET", "/bgv/candidates/cand-nitin");
    expect(after.body.verifications.find((item: { id: string }) => item.id === waiting.id).status).toBe("verified");
  });
});

describe("a job's 30 days, extra time and the level suggestion", () => {
  const DAY = 86_400_000;
  const JOB = "job-data";

  it("holds, removes the hold and the close within the 30 days, and keeps counting them", async () => {
    as("p-owner");
    const held = await call("POST", `/jobs/${JOB}/put-on-hold`);
    expect(held.body).toMatchObject({ validity_state: "on_hold", validity_sentence: expect.stringMatching(/^\d+ days? left for this job$/) });
    expect(held.body.held_at).toBeTruthy();
    expect((await call("POST", `/jobs/${JOB}/put-on-hold`)).body.detail).toBe("This job is already on hold.");
    const resumed = await call("POST", `/jobs/${JOB}/remove-hold`);
    expect(resumed.body).toMatchObject({ validity_state: "active", held_at: null, validity_sentence: held.body.validity_sentence });
    await call("POST", `/jobs/${JOB}/close`, { reason: null });
    expect((await call("POST", `/jobs/${JOB}/remove-close`)).body).toMatchObject({ validity_state: "active", closed_at: null });
    expect((await call("POST", `/jobs/${JOB}/activate-as-new`)).body.detail).toBe("This job still has days left. Remove the hold or the close to continue it.");
  });

  it("after the 30 days, only activates the job as a new one, linked to it and carrying its candidates", async () => {
    as("p-owner");
    await call("POST", `/jobs/${JOB}/put-on-hold`);
    update((draft) => {
      Object.assign(draft.hiring.setups[JOB], { publishedAt: new Date(Date.now() - 40 * DAY).toISOString(), renewedAt: null });
    });
    expect((await call("GET", `/jobs/${JOB}`)).body).toMatchObject({ validity_state: "over", validity_sentence: "30 days are over for this job" });
    expect((await call("POST", `/jobs/${JOB}/remove-hold`)).body.detail).toMatch(/^30 days are over for this job, so it will be activated as a new job\./);
    const before = getState().applications.filter((item) => item.jobId === JOB).map((item) => item.candidateId);
    const created = await call("POST", `/jobs/${JOB}/activate-as-new`);
    expect(created.status).toBe(201);
    expect(created.body).toMatchObject({ status: "draft", previous_job_id: JOB, title: (await call("GET", `/jobs/${JOB}`)).body.title, validity_state: "draft" });
    const carried = getState().applications.filter((item) => item.jobId === created.body.id);
    expect(carried.map((item) => item.candidateId).sort()).toEqual([...before].sort());
    expect(carried.every((item) => item.stage === "Applied" && item.history[0].note === "From the earlier job" && item.assessment.report === null)).toBe(true);
  });

  it("records only the extra minutes before the start, and says Extra time given", async () => {
    as("p-owner");
    const invited = getState().applications.find((item) => item.assessment.status === "invited" && getState().jobs.find((job) => job.id === item.jobId)?.companyId === "co-northwind")!;
    const path = `/pipeline/applications/${invited.id}/assessment/extra-time`;
    expect((await call("GET", path)).body).toEqual({ extra_minutes: 0, extra_time_given: false, label: null, editable: true });
    expect((await call("PUT", path, { extra_minutes: 30 })).body).toEqual({ extra_minutes: 30, extra_time_given: true, label: "Extra time given", editable: true });
    expect((await call("PUT", path, { extra_minutes: 999 })).status).toBe(422);
    update((draft) => {
      draft.applications.find((item) => item.id === invited.id)!.assessment.status = "in progress";
    });
    expect((await call("PUT", path, { extra_minutes: 0 })).body.detail).toBe("The conversation has started, so its time can no longer change.");
    expect((await call("GET", path)).body).toMatchObject({ extra_minutes: 30, editable: false });
    const notInvited = getState().applications.find((item) => item.assessment.status === "not invited" && getState().jobs.find((job) => job.id === item.jobId)?.companyId === "co-northwind")!;
    expect((await call("GET", `/pipeline/applications/${notInvited.id}/assessment/extra-time`)).status).toBe(404);
  });

  it("suggests a level from the title, duties and reporting line by the fixed rules", async () => {
    as("p-owner");
    const said = await call("POST", "/api/v2/vhint/level-suggestion", { title: "Engineering Manager", duties: "", reporting_to: "" });
    expect(said.body).toEqual({ suggested_level: "Managerial", definition: "Manages a team, or is responsible for a sub-function or specialised area" });
    expect((await call("POST", "/api/v2/vhint/level-suggestion", { title: "Programme lead", duties: "", reporting_to: "" })).body).toEqual({ suggested_level: null, definition: null });
  });
});

describe("no new invitation on a held, closed or expired job", () => {
  it.each([
    [{ heldAt: new Date().toISOString() }, "This job is on hold, so nobody can be sent the assessment until the hold is removed."],
    [{ closedAt: new Date().toISOString() }, "This job is closed, so nobody new can be invited to its assessment. Its assessment records are no longer available to the team, and a report written now could not be read."],
    [{ publishedAt: new Date(Date.now() - 40 * 86_400_000).toISOString(), renewedAt: null }, "30 days are over for this job, so no new assessment can be sent. Activate it as a new job to send more."],
  ])("refuses with the server's sentence", async (change, sentence) => {
    as("p-owner");
    const applied = getState().applications.find((item) => item.jobId === "job-backend" && item.stage === "Applied")!;
    update((draft) => {
      Object.assign(draft.hiring.setups["job-backend"], change);
    });
    const sent = await call("POST", "/pipeline/jobs/job-backend/select-candidates", { link_ids: [applied.id] });
    expect(sent).toMatchObject({ status: 409, body: { detail: sentence } });
    const moved = await call("POST", `/pipeline/applications/${applied.id}/change-status`, { status: "assessment_invited", remarks: null });
    expect(moved).toMatchObject({ status: 409, body: { detail: sentence } });
  });
});
