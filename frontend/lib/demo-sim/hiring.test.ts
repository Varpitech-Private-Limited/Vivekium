// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { NARRATIVES } from "@/lib/demo-backend/content";

import { apply, deleteCandidate, sendEmail } from "./actions";
import { renderEmail } from "./emails";
import { JOHN, createSeed } from "./seed";
import {
  acceptInvitation, advanceForCompany, aiMatch, answerCheck, closeJob, createJob, draftJd, duplicateJob, employersToAsk, familyFor, jobStatus, publishBlockers, publishJob, registerCompany, saveAnalysis, saveDetails, saveJd, saveSkills, inviteToAssessment, sendCheck, setArchived, staffInvitation, workspace, currentJobs,
} from "./hiring";
import { jobVolumes } from "./dashboard";
import { buildReport, evidenceOf, reportText } from "./hiring-report";
import { PARAMETERS, type DemoState } from "./types";
import { adjustReports, balance, holds, inviteStaff, setActive, workspaceFor } from "./workspace";

const JOB = "job-fleet";
const seeded = () => {
  const s = createSeed();
  s.session.company = "p-hr";
  return s;
};
const setup = (s: DemoState, id = JOB) => s.hiring.setups[id];
const job = (s: DemoState, id = JOB) => s.jobs.find((item) => item.id === id)!;

describe("publishing", () => {
  const details = { title: "Sales Lead", department: "Planning", location: "Pune", mode: "Office" as const, grade: "Managerial", period: "Immediately", reportingTo: "" };

  it("needs a description and saved skills, and nothing from a leader", () => {
    const s = seeded();
    s.leadership = [];
    const id = createJob(s, details, { ...draftJd(details, ["Negotiation"], "Own the region", ""), description: "" });
    expect(publishBlockers(job(s, id), setup(s, id))).toEqual(["write the job description", "save the skills"]);
    expect(() => publishJob(s, id)).toThrow("write the job description; save the skills");
    saveJd(s, id, { ...job(s, id).jd, description: "Own the region." });
    saveSkills(s, id, { must: ["Negotiation"], nice: [], behavioural: [] });
    publishJob(s, id);
    expect(job(s, id).status).toBe("Open");
    expect(job(s, id).family).toBe("sales");
  });

  it("starts a copy as a draft that is ready to publish", () => {
    const s = seeded();
    const copy = duplicateJob(s, "job-backend");
    expect(job(s, copy)).toMatchObject({ title: "Senior Backend Engineer (copy)", status: "Draft" });
    publishJob(s, copy);
    expect(job(s, copy).status).toBe("Open");
  });

  it("picks a department from the company's list, and keeps one removed since", () => {
    const s = seeded();
    expect(() => createJob(s, { ...details, department: "Sales" }, draftJd(details, ["Negotiation"], "", ""))).toThrow(/Hiring Team page/);
    workspaceFor(s, "co-northwind").departments = ["Planning"];
    const { title, department, location, mode } = job(s);
    const kept = { title, department, location, mode, grade: "Leadership", period: "Immediately", reportingTo: "" };
    saveDetails(s, JOB, kept);
    expect(() => saveDetails(s, JOB, { ...kept, department: "Finance" })).toThrow(/Hiring Team page/);
  });

  it("keeps the internal skill lists out of the JD a candidate reads", () => {
    const s = seeded();
    const before = structuredClone(job(s).jd);
    saveSkills(s, JOB, { must: ["Internal only"], nice: ["Also internal"], behavioural: ["Calm"] });
    expect(job(s).jd).toEqual(before);
  });
});

describe("applying by link", () => {
  it("puts the candidate in that job's pipeline, with the emails, and freezes the job", () => {
    const s = seeded();
    publishJob(s, JOB);
    const id = apply(s, JOHN, JOB);
    expect(s.applications.filter((item) => item.jobId === JOB).map((item) => item.candidateId)).toEqual([JOHN]);
    expect(s.emails[0]).toMatchObject({ template: "candidate_applied", to: "john.doe@example.com", data: { role: "Fleet Platform Lead" } });
    expect(() => saveJd(s, JOB, job(s).jd)).toThrow("were fixed on");
    expect(() => saveSkills(s, JOB, setup(s).skills)).toThrow("were fixed on");

    inviteToAssessment(s, [id]);
    expect(s.emails[0].template).toBe("candidate_action_needed");
    advanceForCompany(s, id);
    const application = s.applications.find((item) => item.id === id)!;
    expect(application.stage).toBe("Decision");
    advanceForCompany(s, id);
    expect(application.outcome).toBe("Selected");
  });

  it("hides a job from candidates when it is closed or archived", () => {
    const s = seeded();
    setArchived(s, "job-data", true);
    expect(job(s, "job-data").status).toBe("Closed");
    setArchived(s, "job-data", false);
    expect(job(s, "job-data").status).toBe("Open");
    closeJob(s, "job-data");
    setArchived(s, "job-data", true);
    setArchived(s, "job-data", false);
    expect(jobStatus(setup(s, "job-data"))).toBe("Closed");
    expect(job(s, "job-data").status).toBe("Closed");
  });

  it("matches on named skills and picks a conversation that suits the job", () => {
    const s = seeded();
    const jane = s.candidates.find((person) => person.id === "cand-jane");
    expect(aiMatch(setup(s, "job-backend"), jane)).toEqual({ grade: "Medium", shown: ["Python"] });
    expect(aiMatch(setup(s, "job-backend"), undefined).grade).toBe("Low");
    expect([familyFor("Data Analyst", "Engineering"), familyFor("Team Lead", "Finance"), familyFor("Architect", "Platform")]).toEqual(["data", "finance", "engineering"]);
  });
});

