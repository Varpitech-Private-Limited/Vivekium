import { describe, expect, it } from "vitest";
import { NARRATIVES } from "./index";

const words = (text: string) => text.trim().split(/\s+/).filter(Boolean).length;
const SUBS = {
  A: ["qualification", "experience_years", "responsibilities", "must_have_skills", "nice_to_have_skills", "capabilities_at_grade"],
  B: ["function_knowledge", "practices_process_fit", "function_stakeholders"],
  C: ["business_context", "business_priorities", "working_environment"],
} as const;

describe("written V-HINT analyses", () => {
  it("cover all five job levels and all four overall phrases", () => {
    const items = Object.values(NARRATIVES);
    expect(new Set(items.map((item) => item.job_level))).toEqual(new Set(["Entry Level", "Junior", "Managerial", "Leadership", "CXO"]));
    expect(new Set(items.map((item) => item.phrase))).toEqual(new Set(["Highly Matching", "Matching", "Partly Matching", "Not Matching"]));
  });

  for (const [id, item] of Object.entries(NARRATIVES)) {
    describe(id, () => {
      it("has at least 675 words in every section", () => {
        const sections: [string, string][] = [
          ["overall", item.overall],
          ["join", item.join.paragraph],
          ["stay", item.stay.paragraph],
          ...(["A", "B", "C", "D"] as const).map((key): [string, string] => [key, item.parameters[key].summary]),
        ];
        for (const [name, text] of sections) expect(words(text), `${id} ${name}`).toBeGreaterThanOrEqual(675);
      });

      it("writes every sub-parameter in detail", () => {
        for (const key of ["A", "B", "C"] as const) {
          const subs = item.parameters[key].subs as Record<string, { grade: string; text: string }>;
          expect(Object.keys(subs).sort()).toEqual([...SUBS[key]].sort());
          for (const [name, sub] of Object.entries(subs)) {
            expect(words(sub.text), `${id} ${name}`).toBeGreaterThanOrEqual(200);
            expect(["Very High", "High", "Medium", "Low"]).toContain(sub.grade);
          }
        }
        expect(item.parameters.A.subs.must_have_skills.evidence.length).toBeGreaterThan(0);
        expect(words(item.parameters.A.expected_at_grade)).toBeLessThanOrEqual(30);
      });

      it("has exactly five outcomes, each described in detail", () => {
        expect(item.parameters.D.outcomes).toHaveLength(5);
        for (const outcome of item.parameters.D.outcomes) {
          expect(words(outcome.text)).toBeLessThanOrEqual(30);
          expect(words(outcome.description), `${id} ${outcome.text}`).toBeGreaterThanOrEqual(120);
        }
      });

      it("has a full questionnaire and plain probing questions", () => {
        for (const key of ["A", "B", "C", "D"] as const) {
          expect(item.parameters[key].qa.length).toBeGreaterThanOrEqual(8);
          expect(item.parameters[key].probes.length).toBeGreaterThanOrEqual(3);
          expect(item.parameters[key].probes.length).toBeLessThanOrEqual(5);
        }
        expect(item.first_questions).toHaveLength(3);
      });

      it("uses words, never numbers for a grade, and no em dash", () => {
        const all = JSON.stringify(item);
        expect(all).not.toMatch(/\u2014/);
        expect(all).not.toMatch(/\b\d+(\.\d+)?\s*(%|percent|out of|\/\s*10|\/\s*100|points?)\b/i);
        expect(all).not.toMatch(/\b(predicts?|guarantees?|verified|authentic|genuine|talent acquisition)\b/i);
      });
    });
  }
});
