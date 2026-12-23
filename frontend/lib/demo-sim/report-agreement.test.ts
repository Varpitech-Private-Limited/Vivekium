// @vitest-environment jsdom
// No report of the demo contradicts itself: a named skill has one grade, a
// part is graded only from questions that are about it, and the overall lists
// say what the sections say. Over every written report, and over the paper of
// every sample candidate who can sit one, answered well, badly and in between.
import { describe, expect, it } from "vitest";

import type { AnswerPayload } from "@/lib/assessment/contracts";
import { DEMO_PAPERS, poolsFor, type DemoPaper, type PaperEntry } from "@/lib/demo-backend/content/papers";
import { AREAS, OUTCOME_SKILLS, SKILL_AREAS, type Area } from "@/lib/demo-backend/content/papers/areas";
import { modelAnswer } from "@/lib/demo-backend/content/papers/model-answers";
import { areasOf, paperReport, readPaper } from "@/lib/demo-backend/content/papers/reading";
import { sameSkill } from "@/lib/demo-backend/content/papers/same";
import { PAPERS } from "@/lib/demo-backend/content/question-sets";
import { DOSSIERS } from "@/lib/demo-backend/content/reports";
import { runtimeOf } from "@/lib/demo-backend/handlers/candidate-assessment";
import { writePaper } from "@/lib/demo-backend/handlers/candidate-paper";
import type { Line, VHintReport } from "@/lib/vhint-report";
import { finishAssessment } from "./actions";
import { buildReport } from "./hiring-report";
import { createSeed } from "./seed";

const seed = createSeed();
/** The nth option as it was written: the best first, the worst last. Every seventh question is left open. */
const STYLES: Record<string, (question: PaperEntry, index: number) => number | null> = {
  best: () => 0,
  mixed: (_, index) => (index % 7 === 6 ? null : index % 4),
  worst: () => 3,
  blank: () => null,
};
const RANKED = ["strongest", "acceptable", "weak", "harmful"];

function answer(question: PaperEntry, place: number | null): AnswerPayload | null {
  if (place === null) return null;
  if (question.type === "coding") return place > 1 ? null : modelAnswer(question);
  const ranked = [...question.options].sort((a, b) => (question.type === "case_single" ? RANKED.indexOf(a.level!) - RANKED.indexOf(b.level!) : Number(b.correct) - Number(a.correct)));
  if (question.type !== "mcq_multi") return { selected_option_id: ranked[place].id };
  return { selected_option_ids: ranked.filter((option) => option.correct === place < 2).map((option) => option.id) };
}

function sit(id: string, style: string): { report: VHintReport; paper: DemoPaper } {
  const state = createSeed();
  const application = state.applications.find((item) => item.id === id)!;
  const setup = state.hiring.setups[application.jobId];
  const paper = writePaper(state, application)!;
  const answers = Object.fromEntries(paper.questions.map((question, index) => [question.id, answer(question, STYLES[style](question, index))]));
  const at = new Date().toISOString();
  Object.assign(runtimeOf(application), { sessionId: "sess", paper: { paper, readyAt: at, startedAt: at, deadlineAt: at, finishedAt: at, submitReason: "candidate", answers, submitted: [], reached: 0, pending: null } });
  finishAssessment(state, id, paperReport(readPaper(paper, answers, setup)));
  return { report: buildReport(state, application)!, paper };
}

const sat = seed.applications.filter((item) => item.assessment.status === "invited").flatMap(({ id, jobId }) => Object.keys(STYLES).map((style) => ({ id, style, jobId })));
const written = Object.keys(DOSSIERS).map((id) => ({ id, jobId: seed.applications.find((item) => item.id === id)!.jobId }));
const every = [...written.map((item) => ({ ...item, style: "written" })), ...sat];
const open = (id: string, style: string) => (style === "written" ? buildReport(seed, seed.applications.find((item) => item.id === id)!)! : sit(id, style).report);

const linesOf = ({ parameters }: VHintReport) => parameters.flatMap((part) => part.groups.flatMap((group) => group.lines.map((line) => ({ where: `${part.label}, ${group.label}, ${line.name}`, line }))));
const observed = (line: Line) => line.evidence.filter((row) => row.status === "Observed in assessment").length;

