// The demo's papers are complete: the right number of each kind for the
// level, every question with a key and an explanation, and nothing in the
// order or the length of the options that gives the answer away.
import { describe, expect, it } from "vitest";
import type { AnswerPayload } from "@/lib/assessment/contracts";
import { createSeed } from "@/lib/demo-sim/seed";
import { newSetup } from "@/lib/demo-sim/seed-hiring";
import { DEMO_PAPERS, credit, outcomeOf, paperFor, shareOf, type ChoiceQuestion, type PaperEntry } from "./index";
import { paperReport, readPaper, sameSkill } from "./reading";

const papers = Object.values(DEMO_PAPERS);
const choices = (questions: PaperEntry[]) => questions.filter((question): question is ChoiceQuestion => question.type !== "coding");
const best = (question: PaperEntry): AnswerPayload => {
  if (question.type === "coding") return { language: question.language, code: `${question.starter}\n${"// a worked answer\n".repeat(20)}return done;` };
  if (question.type === "mcq_multi") return { selected_option_ids: question.options.filter((option) => option.correct).map((option) => option.id) };
  return { selected_option_id: question.options.find((option) => option.correct || option.level === "strongest")!.id };
};

/** The titles below whose field has a paper of its own above the first levels. */
const SENIOR: Record<string, string> = { "Chief Technology Officer": "leadership-engineering", "Software Sales Manager": "managerial-sales" };

