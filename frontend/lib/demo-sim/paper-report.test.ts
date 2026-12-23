// @vitest-environment jsdom
// A paper sat in the demo gives a report built from that paper: the same
// questions, the answers given and how each one did, with a grade in words on
// every section, sub-section and skill. Written against whatever papers there
// are, so a new one is covered the day it is added.
import { describe, expect, it } from "vitest";

import type { AnswerPayload } from "@/lib/assessment/contracts";
import { DEMO_PAPERS, answerText, outcomeOf, paperReport, type DemoPaper, type PaperEntry } from "@/lib/demo-backend/content/papers";
import { heldBack, readSkills } from "@/lib/demo-backend/content/papers/reading";
import { runtimeOf } from "@/lib/demo-backend/handlers/candidate-assessment";
import { MATCH_WORDS, type VHintReport } from "@/lib/vhint-report";
import { finishAssessment } from "./actions";
import { buildReport } from "./hiring-report";
import { createSeed } from "./seed";

const LINK = "app-john-backend";
type Pick = (question: PaperEntry, index: number) => AnswerPayload | null;

const best: Pick = (question) =>
  question.type === "coding" ? { language: question.language as never, code: `${question.starter}\n${"  const row = group(list);\n".repeat(14)}  return row;` }
  : question.type === "mcq_multi" ? { selected_option_ids: question.options.filter((option) => option.correct).map((option) => option.id) }
  : { selected_option_id: question.options.find((option) => option.correct || option.level === "strongest")!.id };
const worst: Pick = (question) =>
  question.type === "coding" ? null
  : question.type === "mcq_multi" ? { selected_option_ids: question.options.filter((option) => !option.correct).map((option) => option.id) }
  : { selected_option_id: question.options.find((option) => (question.type === "case_single" ? option.level === "harmful" || option.level === "weak" : !option.correct))!.id };
const STYLES: Record<string, Pick> = { best, worst, mixed: (question, index) => [best, best, worst, () => null][index % 4](question, index), blank: () => null };

function sit(paper: DemoPaper, pick: Pick) {
  const state = createSeed();
  const application = state.applications.find((item) => item.id === LINK)!;
  const answers = Object.fromEntries(paper.questions.map((question, index) => [question.id, pick(question, index)]));
  const at = new Date().toISOString();
  const runtime = runtimeOf(application);
  runtime.sessionId = "sess";
  runtime.paper = { key: paper.key, readyAt: at, startedAt: at, deadlineAt: at, finishedAt: at, submitReason: "candidate", answers, submitted: [], marked: [] };
  const { must } = state.hiring.setups[application.jobId].skills;
  finishAssessment(state, LINK, heldBack(paperReport(paper, answers), readSkills(paper, answers, must, "work", undefined)));
  return { state, application, answers, report: buildReport(state, application)! };
}

const graded = (report: VHintReport) => [
  ["overall", report.overall.grade], ["joining", report.joining.grade], ["stay", report.stay.grade],
  ...report.parameters.flatMap((part) => [[part.label, part.grade], ...part.groups.flatMap((group) => [[`${part.label}, ${group.label}`, group.grade], ...group.lines.map((line) => [`${part.label}, ${group.label}, ${line.name}`, line.grade])])]),
];

const style = (pick: Pick) => Object.keys(STYLES).find((key) => STYLES[key] === pick);
const cases = Object.values(DEMO_PAPERS).flatMap((paper) => Object.entries(STYLES).map(([style, pick]) => ({ key: paper.key, style, paper, pick })));

