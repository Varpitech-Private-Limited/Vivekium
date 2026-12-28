// @vitest-environment jsdom
// The V-HINT routes answer the product's pages in the server's shapes: the
// settings and their one-way lock, the list in words, the 4.0 report and what
// it waits for, the decision rule, and the access panel with its BGV section.
import { beforeEach, describe, expect, it } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { finishAssessment } from "@/lib/demo-sim/actions";
import { apiPath, DemoRefusal, DemoReply, match, type Method } from "../router";
import { DOSSIERS } from "../content/reports";
import { signIn } from "../session";
// Only this lane's routes, so another lane's unfinished file cannot stop this test.
import "./vhint";
import "./jobs-candidates";

/** The request as backend.ts runs it, without the latency. */
const call = async (method: Method, url: string, body?: unknown) => {
  const path = apiPath(url)!;
  const found = match(method, path);
  if (!found) return { status: 501, body: null };
  try {
    const result = await found.handler({ method, path, params: found.params, query: new URL(url, "http://demo.invalid").searchParams, body, form: null });
    const done = result instanceof DemoReply ? result : new DemoReply(200, result);
    return { status: done.status, body: JSON.parse(JSON.stringify(done.body ?? null)) };
  } catch (error) {
    if (error instanceof DemoRefusal) return { status: error.status, body: { detail: error.detail } };
    throw error;
  }
};

const as = (personaId: string) => {
  update((draft) => {
    draft.session.company = personaId;
  });
  signIn({ portal: "company", personaId });
};

/** Put somebody on the Data Analyst job: only its team reaches it. */
const onTeam = (staffId: string, role: string) =>
  update((draft) => {
    draft.access.assignments.push({ id: `seat-${staffId}`, jobId: "job-data", staffId, role, permissions: {}, at: "", by: "" });
  });

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  as("p-owner");
});

