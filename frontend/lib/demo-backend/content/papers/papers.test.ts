// The demo's written papers, from which every paper takes its questions: each
// field has its own, every question has a key and an explanation, and nothing
// in the order or the length of the options gives the answer away. What one
// person is asked is in compose.test.ts.
import { describe, expect, it } from "vitest";
import type { AnswerPayload } from "@/lib/assessment/contracts";
import { createSeed } from "@/lib/demo-sim/seed";
import { newSetup, type JobSetup } from "@/lib/demo-sim/seed-hiring";
import { DEMO_PAPERS, credit, outcomeOf, poolsFor, shareOf, type ChoiceQuestion, type PaperEntry } from "./index";
import { modelAnswer } from "./model-answers";
import { paperReport, readPaper } from "./reading";

const papers = Object.values(DEMO_PAPERS);
const choices = (questions: PaperEntry[]) => questions.filter((question): question is ChoiceQuestion => question.type !== "coding");
const best = (question: PaperEntry): AnswerPayload => {
  if (question.type === "coding") return modelAnswer(question);
  if (question.type === "mcq_multi") return { selected_option_ids: question.options.filter((option) => option.correct).map((option) => option.id) };
  return { selected_option_id: question.options.find((option) => option.correct || option.level === "strongest")!.id };
};

/** The pool a job's questions come from first. */
const poolOf = (title: string, department: string, grade: string) =>
  poolsFor({ id: "job", title, department }, { grade: grade as JobSetup["grade"], skills: { must: [], nice: [], behavioural: [] } }).own?.key ?? null;

describe("the demo papers", () => {
  it("fit every job in the seed", () => {
    const { jobs, hiring } = createSeed();
    expect(Object.fromEntries(jobs.map((job) => [job.title, [hiring.setups[job.id].grade, poolsFor(job, hiring.setups[job.id]).own?.key]]))).toEqual({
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
      // The other industries. A field with no paper of its own is asked about its own words.
      "Manager, Production": ["Managerial", undefined],
      "Quality Assurance Executive": ["Junior", undefined],
      "Supply Chain Manager": ["Managerial", undefined],
      "Plant Head": ["Leadership", "senior-business"],
      "Mechanical Maintenance Engineer": ["Junior", undefined],
      "EHS Manager": ["Managerial", undefined],
      "Branch Manager": ["Managerial", undefined],
      "Credit Analyst": ["Junior", "junior-data"],
      "Compliance Officer": ["Managerial", undefined],
      "Regulatory Affairs Manager": ["Managerial", undefined],
      "Medical Representative": ["Junior", "junior-sales"],
      "Quality Control Chemist": ["Junior", undefined],
      "Store Manager": ["Managerial", undefined],
      "Category Manager, Apparel": ["Managerial", undefined],
      "Site Engineer, Civil": ["Junior", undefined],
      "Project Manager, Highways": ["Managerial", undefined],
      "Front Office Manager": ["Managerial", "senior-business"],
      "Sous Chef": ["Junior", undefined],
      "Academic Coordinator": ["Junior", undefined],
      "School Principal": ["Leadership", undefined],
    });
  });

  it.each([
    ["Python Developer", "Engineering", "junior-software", "managerial-engineering"],
    ["Data Engineer", "Engineering", "junior-data", "managerial-engineering"],
    ["Team Lead", "Engineering", null, "managerial-engineering"],
    ["Chief Technology Officer", "Leadership", null, "leadership-engineering"],
    ["Marketing Manager", "Engineering", "junior-marketing", null],
    ["Software Sales Manager", "Sales", "junior-sales", "managerial-sales"],
    ["Civil Engineer", "Engineering", null, null],
    ["Staff Nurse", "Wards", null, null],
    ["Operations Manager", "Operations", "entry-operations", "senior-business"],
  ])("a visitor's %s in %s takes its questions from the papers of its own field, or from none", (title, department, early, senior) => {
    for (const level of ["Entry Level", "Junior"]) expect(poolOf(title, department, level), level).toBe(early);
    for (const level of ["Managerial", "Leadership", "CXO"]) expect(poolOf(title, department, level), level).toBe(senior);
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
  ])("a junior %s in %s gets %s", (title, department, key) => expect(poolOf(title, department, "Junior")).toBe(key));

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
    ["Legal Head", "Legal", "Leadership", null],
  ])("a %s in %s at the level %s gets %s", (title, department, level, key) => expect(poolOf(title, department, level)).toBe(key));

  it.each([
    ["Android Developer", "Engineering", "junior-mobile"],
    ["Onboarding Executive", "People", "junior-people-operations"],
    ["Finance", "Finance", "junior-accounts"],
  ])("a junior %s in %s gets %s too", (title, department, key) => expect(poolOf(title, department, "Junior")).toBe(key));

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
      for (const level of ["Entry Level", "Junior"]) expect(poolOf(title, department, level), title).toBe(key);
    }
  });

  it("wait in the demo candidates' open invitations for eleven kinds of job, one of them without projects", () => {
    const { jobs, hiring, applications, personas, candidates } = createSeed();
    const people = personas.filter((persona) => persona.portal === "candidate").map((persona) => persona.id);
    const open = applications.filter((item) => people.includes(item.candidateId) && item.assessment.status === "invited");
    const keys = open.map((item) => poolsFor(jobs.find((job) => job.id === item.jobId)!, hiring.setups[item.jobId]).own?.key);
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
    expect(shareOf([code, ...five], { [code.id]: best(code) })).toBe(credit(code, best(code))! / 2);
    expect(shareOf([code, ...five], Object.fromEntries(five.map((question) => [question.id, best(question)])))).toBe(0.5);
  });

  it("gives nothing for an answer left open", () => {
    const code = questions.find((question) => question.type === "coding")!;
    expect(credit(code, null)).toBe(0);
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