describe("every report of the demo", () => {
  it("covers the written ones and every candidate who can sit a paper", () => {
    expect(written).toHaveLength(19);
    expect(new Set(sat.map(({ id }) => id))).toContain("app-john-backend");
    expect(new Set(sat.map(({ id }) => id))).toContain("app-devika-cfo");
  });

  it.each(every)("$id, $style: a named skill has one grade, wherever it is named", ({ id, style }) => {
    const grades = new Map<string, string>();
    for (const { where, line } of linesOf(open(id, style))) {
      expect(line.grade, where).toBe(grades.get(line.name) ?? line.grade);
      grades.set(line.name, line.grade);
    }
  });

  it.each(every)("$id, $style: nothing carries a grade that no question stands behind", ({ id, style }) => {
    const report = open(id, style);
    for (const part of report.parameters) {
      for (const group of part.groups) {
        const graded = group.lines.filter((line) => line.grade !== "Not assessed");
        expect(group.grade === "Not assessed", `${part.label}, ${group.label}`).toBe(graded.length === 0);
        // The outcomes of a written report are read by its author.
        if (style === "written" && group.key === "expected_outcomes") continue;
        for (const line of group.lines) {
          expect(observed(line) > 0, `${group.label}, ${line.name}`).toBe(line.grade !== "Not assessed");
          if (line.grade === "Not assessed") expect(line.finding).toMatch(/^Insufficient evidence\. The assessment had no question on this/);
        }
        if (!graded.length && group.key !== "expected_outcomes" && part.key !== "job_requirements") expect(part.coverage).toContain(group.label.toLowerCase());
      }
      if (part.groups.some((group) => group.grade === "Not assessed" || group.lines.some((line) => line.grade === "Not assessed"))) expect(part.confidence).not.toBe("Strong evidence");
    }
    const needed = report.parameters[0].groups.find((group) => group.key === "must_have")!.lines;
    for (const { name, grade } of needed) if (grade === "Not assessed" && !needed.some((line) => line.grade === "Not Matching")) {
      expect(report.overall.must_have_note).toContain(name);
      expect(["Highly Matching"]).not.toContain(report.overall.grade);
    }
  });

  it.each(every)("$id, $style: the overall strengths and gaps are the sections' own", ({ id, style }) => {
    const { overall, parameters } = open(id, style);
    const none = (text: string) => /^Nothing in .* was answered well enough/.test(text);
    const aligned = parameters.flatMap((part) => part.aligned).filter((text) => !none(text));
    const against = parameters.flatMap((part) => [...part.gaps, ...part.partial]);
    for (const text of overall.strengths) expect(aligned).toContain(text);
    for (const text of overall.gaps) expect(against).toContain(text);
    expect(overall.strengths.length === 0).toBe(aligned.length === 0);
    expect(overall.gaps.length === 0).toBe(against.length === 0);
    for (const part of parameters) {
      expect(part.gaps.filter((text) => part.aligned.includes(text)), part.label).toEqual([]);
      // "Nothing counted as a strength" stands alone, beside no strongest choice of the same section.
      if (part.aligned.some(none)) {
        expect(part.aligned).toHaveLength(1);
        for (const group of part.groups) for (const line of group.lines) expect(line.evidence.map((row) => row.text).join(" "), `${part.label}, ${line.name}`).not.toMatch(/: (Right|Strongest choice)/);
      }
    }
  });

  it.each(sat)("$id, $style: an area is judged only by the questions about it", ({ id, style, jobId }) => {
    const { report, paper } = sit(id, style);
    const { skills } = seed.hiring.setups[jobId];
    const required = [...skills.must, ...skills.nice, ...skills.behavioural];
    for (const part of report.parameters.slice(1)) {
      for (const group of part.groups.filter(({ key }) => key !== "expected_outcomes")) {
        const about = paper.questions.filter((question) => areasOf(question)?.includes(group.key as Area)).map(({ skill }) => skill);
        for (const line of group.lines) expect(about.some((skill) => skill === line.name || (required.includes(line.name) && sameSkill(skill, line.name))), `${group.label}, ${line.name}`).toBe(true);
        expect(group.lines.length === 0, group.label).toBe(about.length === 0);
      }
    }
  });

  it.each(sat)("$id, $style: a finding owns up to what was missing in the answers it tells of", ({ id, style }) => {
    const seen = new Set<string>();
    for (const { where, line } of linesOf(sit(id, style).report)) {
      if (seen.has(line.name) || !line.evidence.some((row) => row.text.endsWith("No response recorded"))) continue;
      seen.add(line.name);
      if (!line.finding.startsWith("Read from the answers")) expect(line.finding, where).toMatch(/Not every question on this was answered\.$|left this unanswered/);
    }
  });

  it.each(written)("$id: a written area is judged only by the case questions written for it", ({ id, jobId }) => {
    const parts = PAPERS[jobId].cases.flatMap((study) => study.parts);
    const { leadership, stakeholder_influence: influence } = Object.fromEntries(open(id, "written").parameters[1].groups.map((group) => [group.key, group.lines.map((line) => line.name)]));
    expect(leadership).toEqual(parts.filter((part) => part.axis === "leadership").map((part) => part.label));
    expect(influence).toEqual(parts.filter((part) => part.axis === "stakeholders").map((part) => part.label));
  });
});