describe("V-HINT demo routes", () => {
  it("holds a finished report for credits, in the server's words, and never says it failed", async () => {
    update((draft) => {
      Object.assign(draft.workspaces.find((item) => item.companyId === "co-northwind")!, { lots: [], ledger: [] });
      const report = draft.applications.find((item) => item.id === "app-jane-backend")!.assessment.report!;
      finishAssessment(draft, "app-john-backend", report);
    });
    const WAITING = "Assessment completed. Buy a plan to receive the report.";
    expect((await call("GET", "/api/v2/vhint/links/app-john-backend/state")).body).toMatchObject({ state: "waiting_for_credits", message: WAITING });
    const rows = (await call("GET", "/api/v1/jobs/job-backend/candidates?page=1")).body.results;
    const john = rows.find((row: { link_id: string }) => row.link_id === "app-john-backend") ?? (await call("GET", "/api/v1/jobs/job-backend/candidates?page=2")).body.results.find((row: { link_id: string }) => row.link_id === "app-john-backend");
    expect([john.progress_state, john.progress]).toEqual(["waiting_credits", WAITING]);
  });

  it("gives the Conversation notes of every complete assessment, and none before", async () => {
    const done = await call("GET", "/api/v2/proctoring/links/app-nitin-backend/report");
    expect(done.status).toBe(200);
    expect(done.body.summary).toBe("Nothing was noted during this conversation.");
    const invited = await call("GET", "/api/v2/proctoring/links/app-john-backend/report");
    expect(invited).toEqual({ status: 404, body: { detail: "The conversation notes are not ready" } });
  });

  it("lists every Northwind analysis in words, best first", async () => {
    const data = await call("GET", "/api/v2/vhint/jobs/job-data/analyses");
    expect(data.body[0]).toEqual(
      expect.objectContaining({ link_id: "app-meena-data", phrase: "Highly Matching", grades: { A: "Very High", B: "High", C: "Very High", D: "Very High" }, decision: null }),
    );
    const backend = await call("GET", "/api/v2/vhint/jobs/job-backend/analyses");
    const phrases = backend.body.map((row: { phrase: string }) => row.phrase);
    const order = ["Highly Matching", "Matching", "Partly Matching", "Not Matching"];
    expect(phrases.every((phrase: string) => order.includes(phrase))).toBe(true);
    expect(phrases).toEqual([...phrases].sort((a: string, b: string) => order.indexOf(a) - order.indexOf(b)));
    expect(backend.body.at(-1)).toMatchObject({ grades: { A: "Low", B: "Medium", C: "Low", D: "Low" }, decision: "Not shortlisted" });
  });

  it("serves the 5.0 report with its decision, and no number beside a grade", async () => {
    const { body: report, status } = await call("GET", "/api/v2/vhint/links/app-meena-data");
    expect(status).toBe(200);
    const dossier = DOSSIERS["app-meena-data"];
    expect(report).toMatchObject({ report_version: "5.0", job_id: "job-data", decision: null, can_decide: true, earlier_format: false });
    expect(report.header).toMatchObject({ company: "Vivekium", legal_name: "Varpitech Private Limited", title: "V-HINT Analysis" });
    expect(report.summary).toMatchObject({ overall: "Very High", remark: dossier.narrative });
    expect(report.job).toMatchObject({ level: "Junior" });
    expect(report.parts.map((part: { key: string }) => part.key)).toEqual(["job_requirements", "functional_alignment", "business_match", "performance_outcomes"]);
    expect(report.parts[2]).toMatchObject({ remark: dossier.business.remarks, questions: dossier.business.probes.slice(0, 5) });
    expect(report.join_stay.stay).toMatchObject({ grade: dossier.stay.likelihood, remark: expect.stringContaining(dossier.stay.rationale), proof: "Only stated" });
    expect(report.join_stay.join.checks.length).toBeGreaterThan(0);
    expect(report.background.employers.map((row: { period: string }) => row.period)).toEqual(expect.arrayContaining([expect.stringContaining("(Verified)")]));
    expect(JSON.stringify([report.summary.overall, report.summary.parts, report.parts.map((part: { grade: string; groups: unknown }) => [part.grade, part.groups])])).not.toMatch(/\d/);
    expect(JSON.stringify(report)).not.toMatch(/Do not proceed|proctoring|integrity/i);
  });

  it("says where a report stands before it can be read", async () => {
    expect((await call("GET", "/api/v2/vhint/links/app-meena-data/state")).body).toEqual({ state: "ready", message: "The V-HINT Analysis is ready.", waiting_for: [] });
    expect((await call("GET", "/api/v2/vhint/links/app-sam-backend")).status).toBe(404);
    expect((await call("GET", "/api/v2/vhint/links/app-sam-backend/state")).body).toMatchObject({ state: "waiting", waiting_for: [expect.stringMatching(/^The candidate has not (started|finished) the assessment\.$/)] });
    expect((await call("GET", "/api/v2/vhint/links/nobody/state")).status).toBe(404);
  });

  it("needs a reason for Not shortlisted, and none for Shortlist or Hold", async () => {
    const url = "/api/v2/vhint/links/app-meena-data/manager-decision";
    expect((await call("POST", url, { decision: "Do not proceed", reason: "No." })).status).toBe(422);
    expect((await call("POST", url, { decision: "Not shortlisted", reason: null })).status).toBe(422);
    expect((await call("POST", url, { decision: "Hold", reason: null })).status).toBe(200);
    const agreed = await call("POST", url, { decision: "Shortlist", reason: null });
    expect(agreed.body.decision).toMatchObject({ choice: "Shortlist" });
    expect((await call("GET", "/api/v2/vhint/jobs/job-data/analyses")).body[0].decision).toBe("Shortlist");
  });

  it("locks once, and asks a reason for a change after the lock", async () => {
    const url = "/api/v2/vhint/jobs/job-fleet/settings";
    const before = await call("GET", url);
    expect(before.body).toMatchObject({ job_title: "Fleet Platform Lead", lock_status: "Not locked", can_edit: true });
    expect((await call("POST", `${url}/lock`)).status).toBe(409);
    expect((await call("POST", `${url}/suggest-outcomes`)).status).toBe(202);
    expect((await call("POST", `${url}/suggest-join-stay`)).status).toBe(202);
    // The five agreed results are confirmed with every field, then the grade meanings agreed (build document sections 3 and 7).
    expect((await call("POST", `${url}/lock`)).body.detail).toBe("Confirm the 5 agreed results before locking.");
    const suggested = (await call("GET", url)).body.outcomes as { text: string; source: string }[];
    const bare = await call("PUT", url, { results_confirmed: true });
    expect(bare.status).toBe(422);
    expect(bare.body.detail).toMatch(/^Before confirming, give the definition, how it is checked, result type, target, importance of ".+". The company sets each target\.$/);
    const full = suggested.map((item) => ({ ...item, definition: "What counts as done.", how_checked: "The monthly report.", result_type: "Number", target: "Ten a month", importance: "High" }));
    expect((await call("PUT", url, { outcomes: full, results_confirmed: true })).body).toMatchObject({ results_confirmed: true, grades_agreed: false });
    expect((await call("POST", `${url}/lock`)).body.detail).toBe("Agree the meaning of the grades before locking.");
    expect((await call("PUT", url, { grades_agreed: true })).body).toMatchObject({ grades_agreed: true, grade_meanings: expect.arrayContaining([expect.objectContaining({ grade: "Medium" })]) });
    const refused = await call("POST", `${url}/lock`);
    expect(refused.body.detail).toMatch(/^Answer the Join and Stay questions before locking: the pay range/);
    await call("PUT", url, {
      pay_min_inr: 4500000,
      pay_max_inr: 6000000,
      join_stay: { stay_horizon_years: 4, needed_by_date: "2027-04-01", max_notice_days: 90, notice_buyout_allowed: false, decision_days_after_final_round: 7 },
    });
    const locked = await call("POST", `${url}/lock`);
    expect(locked.body).toMatchObject({ lock_status: "Locked", outcomes: expect.arrayContaining([expect.objectContaining({ source: "ai" })]) });
    expect((await call("POST", `${url}/lock`)).body.detail).toBe("The settings are already locked.");
    expect((await call("PUT", url, { job_grade: "CXO" })).status).toBe(422);
    expect((await call("PUT", url, { job_grade: "CXO", reason: "The role now reports to the board." })).body.job_grade).toBe("CXO");
  });

  it("hides pay and detail from people who may not see them", async () => {
    onTeam("p-interviewer", "interview_manager");
    as("p-interviewer");
    const settings = await call("GET", "/api/v2/vhint/jobs/job-data/settings");
    expect(settings.body).toMatchObject({ can_edit: false, pay_min_inr: null, pay_max_inr: null });
    expect((await call("PUT", "/api/v2/vhint/jobs/job-data/settings", { work_location: "Pune" })).status).toBe(403);
  });

  it("answers the access panel and the employer's request", async () => {
    const meena = await call("GET", "/api/v2/report-access/links/app-meena-data");
    expect(meena.body.consent.status).toBe("Consented");
    expect(meena.body.bgv.employers.map((row: { status: string }) => row.status)).toEqual(["Employer confirmed", "Response received"]);
    const kiran = await call("GET", "/api/v2/report-access/links/app-kiran-backend");
    expect(kiran.body.access).toMatchObject({ download_open: false, can_request: true });
    expect((await call("POST", "/api/v2/report-access/links/app-kiran-backend/request", { undertaking: false })).status).toBe(422);
    const sent = await call("POST", "/api/v2/report-access/links/app-kiran-backend/request", { undertaking: true });
    expect(sent.body.consent.employer_request).toEqual({ sent: true, status: "Pending" });
  });

  it("shows each state of a report that cannot be read yet, the same in the table and on its page", async () => {
    const { results } = (await call("GET", "/api/v1/jobs/job-qa/candidates")).body;
    const failed = expect.stringMatching(/^The V-HINT Analysis could not be written after several attempts\. /);
    for (const [id, state, message, progress] of [
      ["app-nisha-qa", "ready", "The V-HINT Analysis is ready.", null],
      ["app-kunal-qa", "being_written", "The V-HINT Analysis is being written.", "Report being written"],
      ["app-yash-qa", "being_written", "The V-HINT Analysis is being written. The record of the assessment session is added first.", "Report being written"],
      ["app-uday-qa", "failed", failed, "Report failed"],
    ]) {
      const { activity, ...said } = (await call("GET", `/api/v2/vhint/links/${id}/state`)).body;
      expect(said).toEqual({ state, message, waiting_for: [] });
      // Only a run that has started has milestones to show (vhint-writing.test.ts).
      expect(Boolean(activity), id as string).toBe(id === "app-kunal-qa");
      expect((await call("GET", `/api/v2/vhint/links/${id}`)).status).toBe(state === "ready" ? 200 : 404);
      expect(results.find((row: { link_id: string }) => row.link_id === id), id as string).toMatchObject({ has_report: state === "ready", progress });
    }
  });

  it("writes a failed report again on Try again, and leaves one that has not failed as it is", async () => {
    const tried = await call("POST", "/api/v2/vhint/links/app-uday-qa/retry");
    expect(tried.body).toMatchObject({ state: "being_written" });
    expect((await call("GET", "/api/v2/vhint/links/app-uday-qa/state")).body.state).toBe("being_written");
    // As on the server, Try again on a report that has not failed changes nothing and says where it stands.
    expect((await call("POST", "/api/v2/vhint/links/app-uday-qa/retry")).body.state).toBe("being_written");
    expect((await call("POST", "/api/v2/vhint/links/app-nisha-qa/retry")).body.state).toBe("ready");
  });

  it("asks what the person may do on that job, not on their account", async () => {
    as("p-manager");
    // Given on the Senior Backend Engineer job, and part of no Hiring Manager's account.
    expect((await call("POST", "/api/v2/report-access/links/app-kiran-backend/request", { undertaking: true })).status).toBe(200);
    expect((await call("POST", "/api/v2/report-access/links/app-meena-data/request", { undertaking: true })).status).toBe(403);
  });

  it("withholds the detail and the verification findings from people who may not see them", async () => {
    const whole = (await call("GET", "/api/v2/vhint/links/app-meena-data")).body;
    onTeam("p-recruiter", "recruiter");
    update((draft) => {
      const pins = draft.staff.find((member) => member.id === "p-recruiter")!.pins;
      Object.assign(pins, { view_candidate_reports: true, view_detailed_analysis: false, view_bgv_findings: false, submit_hiring_recommendation: false });
    });
    as("p-recruiter");
    const { body: report, status } = await call("GET", "/api/v2/vhint/links/app-meena-data");
    expect(status).toBe(200);
    expect(report.summary).toEqual(whole.summary);
    // Every grade stays; the remarks and sources behind an item and the questions do not.
    const items = (from: typeof report) => from.parts.flatMap((part: { items: { name: string; grade: string; remark: string; source: string }[] }) => part.items);
    expect(items(report).length).toBeGreaterThan(5);
    items(report).forEach((item: { name: string; grade: string; remark: string; source: string }, index: number) => {
      expect(item).toMatchObject({ name: items(whole)[index].name, grade: items(whole)[index].grade, remark: "", source: "" });
    });
    for (const part of report.parts) expect(part.questions).toEqual([]);
    expect(report.questions_answers).toEqual({ note: "The questions and answers are part of the detailed analysis, which your access does not include.", items: [] });
    expect(report.background).toEqual({ status: "Verification findings are not included in this copy.", employers: [], remark: "", note: "" });
    expect(report.can_decide).toBe(false);
  });

  it("answers the questions and answers of the assessment, from the report itself", async () => {
    const report = (await call("GET", "/api/v2/vhint/links/app-meena-data")).body;
    const items = report.questions_answers.items;
    const transcript = await call("GET", "/api/v2/assessments/transcripts/links/app-meena-data?limit=5&offset=5");
    expect(transcript.body).toMatchObject({ status: "completed", candidate_name: "Meena Example", total: items.length });
    expect(transcript.body.exchanges.map((row: { ordinal: number; question: string }) => [`Q${row.ordinal}`, row.question])).toEqual(items.slice(5, 10).map((item: { ref: string; question: string }) => [item.ref, item.question]));
  });

  it("no longer answers the routes the V-HINT Analysis replaced", async () => {
    for (const path of ["/api/v2/assessments/reports/links/app-meena-data", "/api/v2/assessments/reports/links/app-meena-data/citations", "/api/v2/vhint/links/app-meena-data/qa-pdf"]) {
      expect((await call("GET", path)).status, path).toBe(501);
    }
  });

  it("carries the locked settings into the report, one line for each outcome", async () => {
    for (const { id, jobId } of getState().applications.filter((item) => DOSSIERS[item.id])) {
      const { body: report, status } = await call("GET", `/api/v2/vhint/links/${id}`);
      if (status !== 200) continue; // another company's, or no longer shared
      const settings = (await call("GET", `/api/v2/vhint/jobs/${jobId}/settings`)).body;
      expect(settings.lock_status, jobId).toBe("Locked");
      expect(report.job, id).toMatchObject({ level: settings.job_grade });
      const outcomes = report.parts[3].items.filter((item: { group: string }) => item.group === report.parts[3].groups.at(-1).key);
      expect(outcomes.map((item: { name: string }) => item.name), id).toEqual(settings.outcomes.map((item: { text: string }) => item.text));
    }
  });

  it("tells an employer when a candidate has no previous employer", async () => {
    expect((await call("GET", "/api/v2/report-access/links/app-anaya-trainee")).body.bgv.state).toBe("No previous employer");
  });
});
