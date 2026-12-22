// @vitest-environment jsdom
// The V-HINT routes answer the product's pages in the server's shapes: the
// settings and their one-way lock, the list in words, the written analysis,
// the decision rule, and the access panel with its BGV section.
import { beforeEach, describe, expect, it } from "vitest";
import { resetDemo, update } from "@/lib/demo-sim/store";
import { apiPath, DemoRefusal, DemoReply, match, type Method } from "../router";
import { NARRATIVES } from "../content";
import { signIn } from "../session";
// Only this lane's routes, so another lane's unfinished file cannot stop this test.
import "./vhint";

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

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  as("p-owner");
});

describe("V-HINT demo routes", () => {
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
    expect(backend.body.at(-1)).toMatchObject({ grades: { A: "Low", B: "Medium", C: "Low", D: "Low" }, decision: "Do not proceed" });
  });

  it("shows the written analysis over the sample grades, and no number beside a grade", async () => {
    const { body: report, status } = await call("GET", "/api/v2/vhint/links/app-meena-data");
    expect(status).toBe(200);
    const narrative = NARRATIVES["app-meena-data"];
    expect(report.overall).toMatchObject({ phrase: "Highly Matching", recommendation: "Proceed", summary: narrative.overall, focus: narrative.focus, first_questions: narrative.first_questions });
    expect(report.job.grade).toBe("Junior");
    expect(report.parameters.C).toMatchObject({ grade: "Very High", summary: narrative.parameters.C.summary, probes: narrative.parameters.C.probes });
    expect(report.qa.A).toEqual(narrative.parameters.A.qa);
    expect(report.join_stay.join).toMatchObject({ grade: narrative.join.grade, paragraph: narrative.join.paragraph });
    expect(report.join_stay.stay).toMatchObject({ line: "Likely to stay for three years", grade: narrative.stay.grade, paragraph: narrative.stay.paragraph, next_round_questions: narrative.next_round_questions });
    expect(report.facts.expected_pay).toEqual({ value: "20 LPA", vs_requirement: "Within range" });
    expect(report.lock_status).toBe("Locked");
    expect(JSON.stringify([report.overall.phrase, Object.values(report.parameters).map((item) => (item as { grade: string }).grade)])).not.toMatch(/\d/);
    expect(JSON.stringify(report)).not.toMatch(/\u2014/);
  });

  it("needs a reason for a decision that differs from the recommendation", async () => {
    const url = "/api/v2/vhint/links/app-meena-data/manager-decision";
    expect((await call("POST", url, { decision: "Hold", reason: null })).status).toBe(422);
    const agreed = await call("POST", url, { decision: "Proceed to next round", reason: null });
    expect(agreed.body.decision).toMatchObject({ choice: "Proceed to next round" });
    expect((await call("GET", "/api/v2/vhint/jobs/job-data/analyses")).body[0].decision).toBe("Proceed to next round");
  });

  it("locks once, and asks a reason for a change after the lock", async () => {
    const url = "/api/v2/vhint/jobs/job-fleet/settings";
    const before = await call("GET", url);
    expect(before.body).toMatchObject({ job_title: "Fleet Platform Lead", lock_status: "Not locked", can_edit: true });
    expect((await call("POST", `${url}/lock`)).status).toBe(409);
    expect((await call("POST", `${url}/suggest-outcomes`)).status).toBe(202);
    expect((await call("POST", `${url}/suggest-join-stay`)).status).toBe(202);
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

  it("answers the Tatva Assessment report, its evidence and its transcript in words", async () => {
    const report = await call("GET", "/api/v2/assessments/reports/links/app-meena-data");
    expect(report.body).toMatchObject({ overall_grade: "Highly Matching", must_have: ["SQL", "Dashboards", "Clear writing"].map((name) => expect.objectContaining({ name })) });
    const citations = await call("GET", "/api/v2/assessments/reports/links/app-meena-data/citations");
    expect(citations.body.statements[0].evidence.length).toBeGreaterThan(0);
    const transcript = await call("GET", "/api/v2/assessments/transcripts/links/app-meena-data?limit=50&offset=0");
    expect(transcript.body).toMatchObject({ status: "completed", candidate_name: "Meena Example" });
    expect(transcript.body.total).toBe(Object.values(NARRATIVES["app-meena-data"].parameters).reduce((sum, item) => sum + item.qa.length, 0));
    expect(JSON.stringify(report.body)).not.toMatch(/\u2014/);
  });
});