describe("the report of a paper sat in the demo", () => {
  it.each(cases)("$key, $style answers: lists the paper itself with every outcome", ({ paper, pick }) => {
    const { report, answers } = sit(paper, pick);
    const items = report.transcript.sections.flatMap((section) => section.items);
    expect(items).toHaveLength(paper.questions.length);
    items.forEach((item, index) => {
      const question = paper.questions[index];
      const outcome = outcomeOf(question, answers[question.id]);
      expect(item.question).toContain(question.prompt.replaceAll("`", ""));
      if (outcome === "Not answered") expect([item.answer, item.result]).toEqual(["No response recorded", "No response recorded"]);
      else if (question.type === "coding") expect(item.answer_code?.text).toBe(answerText(question, answers[question.id]));
      else expect(item.answer).toBe(answerText(question, answers[question.id]).replaceAll("`", ""));
      if (outcome === "Correct") expect(item.result).toBe("Right");
      if (outcome === "Not correct") expect(item.result).toBe("Wrong");
    });
  });

  it.each(cases)("$key, $style answers: grades every part in the four words and says enough", ({ paper, pick }) => {
    const { state, application, report } = sit(paper, pick);
    for (const [where, grade] of graded(report)) expect(MATCH_WORDS as readonly string[], where).toContain(grade);
    const { must, nice, behavioural } = state.hiring.setups[application.jobId].skills;
    expect(report.parameters[0].groups.flatMap((group) => group.lines.map((line) => line.name))).toEqual([...must, ...nice, ...behavioural]);
    for (const part of report.parameters) {
      expect(part.remarks.split(/\s+/).length, part.label).toBeGreaterThanOrEqual(75);
      expect(part.probes.length, part.label).toBeGreaterThanOrEqual(3);
      expect(part.probes.length, part.label).toBeLessThanOrEqual(5);
    }
    const said = JSON.stringify([report.overall, report.parameters, report.joining.statement, report.joining.rationale, report.stay.statement, report.stay.rationale]);
    expect(said).not.toMatch(/\u2014|undefined|null null|question \d|option [A-F]\b|\bscored?\b/i);
  });

  it.each(cases)("$key, $style answers: tells strengths and gaps in connected words, each in its own place", ({ paper, pick }) => {
    const { report, answers } = sit(paper, pick);
    const told = report.parameters.flatMap((part) => [part.remarks, ...part.groups.map((group) => group.remarks)]);
    // No figures, no option letters and nobody spoken to: the report is about the candidate.
    for (const text of [...told, ...report.overall.narrative.split("\n\n").slice(0, 2)]) expect(text).not.toMatch(/\d|\byour?\b|\boption [a-d]\b/i);
    const sentences = told.flatMap((text) => text.split(/(?<=\.)\s+/)).filter((text) => !text.startsWith("The hiring team"));
    expect(sentences.filter((text, index) => sentences.indexOf(text) !== index)).toEqual([]);

    report.parameters.forEach((part, topic) => {
      const about = paper.questions.filter((question) => question.topic === topic);
      const did = (...words: string[]) => about.filter((question) => words.includes(outcomeOf(question, answers[question.id]))).flatMap((question) => (question.type === "coding" ? [question.full[0], question.started[0]] : question.options.map((option) => option.did)));
      const from = (items: string[], sources: string[]) => items.every((item) => sources.some((source) => item.includes(source)));
      const best = did("Correct", "Strongest choice");
      if (best.length) expect(from(part.aligned, best), part.label).toBe(true);
      else expect(part.aligned).toEqual([`Nothing in ${part.label} was answered well enough to count as a strength.`]);
      expect(from(part.partial, did("Partly correct", "Acceptable choice", "Reviewed")), part.label).toBe(true);
      expect(from(part.gaps, did("Not correct", "Weak choice", "Harmful choice", "Reviewed")), part.label).toBe(true);
      if (style(pick) === "best") expect(part.gaps).toEqual([]);
    });
  });

  it("follows the answers, and a must-have that was not shown holds the overall grade", () => {
    for (const paper of Object.values(DEMO_PAPERS)) {
      expect(sit(paper, worst).report.overall.grade, paper.key).toBe("Not Matching");
      const { report } = sit(paper, best);
      expect(["Highly Matching", "Matching"], paper.key).toContain(report.overall.grade);
      const blank = sit(paper, () => null).report;
      expect(blank.overall.must_have_note, paper.key).toBeTruthy();
    }
  });

  it("calls evidence limited when no question was about the skills of the job", () => {
    for (const item of Object.values(DEMO_PAPERS)) {
      const { report } = sit(item, best);
      const [job] = report.parameters;
      const lines = job.groups.flatMap((group) => group.lines);
      const unasked = lines.filter((line) => line.finding.startsWith("No question was about")).length;
      if (unasked * 2 > lines.length) expect(job.confidence, item.key).toBe("Limited evidence");
      else if (unasked) expect(job.confidence, item.key).not.toBe("Strong evidence");
    }
  });

  it("reads a skill from the questions whose subject holds its name", () => {
    const paper = Object.values(DEMO_PAPERS)[0];
    const [{ skill }] = paper.questions;
    const [held, other] = readSkills(paper, {}, [`${skill} at work`, "Glass blowing"], "work", undefined);
    expect(held.asked.length).toBeGreaterThan(0);
    expect(other.asked).toEqual([]);
  });

  it("is about an application whose company somebody in the demo can open", () => {
    const { applications, jobs, companies, personas } = createSeed();
    const readers = personas.filter((persona) => persona.portal === "company").map((persona) => persona.organisation);
    const invited = applications.filter((item) => item.assessment.status === "invited");
    expect(invited.length).toBeGreaterThan(0);
    for (const { id, jobId } of invited) {
      const { companyId } = jobs.find((job) => job.id === jobId)!;
      expect(readers, id).toContain(companies.find((company) => company.id === companyId)!.name);
    }
  });

  it("reports what the monitoring saw, and does not let it move a grade", () => {
    const paper = Object.values(DEMO_PAPERS)[0];
    const { state, application, report } = sit(paper, best);
    expect(report.proctoring.status).toBe("No flags observed");
    runtimeOf(application).events = [{ type: "WINDOW_FOCUS_LOST", at: new Date().toISOString() }];
    const flagged = buildReport(state, application)!;
    expect(flagged.proctoring.status).toBe("Flagged for review");
    expect(graded(flagged)).toEqual(graded(report));
  });
});
