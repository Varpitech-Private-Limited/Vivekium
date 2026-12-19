// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

import { apply, deleteCandidate, sendEmail } from "./actions";
import { renderEmail } from "./emails";
import { JOHN, createSeed } from "./seed";
import {
  acceptInvitation, advanceForCompany, aiMatch, answerCheck, closeJob, confirmRole, createJob, draftJd, duplicateJob, editBrief, employersToAsk, familyFor, inviteLeader, jobStatus, leaderLink, openedByLeader, passDueDate, publishBlockers, publishJob, recordDecision, registerCompany, remindLeader, resendLeader, revokeLeader, saveAnalysis, saveJd, saveSkills, inviteToAssessment, sendCheck, setArchived, setDueDate, staffInvitation, submitLeader, workspace, currentJobs,
} from "./hiring";
import { jobVolumes } from "./dashboard";
import { buildReport, evidenceOf, reportText } from "./hiring-report";
import { consolidate, emptyBrief, leaderStatus, missingForConfirm, NO_ANSWERS, notUsed, type Answers, type LeaderInvite, type LeaderType } from "./leader-brief";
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
const seat = (s: DemoState, who: string) => setup(s).invites.find((invite) => invite.id === `${JOB}-${who}`)!;
const RAHUL: Answers = {
  ...NO_ANSWERS,
  function_mandate: "Engineering runs fleet tracking from the device to the screen.",
  leadership_expectations: "Lead the engineers closely and bring decisions to operations early.",
  judged_on: "Fewer customer calls about late vans",
  expected_results: [{ outcome: "Live tracking in each new region", measure: "Customers can see every van on opening day" }],
};
/** Rahul answers, the company settles the dispute. Everything but confirming. */
const settle = (s: DemoState) => {
  submitLeader(s, seat(s, "rahul").token, RAHUL);
  editBrief(s, JOB, setup(s).brief.version, { judged_on: "Live tracking working in every new region within 9 months" });
};

describe("the role gate", () => {
  it("refuses to publish before the role is confirmed, naming every missing step", () => {
    const s = seeded();
    expect(() => publishJob(s, JOB)).toThrow("settle the disagreement on: What the role will be judged on; write: The function's mandate; confirm the role on the Leaders tab");
    expect(job(s).status).toBe("Draft");
    expect(() => confirmRole(s, JOB, setup(s).brief.version)).toThrow("Before the role can be confirmed");
  });

  it("publishes once the role is confirmed, and tells everybody who was asked", () => {
    const s = seeded();
    settle(s);
    expect(publishBlockers(job(s), setup(s))).toEqual(["confirm the role on the Leaders tab"]);
    expect(() => publishJob(s, JOB)).toThrow("confirm the role");
    const before = s.emails.length;
    confirmRole(s, JOB, setup(s).brief.version);
    const told = s.emails.slice(0, s.emails.length - before);
    expect(told.every((email) => email.template === "role_confirmed")).toBe(true);
    expect(told.map((email) => email.toName).sort()).toEqual(["Divya Sample", "Kavya Example", "Meera Sample", "Nikhil Example", "Rahul Sample", "Tara Example"]);
    publishJob(s, JOB);
    expect(job(s).status).toBe("Open");
    expect(() => submitLeader(s, seat(s, "rahul").token, RAHUL)).toThrow("closed to changes");
    expect(() => inviteLeader(s, JOB, { type: "md", name: "A", email: "a@example.com" })).toThrow("closed to changes");
  });

  it("will not confirm a brief that changed while it was being read", () => {
    const s = seeded();
    settle(s);
    const { version } = setup(s).brief;
    submitLeader(s, seat(s, "rahul").token, { ...RAHUL, function_mandate: "Engineering owns fleet tracking and how it recovers." });
    expect(() => confirmRole(s, JOB, version)).toThrow("changed while you were reading");
  });

  it("starts every new job and every copy behind the gate", () => {
    const s = seeded();
    const details = { title: "Sales Lead", department: "Sales", location: "Pune", mode: "Office" as const, grade: "Managerial", period: "Immediately", reportingTo: "" };
    const created = createJob(s, details, draftJd(details, ["Negotiation"], "Own the region", ""));
    const copy = duplicateJob(s, "job-backend");
    for (const id of [created, copy]) expect(() => publishJob(s, id)).toThrow("confirm the role");
    expect(job(s, copy).title).toBe("Senior Backend Engineer (copy)");
    expect(setup(s, copy).invites).toEqual([]);
    expect(setup(s, "job-backend").invites).toHaveLength(5);
    expect(job(s, created).family).toBe("sales");
  });
});