describe("the analysis", () => {
  const jane = (s: DemoState) => s.applications.find((item) => item.id === "app-jane-backend")!;

  it("is in words, and keeps what was said, confirmed and interpreted apart", () => {
    const s = seeded();
    const report = buildReport(s, jane(s))!;
    expect(Object.values(report.parameters).map((parameter) => parameter.label)).toEqual([...PARAMETERS]);
    const { overall, parameters, join_stay: stay } = report;
    // Grades are words; the written text may state ordinary facts such as years.
    expect(JSON.stringify([overall.phrase, overall.recommendation, Object.values(parameters).map(({ grade, sub }) => [grade, sub?.map((item) => item.grade)]), stay?.join.grade, stay?.stay.grade])).not.toMatch(/\d/);
    expect(JSON.stringify(report)).not.toMatch(/\b\d+(\.\d+)?\s*(%|percent|out of|\/\s*10|\/\s*100|points?)\b/i);
    expect(reportText(report)).toContain("Overall analysis: Matching. Proceed with focus areas.");
    const evidence = evidenceOf(s, jane(s));
    expect(evidence.said[0].text).toContain("I built the service in Python");
    expect(evidence.confirmed.map((line) => line.source)).toEqual(Array(6).fill("Juniper Sample Software"));
    expect(evidence.interpreted).toHaveLength(4);
    expect(buildReport(s, s.applications.find((item) => item.id === "app-sam-backend")!)).toBeNull();
  });

  it("shows the previous employer's answer, which can be given once", () => {
    const s = seeded();
    const john = s.candidates[0];
    const [first, second] = employersToAsk(s, john).map((item) => item.company);
    sendCheck(s, JOHN, first);
    expect(employersToAsk(s, john).map((item) => item.company)).toEqual([second]);
    const { token } = s.hiring.checks.at(-1)!;
    expect(renderEmail(s.emails[0]).action?.href).toBe(`/verify-employment/${token}`);
    const answers = { period: true, title: false, pay: true, third_party: true, education: true, address: true };
    expect(() => answerCheck(s, token, { period: true })).toThrow("Answer every required statement.");
    answerCheck(s, token, answers);
    expect(() => answerCheck(s, token, answers)).toThrow("already been completed");
    const application = s.applications.find((item) => item.id === "app-john-backend")!;
    expect(evidenceOf(s, application).confirmed.filter((line) => line.source === first)).toHaveLength(5);
  });

  it("asks no employer without the candidate's consent, and forgets a deleted candidate", () => {
    const s = seeded();
    const employer = s.candidates[0].profile.experience[0].company;
    sendCheck(s, JOHN, employer);
    s.hiring.decisions["app-john-backend"] = { choice: "Hold", reason: "", by: "", at: "" };
    s.consents.find((consent) => consent.key === "hr_contact_dpdp")!.given = false;
    expect(() => sendCheck(s, JOHN, s.candidates[0].profile.experience[1].company)).toThrow("has not agreed");
    deleteCandidate(s, JOHN);
    expect(JSON.stringify(s.hiring)).not.toMatch(/cand-john|app-john/);
    expect(s.emails.some((email) => email.template === "employment_check" && email.data.candidate === "John Doe")).toBe(false);
  });

  it("locks its settings once, and only when they are complete", () => {
    const s = seeded();
    expect(() => saveAnalysis(s, JOB, setup(s).analysis, true)).toThrow("all five performance outcomes, the pay range, every required Join and Stay answer");
    saveAnalysis(s, JOB, { ...setup(s, "job-backend").analysis, locked: false }, true);
    expect(setup(s).analysis.locked).toBe(true);
    expect(() => saveAnalysis(s, JOB, setup(s).analysis, false)).toThrow("locked");
  });
});

describe("which jobs a person sees", () => {
  it("is a Functional Head's own department, on every summary, and everything for the rest", () => {
    const s = seeded();
    const titles = () => workspace(s).jobs.map((item) => item.title);
    expect(titles()).toContain("Data Analyst");
    s.session.company = "p-functional";
    expect(titles().sort()).toEqual(["Fleet Platform Lead", "Frontend Engineer", "Mobile Engineer", "QA Engineer", "Senior Backend Engineer", "Site Reliability Engineer", "Head of Engineering"].sort());
    expect(jobVolumes(s).map((item) => item.title)).not.toContain("Data Analyst");
  });

  it("leaves archived jobs out of the summaries and keeps them on the Jobs page", () => {
    const s = seeded();
    setArchived(s, "job-data", true);
    expect(currentJobs(s).map((item) => item.id)).not.toContain("job-data");
    expect(jobVolumes(s).map((item) => item.id)).not.toContain("job-data");
    expect(workspace(s).jobs.map((item) => item.id)).toContain("job-data");
  });
});