describe("the written analysis in the specification's structure", () => {
  const SUBS = {
    A: ["Qualification", "Experience in years", "Responsibilities", "Must-have skills", "Nice-to-have skills", "Capabilities at the job level"],
    B: ["Function knowledge", "Practices and process fit", "Working with the function's stakeholders"],
    C: ["Business context", "Business priorities", "Working environment"],
  } as const;

  for (const [linkId, jobId, level] of [
    ["app-anaya-trainee", "job-trainee", "Entry Level"],
    ["app-farhan-head-eng", "job-head-eng", "Leadership"],
    ["app-radhika-cfo", "job-cfo", "CXO"],
    ["app-kiran-backend", "job-backend", "Managerial"],
  ] as const) {
    it(`shows every part of ${linkId}`, async () => {
      const narrative = NARRATIVES[linkId];
      const { body: report, status } = await call("GET", `/api/v2/vhint/links/${linkId}`);
      expect(status).toBe(200);
      expect(report.job.grade).toBe(level);
      expect(report.overall).toMatchObject({ phrase: narrative.phrase, recommendation: narrative.recommendation, summary: narrative.overall });
      for (const key of ["A", "B", "C"] as const) {
        expect(report.parameters[key].sub.map((sub: { label: string }) => sub.label)).toEqual([...SUBS[key]]);
        const subs = narrative.parameters[key].subs as Record<string, { grade: string; text: string }>;
        for (const sub of report.parameters[key].sub) expect(sub).toMatchObject({ grade: subs[sub.key].grade, text: subs[sub.key].text });
      }
      const must = report.parameters.A.sub.find((sub: { key: string }) => sub.key === "must_have_skills");
      expect(must.evidence).toEqual(narrative.parameters.A.subs.must_have_skills.evidence);
      expect(report.parameters.A.expected_at_grade).toBe(narrative.parameters.A.expected_at_grade);
      expect(report.parameters.D.outcomes).toEqual(narrative.parameters.D.outcomes.map((outcome, index) => ({ id: `o${index + 1}`, ...outcome })));
      expect(report.overall.must_have_cap_applied).toBe(must.evidence.some((row: { status: string }) => row.status === "Not shown"));
      // The job's locked settings carry the same five outcomes and level.
      const settings = await call("GET", `/api/v2/vhint/jobs/${jobId}/settings`);
      expect(settings.body).toMatchObject({ job_grade: level, lock_status: "Locked" });
      expect(settings.body.outcomes.map((item: { text: string }) => item.text)).toEqual(narrative.parameters.D.outcomes.map((outcome) => outcome.text));
      const list = await call("GET", `/api/v2/vhint/jobs/${jobId}/analyses`);
      expect(list.body.find((row: { link_id: string }) => row.link_id === linkId)).toMatchObject({
        phrase: narrative.phrase,
        grades: { A: narrative.parameters.A.grade, B: narrative.parameters.B.grade, C: narrative.parameters.C.grade, D: narrative.parameters.D.grade },
      });
    });
  }

  it("states the trainee's facts as her analysis does", async () => {
    const { body: report } = await call("GET", "/api/v2/vhint/links/app-anaya-trainee");
    expect(report.proof).toEqual({ attached: true, note: "Consistent with the candidate's account." });
    expect(report.facts.documents).toEqual({ pan: "Yes", aadhaar: "Yes", pf_uan: "No" });
    expect(report.facts.expected_pay.vs_requirement).toBe("Within range");
    expect(report.facts.notice.vs_requirement).toBe("Within the joining window");
    expect(report.join_stay.stay.line).toBe("Likely to stay for two years");
    expect(report.join_stay.stay.drivers).toEqual([
      { key: "learning", label: "Learning", fit: "Fits" },
      { key: "growth", label: "Growth", fit: "Partly fits" },
      { key: "scope", label: "Scope", fit: "Partly fits" },
    ]);
    const access = await call("GET", "/api/v2/report-access/links/app-anaya-trainee");
    expect(access.body.bgv.state).toBe("No previous employer");
  });

  it("compares pay in crore and notice in months", async () => {
    const farhan = (await call("GET", "/api/v2/vhint/links/app-farhan-head-eng")).body;
    expect(farhan.facts.expected_pay).toEqual({ value: "1.1 Cr", vs_requirement: "Within range" });
    expect(farhan.join_stay.stay.line).toBe("Likely to stay for five years");
    const radhika = (await call("GET", "/api/v2/vhint/links/app-radhika-cfo")).body;
    expect(radhika.facts.notice).toEqual({ value: "3 months", vs_requirement: "Within the joining window" });
    expect(radhika.join_stay.stay.line).toBe("Likely to stay for four years");
  });
});