describe("hearing the leaders", () => {
  it("shows a disagreement with both answers, chooses neither, and emails whoever asked", () => {
    const s = seeded();
    const [conflict] = setup(s).brief.conflicts;
    expect(conflict).toMatchObject({ topic: "judged_on", statements: [{ name: "Kavya Example" }, { name: "Nikhil Example" }] });
    expect(setup(s).brief.topics.judged_on.text).toBe("");
    submitLeader(s, seat(s, "nikhil").token, { ...seat(s, "nikhil").answers!, judged_on: "Live tracking working in every new region within 18 months" });
    expect(s.emails.slice(0, 2).map((email) => email.template)).toEqual(["leader_conflict", "leader_submitted"]);
    expect(renderEmail(s.emails[0]).paragraphs.join(" ")).toMatch(/Kavya Example, MD.*6 months.*Nikhil Example, CEO.*18 months/);
    expect(renderEmail(s.emails[0]).action?.href).toBe(`/demo-sim/company/jobs/${JOB}?tab=leaders`);
  });

  it("a withdrawn leader takes their words, and the disagreement, with them", () => {
    const s = seeded();
    revokeLeader(s, JOB, seat(s, "nikhil").id);
    expect(setup(s).brief.conflicts).toEqual([]);
    expect(JSON.stringify(setup(s).brief)).not.toContain("Nikhil");
    expect(leaderLink(s, seat(s, "nikhil").token)).toEqual({ closed: expect.stringContaining("withdrawn") });
  });

  it("has every status, and a resent link replaces the old one", () => {
    const s = seeded();
    expect(setup(s).invites.map((invite) => leaderStatus(invite))).toEqual(["Submitted", "Submitted", "Overdue", "Opened", "Invited"]);
    const divya = seat(s, "divya");
    openedByLeader(s, divya.token);
    expect(leaderStatus(divya)).toBe("Opened");
    passDueDate(s, JOB, divya.id);
    expect(leaderStatus(divya)).toBe("Overdue");
    const old = divya.token;
    resendLeader(s, JOB, divya.id);
    expect(leaderStatus(divya)).toBe("Opened");
    expect(leaderLink(s, old)).toEqual({ closed: expect.stringContaining("replaced") });
    expect(renderEmail(s.emails[0]).action?.href).toBe(`/demo-sim/leader/${divya.token}`);
    remindLeader(s, JOB, divya.id);
    expect(s.emails[0].template).toBe("leader_reminder");
    expect(leaderLink(s, "nonsense")).toEqual({ closed: expect.stringContaining("not valid") });
  });

  it("refuses a second seat for one address, a past date and short answers", () => {
    const s = seeded();
    expect(() => inviteLeader(s, JOB, { type: "cxo", name: "T", email: "TARA.example@northwind.example" })).toThrow("already invited");
    expect(() => setDueDate(s, JOB, seat(s, "divya").id, "2020-01-01T00:00:00Z")).toThrow("in the future");
    expect(() => submitLeader(s, seat(s, "divya").token, NO_ANSWERS)).toThrow("Please write a little more.");
  });

  const say = (id: string, type: LeaderType, given: Partial<Answers>): LeaderInvite => ({
    id, token: id, replaced: [], type, name: id, email: `${id}@example.com`, invitedBy: "p-hr", dueAt: "", openedAt: null, submittedAt: "x", remindedAt: null, revokedAt: null, draft: null, answers: { ...NO_ANSWERS, ...given },
  });

  it("joins answers that add to each other and keeps the company's own words", () => {
    const a = say("a", "md", { business_direction: "Open two regions", judged_on: "Reduce hiring time\nKeep customers" });
    const b = say("b", "ceo", { business_direction: "Protect what we have", judged_on: "reduce hiring time\nTrain the new managers" });
    const brief = consolidate([a, b], emptyBrief());
    expect(brief.conflicts).toEqual([]);
    expect(brief.topics.business_direction.text).toBe("Open two regions\nProtect what we have");
    expect(brief.topics.judged_on.text).toBe("Reduce hiring time\nKeep customers\nTrain the new managers");
    brief.topics.judged_on = { ...brief.topics.judged_on, text: "Our words", edited: true };
    expect(consolidate([a, b], brief).topics.judged_on.text).toBe("Our words");
    expect(missingForConfirm(brief)).toEqual(["write: The function's mandate", "write: Expected results"]);
  });

  it("treats a no against a yes, different measures and unrelated answers as disagreements", () => {
    const topics = (x: Partial<Answers>, y: Partial<Answers>) => consolidate([say("a", "md", x), say("b", "ceo", y)], emptyBrief()).conflicts.map((conflict) => conflict.topic);
    expect(topics({ judged_on: "Open regional offices" }, { judged_on: "Do not open regional offices" })).toEqual(["judged_on"]);
    expect(topics({ expected_results: [{ outcome: "Close the books", measure: "weekly sign off" }] }, { expected_results: [{ outcome: "Close the books", measure: "auditor letter" }] })).toEqual(["expected_results"]);
    expect(topics({ leadership_expectations: "Be present on the shop floor" }, { leadership_expectations: "Write everything down" })).toEqual(["leadership_expectations"]);
  });

  it("says which lines the assessment leaves out", () => {
    expect(notUsed("Close the books on time\nShould be a young person\nA good culture fit").map((line) => line.text)).toEqual(["Should be a young person", "A good culture fit"]);
  });
});

