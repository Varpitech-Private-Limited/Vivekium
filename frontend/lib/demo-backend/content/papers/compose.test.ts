// @vitest-environment jsdom
// What one person is asked: the counts of the product's blueprint, nothing
// twice in any two papers, every requirement and outcome of the job, facts
// from the person and the company, and the job's own words in a field that has
// no questions of its own.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { createSeed } from "@/lib/demo-sim/seed";
import { newSetup, type JobSetup } from "@/lib/demo-sim/seed-hiring";
import type { Application, DemoState } from "@/lib/demo-sim/types";
import { askedBefore, writePaper } from "../../handlers/candidate-paper";
import { runtimeOf } from "../../handlers/candidate-assessment";
import { projectsOf } from "../../project-reading";
import { AREAS, OUTCOME_SKILLS, type Area } from "./areas";
import { factsFor, paperFor, paperTexts, shapeOf, type ChoiceQuestion, type DemoPaper } from "./index";
import { EARLY_LIBRARY } from "./library-early";
import { SENIOR_LIBRARY } from "./library-senior";
import { areasOf } from "./reading";
import { SAME_QUESTION, sameQuestion, sameSkill, STOP } from "./same";

const source = (file: string) => readFileSync(resolve(process.cwd(), "../backend/app/services/assessment_paper", file), "utf-8").replace(/\r\n/g, "\n");
const LEVELS = ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"];
const seed = createSeed();

const count = (paper: DemoPaper, type: string) => paper.questions.filter((question) => question.type === type).length;
const singles = (paper: DemoPaper) => paper.questions.filter((question): question is ChoiceQuestion => question.type === "mcq_single" || question.type === "case_single");
const isBest = (option: ChoiceQuestion["options"][number]) => Boolean(option.correct || option.level === "strongest");
/** This person's application for the job, or a new one. */
function apply(state: DemoState, candidateId: string, jobId: string): Application {
  const held = state.applications.find((item) => item.candidateId === candidateId && item.jobId === jobId);
  if (held) return held;
  const made = { ...structuredClone(state.applications[0]), id: `made-${candidateId}-${jobId}`, candidateId, jobId, assessment: { status: "invited" } } as Application;
  state.applications.push(made);
  return made;
}
const keep = (application: Application, paper: DemoPaper) => void (runtimeOf(application).paper = { paper } as never);
const twice = (paper: DemoPaper, seen: string[]) => paperTexts(paper).filter((text) => seen.some((other) => sameQuestion(text, other)));

/** The counts in the server's own source, for a level and a kind of job. */
function blueprint(level: string, it: boolean) {
  const text = source("blueprint.py");
  const blocks = [...text.slice(text.indexOf("def blueprint_for")).matchAll(/return Blueprint\(([\s\S]*?)\n {8}\)|return Blueprint\(([\s\S]*?)\n {4}\)/g)].map(([block]) => block);
  expect(blocks).toHaveLength(3);
  const early = /EARLY_LEVELS = frozenset\(\{(.*)\}\)/.exec(text)![1].includes(`"${level}"`);
  const block = blocks[early ? (it ? 1 : 2) : 0];
  const number = (name: string) => Number(new RegExp(`\\b${name}=(\\d+)`).exec(block)![1]);
  return { conceptual: number("conceptual"), cases: number("case_study"), coding: number("coding"), multi: number("multiple_correct"), reading: number("code_reading") };
}

describe("the counts", () => {
  it.each(LEVELS.flatMap((level) => [true, false].map((it) => [level, it] as const)))("of a %s paper, IT %s, are the server's", (level, isIt) => {
    const wanted = blueprint(level, isIt);
    const { single, reading, multi, cases, coding } = shapeOf(level, isIt);
    expect({ conceptual: single + reading + multi, cases, coding, multi, reading }).toEqual(wanted);
  });

  it.each(seed.jobs.map((job) => [job.title, job] as const))("hold in the paper of a %s", (_, job) => {
    const { grade } = seed.hiring.setups[job.id];
    const wanted = blueprint(grade, ["Frontend Engineer", "QA Engineer", "Mobile Engineer", "Data Analyst"].includes(job.title));
    const state = createSeed();
    const paper = writePaper(state, apply(state, "cand-john", job.id))!;
    expect(paper.questions.map(({ number }) => number)).toEqual(Array.from({ length: 30 }, (__, index) => index + 1));
    expect(new Set(paper.questions.map(({ id }) => id)).size).toBe(30);
    expect({
      conceptual: paper.questions.filter(({ section }) => section === "conceptual").length,
      cases: count(paper, "case_single"),
      coding: count(paper, "coding"),
      multi: count(paper, "mcq_multi"),
      reading: paper.questions.filter((question) => question.type !== "coding" && question.code).length,
    }).toEqual(wanted);
    for (const group of paper.cases) {
      const parts = paper.questions.filter(({ caseId }) => caseId === group.id);
      expect(parts.map(({ casePart }) => casePart)).toEqual(Array.from({ length: group.parts }, (__, index) => index + 1));
      expect(parts.at(-1)!.number - parts[0].number).toBe(group.parts - 1);
    }
    expect(paper.cases.some(({ parts }) => parts > 1) && paper.cases.some(({ parts }) => parts === 1)).toBe(true);
  });
});