describe("the demo papers", () => {
  it.each([
    ["junior-frontend", { conceptual: 15, case_study: 13, coding: 2 }],
    ["junior-software", { conceptual: 15, case_study: 13, coding: 2 }],
    ["junior-mobile", { conceptual: 15, case_study: 13, coding: 2 }],
    ["junior-data", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-accounts", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-payroll", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-planning", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-recruiting", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-people-operations", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-sales", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-marketing", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-support", { conceptual: 15, case_study: 15, coding: 0 }],
    ["junior-legal", { conceptual: 15, case_study: 15, coding: 0 }],
    ["entry-operations", { conceptual: 15, case_study: 15, coding: 0 }],
    ["managerial-engineering", { conceptual: 10, case_study: 20, coding: 0 }],
    ["managerial-platform", { conceptual: 10, case_study: 20, coding: 0 }],
    ["managerial-finance", { conceptual: 10, case_study: 20, coding: 0 }],
    ["managerial-sales", { conceptual: 10, case_study: 20, coding: 0 }],
    ["managerial-customer-support", { conceptual: 10, case_study: 20, coding: 0 }],
    ["managerial-people", { conceptual: 10, case_study: 20, coding: 0 }],
    ["senior-business", { conceptual: 10, case_study: 20, coding: 0 }],
    ["leadership-engineering", { conceptual: 10, case_study: 20, coding: 0 }],
    ["leadership-finance", { conceptual: 10, case_study: 20, coding: 0 }],
  ])("%s holds the questions its level asks for", (key, wanted) => {
    const { questions } = DEMO_PAPERS[key];
    const count = (section: string) => questions.filter((question) => question.section === section).length;
    expect({ conceptual: count("conceptual"), case_study: count("case_study"), coding: count("coding") }).toEqual(wanted);
    expect(questions.map((question) => question.number)).toEqual(questions.map((_, index) => index + 1));
    expect(new Set(questions.map((question) => question.id)).size).toBe(questions.length);
  });

  it("fit every job in the seed", () => {
    const { jobs, hiring } = createSeed();
    expect(Object.fromEntries(jobs.map((job) => [job.title, [hiring.setups[job.id].grade, paperFor(job, hiring.setups[job.id].grade).key]]))).toEqual({
      "Senior Backend Engineer": ["Managerial", "managerial-engineering"],
      "Platform Engineer": ["Managerial", "managerial-platform"],
      "Site Reliability Engineer": ["Managerial", "managerial-platform"],
      "Head of Engineering": ["Leadership", "leadership-engineering"],
      "Fleet Platform Lead": ["Leadership", "managerial-engineering"],
      "Frontend Engineer": ["Junior", "junior-frontend"],
      "QA Engineer": ["Junior", "junior-software"],
      "Mobile Engineer": ["Junior", "junior-mobile"],
      "Data Analyst": ["Junior", "junior-data"],
      "Graduate Trainee, Operations": ["Entry Level", "entry-operations"],
      "Operations Planner": ["Junior", "junior-planning"],
      "Accounts Executive": ["Entry Level", "junior-accounts"],
      "Accounts Assistant": ["Junior", "junior-accounts"],
      "Payroll Specialist": ["Junior", "junior-payroll"],
      "Payroll Executive": ["Junior", "junior-payroll"],
      "Talent Partner": ["Junior", "junior-recruiting"],
      Recruiter: ["Junior", "junior-recruiting"],
      "People Operations Executive": ["Junior", "junior-people-operations"],
      "Enterprise Sales Manager": ["Managerial", "managerial-sales"],
      "Customer Support Lead": ["Managerial", "managerial-customer-support"],
      "Finance Controller": ["Managerial", "managerial-finance"],
      "HR Business Partner": ["Managerial", "managerial-people"],
      "Chief Financial Officer": ["CXO", "leadership-finance"],
    });
  });

  it("ask about every requirement of every job, and about each must-have in a case or a coding question", () => {
    const { jobs, hiring } = createSeed();
    const missing = jobs.flatMap((job) => {
      const { grade, skills } = hiring.setups[job.id];
      const { questions } = paperFor(job, grade);
      const about = (name: string) => questions.filter((question) => sameSkill(question.skill, name));
      return [
        ...[...skills.must, ...skills.nice, ...skills.behavioural].filter((name) => !about(name).length).map((name) => `${job.title}: no question on ${name}`),
        ...skills.must.filter((name) => about(name).every((question) => question.section === "conceptual")).map((name) => `${job.title}: no case on ${name}`),
      ];
    });
    expect(missing).toEqual([]);
  });

  it.each([
    ["Python Developer", "Engineering", true],
    ["Team Lead", "Engineering", true],
    ["Chief Technology Officer", "Leadership", true],
    ["Marketing Manager", "Engineering", false],
    ["Software Sales Manager", "Sales", false],
    ["Civil Engineer", "Engineering", false],
    ["Store Manager", "Planning", false],
    ["Business Analyst", "Engineering", false],
  ])("a visitor's %s in %s gets the paper of its level and field", (title, department, computing) => {
    for (const level of ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"]) {
      const { key, questions } = paperFor({ title, department }, level);
      const junior = level === "Entry Level" || level === "Junior";
      expect(questions.some((question) => question.type === "coding"), key).toBe(computing && junior);
      expect(questions.filter((question) => question.section === "conceptual"), key).toHaveLength(junior ? 15 : 10);
      if (!junior) expect(key).toBe(SENIOR[title] ?? (computing ? "managerial-engineering" : "senior-business"));
    }
  });

  it.each([
    ["Financial Analyst", "Finance", "junior-accounts"],
    ["HR Executive", "Administration", "junior-recruiting"],
    ["Payroll Accountant", "Finance", "junior-payroll"],
    ["Executive", "Finance", "junior-accounts"],
    ["Demand Planner", "Supply", "junior-planning"],
    ["Business Analyst", "Planning", "junior-data"],
    ["Account Executive", "Sales", "junior-sales"],
    ["Business Development Associate", "Growth", "junior-sales"],
    ["Sales Support Executive", "Sales", "junior-sales"],
    ["Digital Marketing Executive", "Marketing", "junior-marketing"],
    ["Customer Executive", "Operations", "junior-support"],
    ["Customer Support Executive", "Customer care", "junior-support"],
    ["Legal Associate", "Legal", "junior-legal"],
    ["Contracts Executive", "Administration", "junior-legal"],
    ["Office Assistant", "Administration", "entry-operations"],
  ])("a junior %s in %s gets %s", (title, department, key) => expect(paperFor({ title, department }, "Junior").key).toBe(key));

  it.each([
    ["Finance Manager", "Finance", "Managerial", "managerial-finance"],
    ["Finance Director", "Finance", "Leadership", "leadership-finance"],
    ["CFO", "Management", "Managerial", "leadership-finance"],
    ["Team Lead", "Customer care", "Managerial", "managerial-customer-support"],
    ["HR Head", "Administration", "Leadership", "managerial-people"],
    ["Cloud Engineer", "Technology", "Managerial", "managerial-platform"],
    ["Platform Lead", "Technology", "Managerial", "managerial-engineering"],
    ["Engineering Director", "Engineering", "CXO", "leadership-engineering"],
    ["Business Analyst", "Finance", "Managerial", "managerial-finance"],
    ["Legal Head", "Legal", "Leadership", "senior-business"],
  ])("a %s in %s at the level %s gets %s", (title, department, level, key) => expect(paperFor({ title, department }, level).key).toBe(key));

  it.each([
    ["Android Developer", "Engineering", "junior-mobile"],
    ["Onboarding Executive", "People", "junior-people-operations"],
    ["Finance", "Finance", "junior-accounts"],
  ])("a junior %s in %s gets %s too", (title, department, key) => expect(paperFor({ title, department }, "Junior").key).toBe(key));

  it.each([
    ["Finance", "junior-accounts"],
    ["People", "junior-recruiting"],
    ["Planning", "junior-planning"],
    ["Sales", "junior-sales"],
    ["Marketing", "junior-marketing"],
    ["Customer care", "junior-support"],
    ["Legal", "junior-legal"],
  ])("a first job in %s is never asked about operations, whatever its title", (department, key) => {
    for (const title of ["Executive", "Associate", "Office Assistant", "Coordinator", "Trainee"]) {
      for (const level of ["Entry Level", "Junior"]) expect(paperFor({ title, department }, level).key, title).toBe(key);
    }
  });

  it("wait in the demo candidates' open invitations for eleven kinds of job, one of them without projects", () => {
    const { jobs, hiring, applications, personas, candidates } = createSeed();
    const people = personas.filter((persona) => persona.portal === "candidate").map((persona) => persona.id);
    const open = applications.filter((item) => people.includes(item.candidateId) && item.assessment.status === "invited");
    const keys = open.map((item) => paperFor(jobs.find((job) => job.id === item.jobId)!, hiring.setups[item.jobId].grade).key);
    expect([...new Set(keys)].sort()).toEqual([
      "entry-operations", "junior-accounts", "junior-data", "junior-frontend", "junior-payroll", "junior-planning", "junior-recruiting", "junior-software", "leadership-finance", "managerial-engineering", "managerial-finance",
    ]);
    const projects = open.map((item) => candidates.find((one) => one.id === item.candidateId)!.profile.projects.length);
    expect(Math.min(...projects)).toBe(0);
    expect(Math.max(...projects)).toBeGreaterThan(0);
  });

  it("give every choice question four options, one key and a reason for each", () => {
    for (const question of papers.flatMap((paper) => choices(paper.questions))) {
      expect(question.options.map((option) => option.id), question.id).toEqual(["a", "b", "c", "d"]);
      expect(new Set(question.options.map((option) => option.text)).size, question.id).toBe(4);
      for (const option of question.options) expect(Math.min(option.did.length, option.so.length), question.id).toBeGreaterThan(10);
      expect(question.explanation.length, question.id).toBeGreaterThan(40);
      expect(question.code?.text.length ?? 0, question.id).toBeLessThanOrEqual(2000);
      if (question.type === "case_single") {
        const levels = question.options.map((option) => option.level);
        expect(levels.filter((level) => level === "strongest"), question.id).toHaveLength(1);
        expect(new Set(levels).size, question.id).toBeGreaterThanOrEqual(3);
        expect(question.caseId, question.id).not.toBeNull();
      } else {
        const right = question.options.filter((option) => option.correct).length;
        expect(question.type === "mcq_single" ? right === 1 : right > 1 && right < 4, question.id).toBe(true);
      }
    }
  });

  it("do not give the answer away by its place or its length", () => {
    for (const paper of papers) {
      const single = choices(paper.questions).filter((question) => question.type !== "mcq_multi");
      const places = single.map((question) => question.options.findIndex((option) => option.correct || option.level === "strongest"));
      for (const place of [0, 1, 2, 3]) {
        const share = places.filter((item) => item === place).length / places.length;
        expect(share, `${paper.key} place ${place}`).toBeGreaterThan(0.08);
        expect(share, `${paper.key} place ${place}`).toBeLessThan(0.45);
      }
      const longest = single.filter((question) => {
        const lengths = question.options.map((option) => option.text.length);
        const key = question.options.find((option) => option.correct || option.level === "strongest")!;
        return key.text.length === Math.max(...lengths);
      });
      expect(longest.length / single.length, `${paper.key}: ${longest.map((question) => question.number).join(", ")}`).toBeLessThanOrEqual(0.5);
    }
  });

  it("keep linked parts together, in order", () => {
    for (const { questions, cases } of papers) {
      for (const group of cases) {
        const parts = questions.filter((question) => question.caseId === group.id);
        expect(parts.map((part) => part.casePart)).toEqual(Array.from({ length: group.parts }, (_, index) => index + 1));
        expect(parts.at(-1)!.number - parts[0].number).toBe(group.parts - 1);
      }
      expect(cases.some((group) => group.parts > 1) && cases.some((group) => group.parts === 1)).toBe(true);
    }
  });

  it("ask a department's own questions, with the four levels behind every case", () => {
    const own = ["junior-accounts", "junior-payroll", "junior-planning", "junior-recruiting", "junior-sales", "junior-marketing", "junior-support", "junior-legal"].map((key) => DEMO_PAPERS[key]);
    const reasons = own.flatMap((paper) => paper.questions.map((question) => question.explanation));
    // The people operations paper takes some of them on purpose.
    const elsewhere = papers.filter((paper) => !own.includes(paper) && paper.key !== "junior-people-operations").flatMap((paper) => paper.questions.map((question) => question.explanation));
    expect(new Set(reasons).size).toBe(reasons.length);
    expect(reasons.filter((reason) => elsewhere.includes(reason))).toEqual([]);
    for (const question of own.flatMap((paper) => choices(paper.questions)).filter((item) => item.type === "case_single")) {
      expect(new Set(question.options.map((option) => option.level)).size, question.id).toBe(4);
    }
  });

  it("are written without an em dash", () => {
    expect(JSON.stringify(papers)).not.toMatch(/\u2014/);
  });
});