describe("applying by link", () => {
  it("puts the candidate in that job's pipeline, with the emails, and freezes the job", () => {
    const s = seeded();
    settle(s);
    confirmRole(s, JOB, setup(s).brief.version);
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
    expect(buildReport(s, application)?.parameters.D.outcomes?.map((outcome) => outcome.text)).toEqual(["Live tracking in each new region"]);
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
    expect(JSON.stringify([overall, Object.values(parameters).map(({ grade, summary, probes }) => [grade, summary, probes]), stay?.join.grade, stay?.stay.grade])).not.toMatch(/\d/);
    expect(reportText(report)).toContain("Overall analysis: High");
    const evidence = evidenceOf(s, jane(s));
    expect(evidence.said[0].text).toContain("I built the service in Python");
    expect(evidence.confirmed.map((line) => line.source)).toEqual(Array(6).fill("Juniper Sample Software"));
    expect(evidence.interpreted).toHaveLength(4);
    expect(buildReport(s, s.applications.find((item) => item.id === "app-sam-backend")!)).toBeNull();
  });

  it("needs a reason when the decision differs from the recommendation", () => {
    const s = seeded();
    expect(() => recordDecision(s, "app-jane-backend", "Hold", " ")).toThrow("Give a short reason");
    recordDecision(s, "app-jane-backend", "Proceed to next round", "");
    expect(buildReport(s, jane(s))?.decision?.choice).toBe("Proceed to next round");
  });

  it("shows the previous employer's answer, which can be given once", () => {
    const s = seeded();
    const john = s.candidates[0];
    const [first, second] = employersToAsk(s, john).map((item) => item.company);
    sendCheck(s, JOHN, first);
    expect(employersToAsk(s, john).map((item) => item.company)).toEqual([second]);
    const { token } = s.hiring.checks.at(-1)!;
    expect(renderEmail(s.emails[0]).action?.href).toBe(`/demo-sim/verify-employment/${token}`);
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
    expect(titles().sort()).toEqual(["Fleet Platform Lead", "Frontend Engineer", "Senior Backend Engineer"]);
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
      const [skills] = report.parameters.A.sub ?? [];
      const order = ["Very High", "High", "Medium", "Low"];
      expect(order.indexOf(report.parameters.A.grade)).toBeGreaterThanOrEqual(order.indexOf(skills.grade));
      if (skills.evidence?.some((skill) => skill.status === "Not shown")) {
        expect(["Medium", "Low"]).toContain(skills.grade);
        expect(["Medium", "Low"]).toContain(report.overall.phrase);
      }
    }
    const jane = buildReport(s, read.find((item) => item.id === "app-jane-backend")!)!;
    expect(jane.parameters.A.sub?.[0].evidence?.map((skill) => skill.status)).toEqual(["Demonstrated", "Demonstrated", "Demonstrated"]);
  });
});

describe("people in the workspace", () => {
  it("gives each role only its own work", () => {
    const s = seeded();
    const may = (id: string, capability: string) => {
      s.session.company = id;
      return holds(workspace(s).me, capability);
    };
    expect(may("p-hr", "invite_job_leaders")).toBe(true);
    expect(may("p-hr", "publish_job")).toBe(false);
    expect(may("p-recruiter", "publish_job")).toBe(true);
    expect(may("p-recruiter", "invite_job_leaders")).toBe(false);
    expect(may("p-interviewer", "edit_job_description")).toBe(false);
    expect(may("nobody", "edit_job_description")).toBe(false);
    s.session.company = "p-manager";
    expect(() => recordDecision(s, "app-jane-backend", "Hold", "Because")).toThrow("does not record the decision");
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

  it("lets a person invited on the Staff page join from the email, once", () => {
    const s = seeded();
    const invited = inviteStaff(s, "p-hr", { name: "N Person", email: "new.person@northwind.example", phone: "", role: "recruiter", department: null });
    const { id } = s.emails[0];
    expect(renderEmail(s.emails[0]).action?.href).toBe(`/demo-sim/company/join?invite=${id}`);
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