describe("the projects in a report", () => {
  it("stand beside a skill they show, and change no grade and no other word", () => {
    const state = createSeed();
    const without = structuredClone(state);
    for (const candidate of without.candidates) Object.assign(candidate, { extra: { projects: [] } });
    const rows: string[] = [];
    for (const application of state.applications) {
      const report = buildReport(state, application);
      if (!report) continue;
      for (const line of report.parameters.flatMap((part) => part.groups.flatMap((group) => group.lines))) {
        rows.push(...line.evidence.filter((item) => item.source === "Project").map((item) => item.text));
        line.evidence = line.evidence.filter((item) => item.source !== "Project");
      }
      expect(report, application.id).toEqual(buildReport(without, application));
    }
    expect(rows.length).toBeGreaterThan(0);
    expect(rows.join("\n")).toMatch(/^The project "[^"]+": .+ Read in .+\./);
    expect(rows.join("\n")).toContain("The candidate added this project as their own work.");
  });
});

describe("the areas of the demo's questions", () => {
  const skills = [...new Set(Object.values(DEMO_PAPERS).flatMap((paper) => paper.questions.map((question) => question.skill)))].sort();

  it("are set for every skill a paper asks about, and for nothing else", () => {
    expect(Object.keys(SKILL_AREAS).sort()).toEqual(skills);
  });

  it("are at most one for each parameter", () => {
    for (const [skill, areas] of Object.entries(SKILL_AREAS)) {
      expect(areas.length, skill).toBeGreaterThan(0);
      for (const keys of Object.values(AREAS)) expect(areas.filter((area) => (keys as readonly string[]).includes(area)).length, skill).toBeLessThanOrEqual(1);
    }
  });

  it("leave the craft skills out of the areas about people", () => {
    for (const skill of ["PostgreSQL", "Python", "System design", "SQL", "React", "TypeScript"]) {
      expect(SKILL_AREAS[skill], skill).not.toContain("stakeholder_influence");
      expect(SKILL_AREAS[skill], skill).not.toContain("leadership");
    }
  });

  it("name each outcome of the sample jobs by a skill that the papers of its field ask about", () => {
    const outcomes = seed.jobs.flatMap((job) => {
      const setup = seed.hiring.setups[job.id];
      return (setup?.analysis.outcomes ?? []).filter((text) => text.trim()).map((text) => ({ text, asked: poolsFor(job, setup).own!.questions.map(({ skill }) => skill) }));
    });
    for (const { text, asked } of outcomes) expect(OUTCOME_SKILLS[text]?.some((skill) => asked.includes(skill)), text).toBe(true);
    expect(Object.keys(OUTCOME_SKILLS).filter((text) => !outcomes.some((item) => item.text === text))).toEqual([]);
  });
});
