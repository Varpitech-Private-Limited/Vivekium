/**
 * The landing page's sample V-HINT Analysis: one fictional candidate, drawn on
 * the home page and on /report (LANDING_PAGE.md section 8). Grades are words
 * only. Nothing here is a real person or a real report.
 */

/** Parameter and sub-parameter grade words (V-18). */
export const GRADE_WORDS = ["Very High", "High", "Medium", "Low"] as const;
export type GradeWord = (typeof GRADE_WORDS)[number];

/** The four parameters in their fixed order, each with who it comes from. */
export const PARAMETERS = [
  { key: "job", name: "Job-based requirements", short: "Job-based", source: "From the hiring manager" },
  { key: "function", name: "Functional alignment", short: "Functional", source: "From the functional head" },
  { key: "business", name: "Business match", short: "Business", source: "From the MD or CEO" },
  { key: "outcomes", name: "Performance outcomes", short: "Outcomes", source: "What the role is judged on" },
] as const;
export type ParameterKey = (typeof PARAMETERS)[number]["key"];

export interface SampleCandidate {
  name: string;
  role: string;
  /** The Overall phrase (V-17). */
  overall: "Highly Matching" | "Matching" | "Partly Matching" | "Not Matching";
  /** The next-round suggestion (V-29). */
  nextRound: "Proceed" | "Proceed with focus areas" | "Hold" | "Do not proceed";
  grades: Record<ParameterKey, GradeWord>;
}

export const SAMPLE_CANDIDATE: SampleCandidate = {
  name: "Priya N.",
  role: "Senior Data Engineer",
  overall: "Matching",
  nextRound: "Proceed with focus areas",
  grades: { job: "High", function: "Very High", business: "Medium", outcomes: "High" },
};
