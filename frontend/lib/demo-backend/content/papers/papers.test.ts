// The demo's papers are complete: the right number of each kind for the
// level, every question with a key and an explanation, and nothing in the
// order or the length of the options that gives the answer away.
import { describe, expect, it } from "vitest";
import type { AnswerPayload } from "@/lib/assessment/contracts";
import { DEMO_PAPERS, credit, outcomeOf, paperFor, paperReport, type ChoiceQuestion, type PaperEntry } from "./index";

const papers = Object.values(DEMO_PAPERS);
const choices = (questions: PaperEntry[]) => questions.filter((question): question is ChoiceQuestion => question.type !== "coding");
const best = (question: PaperEntry): AnswerPayload => {
  if (question.type === "coding") return { language: question.language, code: `${question.starter}\n${"// a worked answer\n".repeat(20)}return done;` };
  if (question.type === "mcq_multi") return { selected_option_ids: question.options.filter((option) => option.correct).map((option) => option.id) };
  return { selected_option_id: question.options.find((option) => option.correct || option.level === "strongest")!.id };
};

describe("the demo papers", () => {
  it.each([
    ["junior-frontend", { conceptual: 15, case_study: 13, coding: 2 }],
    ["entry-operations", { conceptual: 15, case_study: 15, coding: 0 }],
    ["managerial-engineering", { conceptual: 10, case_study: 20, coding: 0 }],
  ])("%s holds the questions its level asks for", (key, wanted) => {
    const { questions } = DEMO_PAPERS[key];
    const count = (section: string) => questions.filter((question) => question.section === section).length;
    expect({ conceptual: count("conceptual"), case_study: count("case_study"), coding: count("coding") }).toEqual(wanted);
    expect(questions.map((question) => question.number)).toEqual(questions.map((_, index) => index + 1));
    expect(new Set(questions.map((question) => question.id)).size).toBe(questions.length);
    expect(new Set(questions.map((question) => question.topic)).size).toBe(4);
  });

  it("give the engineering, the other and the senior levels their own paper", () => {
    expect(paperFor({ family: "engineering" }, "Junior").key).toBe("junior-frontend");
    expect(paperFor({ family: "data" }, "Entry Level").key).toBe("entry-operations");
    for (const level of ["Managerial", "Leadership", "CXO"]) expect(paperFor({ family: "finance" }, level).key).toBe("managerial-engineering");
  });

  it("give every choice question four options, one key and a reason for each", () => {
    for (const question of papers.flatMap((paper) => choices(paper.questions))) {
      expect(question.options.map((option) => option.id), question.id).toEqual(["a", "b", "c", "d"]);
      expect(new Set(question.options.map((option) => option.text)).size, question.id).toBe(4);
      for (const option of question.options) expect(option.shows.length, question.id).toBeGreaterThan(10);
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

  it("gives nothing for an answer left open or for the starter code", () => {
    const code = questions.find((question) => question.type === "coding")!;
    expect(credit(code, { language: "typescript", code: (code as { starter: string }).starter })).toBe(0);
    expect(outcomeOf(code, null)).toBe("Not answered");
  });

  it("grades a strong paper above an empty one, in words only", () => {
    for (const paper of papers) {
      const strong = paperReport(paper, Object.fromEntries(paper.questions.map((question) => [question.id, best(question)])));
      const empty = paperReport(paper, {});
      expect(strong.overall).toBe("Very High");
      expect(empty.overall).toBe("Low");
      expect(JSON.stringify([strong, empty])).not.toMatch(/\d/);
    }
  });
});