describe("must-have skills", () => {
  it("never carry a better word than the evidence beneath them", () => {
    const s = seeded();
    advanceForCompany(s, "app-john-backend");
    advanceForCompany(s, "app-riya-data");
    const read = s.applications.filter((item) => item.assessment.report);
    expect(read.length).toBeGreaterThan(4);
    for (const item of read) {
      const report = buildReport(s, item)!;
      const skills = report.parameters.A.sub?.find((sub) => sub.key === "must_have_skills");
      if (!skills) continue;
      const order = ["Very High", "High", "Medium", "Low"];
      // A sample analysis caps the parameter at its skills word; a written one grades the whole parameter.
      if (!NARRATIVES[item.id]) expect(order.indexOf(report.parameters.A.grade), item.id).toBeGreaterThanOrEqual(order.indexOf(skills.grade));
      if (skills.evidence?.some((skill) => skill.status === "Not shown")) {
        expect(["Medium", "Low"]).toContain(skills.grade);
        // The must-have cap: no higher than Partly Matching.
        expect(["Partly Matching", "Not Matching"]).toContain(report.overall.phrase);
        expect(report.overall.must_have_cap_applied).toBe(true);
      }
    }
    const jane = buildReport(s, read.find((item) => item.id === "app-jane-backend")!)!;
    expect(jane.parameters.A.sub?.find((sub) => sub.key === "must_have_skills")?.evidence?.map((skill) => skill.status)).toEqual(["Demonstrated", "Demonstrated", "Demonstrated"]);
  });
});

describe("people in the workspace", () => {
  it("gives each role only its own work", () => {
    const s = seeded();
    const may = (id: string, capability: string) => {
      s.session.company = id;
      return holds(workspace(s).me, capability);
    };
    expect(may("p-owner", "manage_departments")).toBe(true);
    expect(may("p-manager", "publish_job")).toBe(false);
    expect(may("p-hr", "publish_job")).toBe(true);
    expect(may("p-recruiter", "publish_job")).toBe(true);
    expect(may("p-hr", "manage_departments")).toBe(false);
    expect(may("p-interviewer", "edit_job_description")).toBe(false);
    expect(may("nobody", "edit_job_description")).toBe(false);
    expect(may("p-interviewer", "submit_hiring_recommendation")).toBe(false);
  });

  it("registers a company once, with an empty workspace", () => {
    const s = seeded();
    const given = { name: "Jamie Sample", email: "jamie@example.com", company: "Maple Example Co", industry: "Retail" };
    registerCompany(s, given);
    expect(workspace(s)).toMatchObject({ me: { role: "client", status: "active" }, company: { name: "Maple Example Co" }, jobs: [] });
    expect(s.personas.at(-1)).toMatchObject({ role: "Company Owner", organisation: "Maple Example Co" });
    expect(balance(workspaceFor(s, workspace(s).company!.id))).toBe(20);
    expect(() => registerCompany(s, given)).toThrow("already registered");
  });

  it("invites nobody to an assessment without reports, and uses one for each analysis", () => {
    const s = seeded();
    const northwind = workspaceFor(s, "co-northwind");
    const before = balance(northwind);
    advanceForCompany(s, "app-sam-backend");
    expect(balance(northwind)).toBe(before);
    advanceForCompany(s, "app-sam-backend");
    expect(s.applications.find((item) => item.id === "app-sam-backend")?.assessment.report).toBeTruthy();
    expect(balance(northwind)).toBe(before - 1);
    adjustReports(s, "co-northwind", 1 - before, "Test", "Priya Sample");
    for (const invite of [() => inviteToAssessment(s, ["app-john-frontend"]), () => advanceForCompany(s, "app-john-frontend")]) expect(invite).toThrow("no reports left");
  });

  it("lets a person invited on the Hiring Team page join from the email, once", () => {
    const s = seeded();
    const invited = inviteStaff(s, "p-hr", { name: "N Person", email: "new.person@northwind.example", phone: "", role: "recruiter", department: null });
    const { id } = s.emails[0];
    expect(renderEmail(s.emails[0]).action?.href).toBe(`/join?invite=${id}`);
    const before = s.personas.length;
    acceptInvitation(s, id, "New Person");
    acceptInvitation(s, id, "Somebody Else");
    expect(s.personas).toHaveLength(before + 1);
    expect(workspace(s).me).toMatchObject({ id: invited, name: "New Person", role: "recruiter", status: "active" });
    setActive(s, "p-hr", invited, false);
    expect(staffInvitation(s, id)).toBeNull();
    expect(staffInvitation(s, "e-1")).toBeNull();
  });
});