describe("what an answer earns", () => {
  const { questions } = DEMO_PAPERS["junior-frontend"];
  const multi = choices(questions).find((question) => question.type === "mcq_multi")!;
  const ids = (correct: boolean) => multi.options.filter((option) => option.correct === correct).map((option) => option.id);

  it("takes wrong ticks off right ones and gives nothing for ticking everything", () => {
    expect(credit(multi, { selected_option_ids: ids(true) })).toBe(1);
    expect(credit(multi, { selected_option_ids: ids(true).slice(0, 1) })).toBe(0.5);
    expect(credit(multi, { selected_option_ids: [ids(true)[0], ids(false)[0]] })).toBe(0);
    expect(credit(multi, { selected_option_ids: ["a", "b", "c", "d"] })).toBe(0);
    expect(outcomeOf(multi, { selected_option_ids: ids(true).slice(0, 1) })).toBe("Partly correct");
  });

  it("counts a coding question as five multiple choice questions", () => {
    const code = questions.find((question) => question.type === "coding")!;
    const five = choices(questions).filter((question) => question.type === "mcq_single").slice(0, 5);
    expect(five).toHaveLength(5);
    expect(shareOf([code, ...five], { [code.id]: best(code) })).toBe(credit(code, best(code)) / 2);
    expect(shareOf([code, ...five], Object.fromEntries(five.map((question) => [question.id, best(question)])))).toBe(0.5);
  });

  it("gives nothing for an answer left open or for the starter code", () => {
    const code = questions.find((question) => question.type === "coding")!;
    expect(credit(code, { language: "typescript", code: (code as { starter: string }).starter })).toBe(0);
    expect(outcomeOf(code, null)).toBe("Not answered");
  });

  it("grades a strong paper above an empty one, in words only", () => {
    // Without a skill of its own, a job is graded from the working areas alone.
    const setup = { ...newSetup(), skills: { must: [], nice: [], behavioural: [] } };
    for (const paper of papers) {
      const strong = paperReport(readPaper(paper, Object.fromEntries(paper.questions.map((question) => [question.id, best(question)])), setup));
      const empty = paperReport(readPaper(paper, {}, setup));
      expect(strong.overall).toBe("Very High");
      expect(empty.overall).toBe("Low");
      expect(JSON.stringify([strong, empty])).not.toMatch(/\d/);
    }
  });
});
