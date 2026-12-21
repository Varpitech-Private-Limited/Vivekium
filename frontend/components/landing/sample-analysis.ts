/**
 * The data behind the illustrative V-HINT Analysis render on the public site
 * (LANDING_PAGE.md section 8). Grades are words only. The render names no
 * person: it shows a role and the report's structure.
 */

/** Parameter and sub-parameter grade words (V-18). */
export const GRADE_WORDS = ["Very High", "High", "Medium", "Low"] as const;
export type GradeWord = (typeof GRADE_WORDS)[number];

/** The four parameters in their fixed order. */
export const PARAMETERS = [
  { key: "job", name: "Job-based requirements", short: "Job-based" },
  { key: "function", name: "Functional alignment", short: "Functional" },
  { key: "business", name: "Business match", short: "Business" },
  { key: "outcomes", name: "Performance outcomes", short: "Outcomes" },
] as const;
export type ParameterKey = (typeof PARAMETERS)[number]["key"];

export interface SampleAnalysis {
  role: string;
  level: string;
  /** The Overall phrase (V-17). */
  overall: "Highly Matching" | "Matching" | "Partly Matching" | "Not Matching";
  /** The next-round suggestion (V-29). */
  nextRound: "Proceed" | "Proceed with focus areas" | "Hold" | "Do not proceed";
  grades: Record<ParameterKey, GradeWord>;
  joinAndStay: GradeWord;
  bgv: string;
}

export const SAMPLE_ANALYSIS: SampleAnalysis = {
  role: "Senior Data Engineer",
  level: "Managerial",
  overall: "Matching",
  nextRound: "Proceed with focus areas",
  grades: { job: "High", function: "Very High", business: "Medium", outcomes: "High" },
  joinAndStay: "High",
  bgv: "Complete",
};
