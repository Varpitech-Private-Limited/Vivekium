// @vitest-environment jsdom
// The demo's reports hold together: marks fit the paper they answer, grades
// follow the answers, and the texts keep the owner's rules (no number beside a
// judgement, no em dash, no question named by its number, enough to read).
import { describe, expect, it } from "vitest";

import { buildReport } from "@/lib/demo-sim/hiring-report";
import { createSeed } from "@/lib/demo-sim/seed";
import { isInterviewItem, type VHintReport } from "@/lib/vhint-report";
import { PAPERS } from "./question-sets";
import { DOSSIERS, EARLIER } from "./reports";

const state = createSeed();
const cases = Object.entries(DOSSIERS).map(([id, dossier]) => {
  const application = state.applications.find((item) => item.id === id)!;
  return { id, dossier, application, paper: PAPERS[application.jobId], report: buildReport(state, application)! };
});
const words = (text: string) => text.split(/\s+/).filter(Boolean).length;
const VALUE: Record<string, number> = { S: 4, A: 3, K: 2, X: 1, N: 1, H: 4, M: 3, P: 2 };
/** The assessor's own texts: everything but the paper and the recorded facts. */
const written = ({ overall, parameters, joining, stay, proctoring }: VHintReport) =>
  JSON.stringify([overall, parameters, [joining.remark, joining.questions], [stay.remark, stay.questions], proctoring.summary]);

describe("the demo's reports", () => {
  it("cover every sample candidate with a report, all levels and all overall grades", () => {
    expect(state.applications.filter((item) => item.assessment.report).map((item) => item.id).sort()).toEqual(Object.keys({ ...DOSSIERS, ...EARLIER }).sort());
    expect(new Set(cases.map(({ report }) => report.job.grade_level))).toEqual(new Set(["Entry Level", "Junior", "Managerial", "Leadership", "CXO"]));
    expect(new Set(cases.map(({ report }) => report.overall.grade))).toEqual(new Set(["Highly Matching", "Matching", "Partly Matching", "Not Matching"]));
    expect(cases.filter(({ report }) => report.proctoring.status === "Flagged for review").map(({ id }) => id)).toEqual(["app-nitin-backend"]);
    expect(new Set(cases.map(({ report }) => report.background.status))).toEqual(new Set(["No previous employer", "Not started", "In progress", "Complete"]));
  });

  it.each(cases)("$id answers its own paper", ({ dossier, paper, report }) => {
    const questions = paper.cases.flatMap((study) => study.parts);
    expect(dossier.marks.conceptual).toMatch(/^[RWVPN]+$/);
    expect(dossier.marks.cases).toMatch(/^[SAKXN]+$/);
    expect(dossier.marks.conceptual).toHaveLength(paper.conceptual.length);
    expect(dossier.marks.cases).toHaveLength(questions.length);
    [...dossier.marks.conceptual].forEach((mark, index) => {
      if (mark === "P") expect(Array.isArray(paper.conceptual[index].right), paper.conceptual[index].question).toBe(true);
    });
    const items = report.transcript.sections.flatMap((section) => section.items).flatMap((item) => (isInterviewItem(item) ? [] : [item]));
    expect(items.map((item) => item.number)).toEqual(items.map((_, index) => index + 1));
    for (const item of items) {
      expect(item.answer, item.question).toBeTruthy();
      expect(item.answer, item.question).not.toMatch(/undefined/);
      if (item.kind !== "Coding") expect(item.result !== "Right" || item.answer === item.correct_answer, item.question).toBe(true);
    }
  });

  it.each(cases)("$id grades its areas as the answers went", ({ dossier, paper }) => {
    const marks = paper.cases.flatMap((study) => study.parts).map((part, index) => ({ axis: part.axis, mark: dossier.marks.cases[index] }));
    for (const said of [dossier.functional, dossier.business, dossier.outcomes]) {
      for (const [axis, [letter]] of Object.entries(said.groups)) {
        const values = marks.filter((item) => item.axis === axis).map((item) => VALUE[item.mark]);
        const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
        expect(Math.abs(mean - (letter === "N" ? 1 : VALUE[letter])), `${axis} ${letter} ${mean}`).toBeLessThanOrEqual(0.75);
      }
    }
  });

  it.each(cases)("$id says enough, in plain words", ({ report }) => {
    for (const part of report.parameters) {
      expect(words(part.remarks), part.label).toBeGreaterThanOrEqual(75);
      expect(part.probes.length, part.label).toBeGreaterThanOrEqual(3);
      expect(part.probes.length, part.label).toBeLessThanOrEqual(5);
      for (const group of part.groups) {
        expect(group.remarks, `${part.label}, ${group.label}`).toBeTruthy();
        expect(group.lines.length, `${part.label}, ${group.label}`).toBeGreaterThan(0);
        for (const line of group.lines) expect(line.evidence.length, line.name).toBeGreaterThan(0);
      }
    }
    expect(report.parameters[3].groups.at(-1)!.lines).toHaveLength(5);
    expect(JSON.stringify(report)).not.toMatch(/\u2014/);
    expect(written(report)).not.toMatch(/\d\s*%|\bpercent|\bscored?\b|question \d|option [A-F]\b/i);
  });

  it("never drops a skill of the job, and holds a missing must-have against the overall grade", () => {
    const order = ["Highly Matching", "Matching", "Partly Matching", "Not Matching"];
    for (const { id, application, report } of cases) {
      const { must, nice, behavioural } = state.hiring.setups[application.jobId].skills;
      expect(report.parameters[0].groups.flatMap((group) => group.lines.map((line) => line.name)), id).toEqual([...must, ...nice, ...behavioural]);
      const needed = report.parameters[0].groups[0].lines.map((line) => line.grade);
      if (needed.includes("Not Matching")) {
        expect(order.indexOf(report.overall.grade), id).toBeGreaterThanOrEqual(2);
        expect(report.overall.must_have_note, id).toBeTruthy();
      } else if (needed.includes("Not assessed")) expect(order.indexOf(report.overall.grade), id).toBeGreaterThanOrEqual(1);
    }
  });
});
