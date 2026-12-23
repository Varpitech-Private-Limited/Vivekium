/**
 * The data behind the illustrative V-HINT Analysis render on the public site
 * (LANDING_PAGE.md section 8). Grades are words only, and it names nobody.
 */
import { MATCH_WORDS } from "@/lib/vhint-report";

/** The words the real report grades with, best first. */
export const GRADE_WORDS = MATCH_WORDS;
export type GradeWord = (typeof GRADE_WORDS)[number];

/** The four parameters in their fixed order. */
export const PARAMETERS = [
  { key: "job", name: "Job-based Requirements", short: "Job-based" },
  { key: "function", name: "Functional Alignment", short: "Functional" },
  { key: "business", name: "Business Match", short: "Business" },
  { key: "outcomes", name: "Performance Outcomes", short: "Outcomes" },
] as const;
export type ParameterKey = (typeof PARAMETERS)[number]["key"];

/** Shown apart from the four parameters, never as a fifth. */
export const INSIGHTS = [
  { key: "joining", name: "Joining Prediction", view: "Separate insight" },
  { key: "stay", name: "Stay Prediction", view: "Separate insight" },
  { key: "background", name: "Background Verification", view: "Evidence view" },
] as const;
export type InsightKey = (typeof INSIGHTS)[number]["key"];

export const SAMPLE_ANALYSIS: { overall: string; grades: Record<ParameterKey, GradeWord> } = {
  overall: "Matching",
  grades: { job: "Matching", function: "Highly Matching", business: "Partly Matching", outcomes: "Matching" },
};