describe("nothing is asked twice", () => {
  it("by the server's own measure", () => {
    const verify = source("verify.py");
    expect(Number(/^SAME_QUESTION = ([\d.]+)/m.exec(verify)![1])).toBe(SAME_QUESTION);
    const words = [.../_STOP = frozenset\(([\s\S]*?)\.split\(\)/.exec(verify)![1].matchAll(/"([^"]*)"/g)].map(([, part]) => part).join("");
    expect([...STOP].sort()).toEqual([...new Set(words.trim().split(/\s+/))].sort());
    expect(sameQuestion("Which depot is late today?", "Which depot was late today?")).toBe(true);
    expect(sameQuestion("Which depot is late today?", "Who approves a payment to a supplier?")).toBe(false);
  });

  it("to anybody, in the papers of all their applications and one more for any other job", () => {
    const found: string[] = [];
    for (const { id } of seed.candidates) {
      const state = createSeed();
      const own = state.applications.filter(({ candidateId }) => candidateId === id);
      const check = (application: Application) => {
        const paper = writePaper(state, application)!;
        const again = twice(paper, askedBefore(state, application));
        if (again.length) found.push(`${id} ${application.jobId}: ${again[0].slice(0, 80)}`);
        const texts = paperTexts(paper);
        texts.forEach((text, index) => texts.slice(index + 1).some((other) => sameQuestion(text, other)) && found.push(`${id} ${application.jobId}, inside: ${text.slice(0, 80)}`));
        return paper;
      };
      for (const application of own) keep(application, check(application));
      for (const job of state.jobs) if (!own.some(({ jobId }) => jobId === job.id)) check(apply(state, id, job.id));
    }
    expect(found).toEqual([]);
  }, 120_000);

  it("in any pair of jobs", () => {
    const found: string[] = [];
    const state = createSeed();
    state.applications = state.applications.slice(0, 1);
    for (const first of state.jobs) {
      const sat = apply(state, "cand-john", first.id);
      keep(sat, writePaper(state, sat)!);
      for (const second of state.jobs) {
        if (second === first) continue;
        const next = apply(state, "cand-john", second.id);
        if (askedBefore(state, next).length < 30) throw new Error("The first paper was not counted.");
        if (twice(writePaper(state, next)!, askedBefore(state, next)).length) found.push(`${first.title}, then ${second.title}`);
      }
      runtimeOf(sat).paper = undefined;
    }
    expect(found).toEqual([]);
  }, 120_000);

  it("after a finished paper of the sample either", () => {
    const state = createSeed();
    const john = state.applications.find(({ id }) => id === "app-john-backend")!;
    expect(askedBefore(state, john).length).toBeGreaterThan(20);
  });
});

describe("what a paper is about", () => {
  it("is every requirement and outcome of the job, and each must-have in a case or a coding question", () => {
    const state = createSeed();
    const missing = state.jobs.flatMap((job) => {
      const { skills, analysis } = state.hiring.setups[job.id];
      const { questions } = writePaper(state, apply(state, "cand-john", job.id))!;
      const about = (name: string) => questions.filter((question) => sameSkill(question.skill, name));
      return [
        ...[...skills.must, ...skills.nice, ...skills.behavioural].filter((name) => !about(name).length).map((name) => `${job.title}: no question on ${name}`),
        ...skills.must.filter((name) => about(name).every(({ section }) => section === "conceptual")).map((name) => `${job.title}: no case on ${name}`),
        ...analysis.outcomes.filter((text) => text.trim() && !questions.some(({ skill }) => OUTCOME_SKILLS[text]?.includes(skill))).map((text) => `${job.title}: nothing on "${text}"`),
      ];
    });
    expect(missing).toEqual([]);
  });

  it("bears on every part of the report", () => {
    const state = createSeed();
    for (const job of state.jobs) {
      const { questions } = writePaper(state, apply(state, "cand-john", job.id))!;
      for (const [parameter, areas] of Object.entries(AREAS)) expect(questions.some((question) => areasOf(question)?.some((area) => (areas as readonly Area[]).includes(area))), `${job.title}, ${parameter}`).toBe(true);
    }
  });

  it("is in part this person and this company, and never the name of a project, an employer or somebody's pay", () => {
    const state = createSeed();
    for (const application of state.applications) {
      const facts = factsFor(state, application);
      const paper = writePaper(state, application)!;
      const situations = paper.cases.map(({ situation }) => situation);
      const used = Object.values(facts).filter((lines) => lines.some((line) => situations.some((text) => text.includes(`"${line}"`) || new RegExp(`with ${line.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(text))));
      const given = Object.values(facts).filter((lines) => lines.length);
      expect(used.length, application.id).toBe(given.length);
      const person = state.candidates.find(({ id }) => id === application.candidateId)!;
      const asked = paperTexts(paper).join("\n").toLowerCase();
      for (const name of [...projectsOf(person).map((row) => row.name), ...person.profile.experience.map(({ company }) => company)].filter(Boolean)) expect(asked, `${application.id}: ${name}`).not.toContain(name.toLowerCase());
    }
  });

  it("takes no line about pay from the leaders", () => {
    const state = createSeed();
    const john = state.applications.find(({ id }) => id === "app-john-backend")!;
    state.leadership[0].goals = "Pay new engineers a salary of 24 lakh rupees.\nAnswer every customer the same day.";
    expect(factsFor(state, john).goal).toContain("Answer every customer the same day.");
    expect(JSON.stringify(factsFor(state, john))).not.toContain("24 lakh");
  });

  it("is a welder's own work, though the demo has no questions about welding", () => {
    const setup: JobSetup = { ...newSetup(), grade: "Junior", skills: { must: ["Welding", "Reading drawings"], nice: ["Forklift licence"], behavioural: ["Care for others"] } };
    const facts = { background: [], project: [], duty: ["Weld the frames of delivery cages."], goal: ["Every weld passes the first inspection."] };
    const job = { id: "job-weld", title: "Welder", department: "Workshop" };
    const paper = paperFor({ job, setup, facts, seen: [], person: "somebody" });
    const required = Object.values(setup.skills).flat();
    expect(paper.questions.filter(({ skill }) => !required.includes(skill))).toEqual([]);
    expect(paper.questions.every((question) => question.areas?.length)).toBe(true);
    expect(JSON.stringify(paper)).toContain("Weld the frames of delivery cages.");
    expect(JSON.stringify(paper)).toContain("As Welder ");
    expect(JSON.stringify(paper)).not.toMatch(/\{(skill|title|fact)\}|depot/);
    const senior = paperFor({ job, setup: { ...setup, grade: "Managerial" }, facts, seen: [], person: "somebody" });
    expect(senior.questions.filter(({ skill }) => !required.includes(skill))).toEqual([]);
  });

  it("puts any words of a job into a question as they are", () => {
    const setup: JobSetup = { ...newSetup(), grade: "Junior", skills: { must: ["\"Quoted\" $& \\ skill"], nice: [], behavioural: [] } };
    const paper = paperFor({ job: { id: "x", title: "Glazier", department: "Workshop" }, setup, facts: { background: [], project: [], duty: [], goal: [] }, seen: [], person: "p" });
    expect(paper.questions.every(({ skill }) => skill === "\"Quoted\" $& \\ skill")).toBe(true);
  });
});

describe("how the options are written", () => {
  it("never tells the answer by its place or its length", () => {
    const verify = source("verify.py");
    const [standsOut, share] = ["STANDS_OUT", "LONGEST_KEY_SHARE"].map((name) => Number(new RegExp(`^${name} = ([\\d.]+)`, "m").exec(verify)![1]));
    const state = createSeed();
    for (const job of state.jobs) {
      const paper = writePaper(state, apply(state, "cand-john", job.id))!;
      for (const type of ["mcq_single", "case_single"]) {
        const of = singles(paper).filter((question) => question.type === type);
        for (const place of [0, 1, 2, 3]) expect(of.filter(({ options }) => isBest(options[place])).length, `${job.title}, ${type}, ${place}`).toBeLessThanOrEqual(Math.ceil(of.length / 4));
      }
      for (const { options } of singles(paper)) expect(options.map(({ id }) => id)).toEqual(["a", "b", "c", "d"]);
      const longest = singles(paper).filter(({ options }) => options.find(isBest)!.text.length > standsOut + Math.max(...options.filter((option) => !isBest(option)).map(({ text }) => text.length)));
      expect(longest.length / singles(paper).length, job.title).toBeLessThanOrEqual(share);
    }
  });

  it.each([["early", EARLY_LIBRARY], ["senior", SENIOR_LIBRARY]] as const)("keeps to the four levels and to notes a report can quote: %s", (_, library) => {
    const units = [...library.singles, ...library.multis, ...library.cases, ...Object.values(library.personal).flat()];
    const questions = units.flatMap((unit) => unit.questions).filter((question) => question.type !== "coding");
    for (const { type, options, explanation, prompt } of questions) {
      if (type === "case_single") expect(new Set(options.map(({ level }) => level)).size, prompt).toBe(4);
      else expect(options.filter(({ correct }) => correct).length, prompt).toBe(type === "mcq_multi" ? 2 : 1);
      expect(new Set(options.map(({ text }) => text)).size).toBe(4);
      expect(explanation.length, prompt).toBeGreaterThan(40);
    }
    const said = questions.flatMap(({ options }) => options.map(({ so }) => so));
    expect(new Set(said).size).toBe(said.length);
    expect(JSON.stringify(questions.map(({ options, when }) => [when, options.map(({ did, so }) => [did, so])]))).not.toMatch(/\d|\{title\}|\{fact\}/);
    for (const unit of Object.values(library.personal).flat()) expect(unit.situation!.situation).toContain("{fact}");
  });
});
