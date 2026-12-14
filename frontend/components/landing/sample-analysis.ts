/**
 * The landing page's sample V-HINT Analyses: two fictional candidates and every
 * word the hero card and the V-HINT section draw from (LANDING_PAGE.md section
 * 8). Grades are words only. Nothing here is a real person or a real report.
 */

/** Parameter and sub-parameter grade words (V-18). */
export const GRADE_WORDS = ["Very High", "High", "Medium", "Low"] as const;
export type GradeWord = (typeof GRADE_WORDS)[number];

/** The Overall phrase (V-17). */
export const OVERALL_PHRASES = [
  "Highly Matching",
  "Matching",
  "Partly Matching",
  "Not Matching",
] as const;
export type OverallPhrase = (typeof OVERALL_PHRASES)[number];

/** The next-round suggestion (V-29). */
export const NEXT_ROUND = [
  "Proceed",
  "Proceed with focus areas",
  "Hold",
  "Do not proceed",
] as const;
export type NextRound = (typeof NEXT_ROUND)[number];

export const OUTCOME_STATUSES = ["Reached", "Not clear", "Not reached"] as const;
export type OutcomeStatus = (typeof OUTCOME_STATUSES)[number];

/** BGV status words (V-14): never "not responded", never "BGV Verified". */
export const BGV_STATUSES = ["Employer confirmed", "Awaiting response"] as const;
export type BgvStatus = (typeof BGV_STATUSES)[number];

/** The four parameters in their fixed order, each with who it comes from. */
export const PARAMETERS = [
  { key: "job", name: "Job-based requirements", short: "Job-based", source: "From the hiring manager" },
  { key: "function", name: "Functional alignment", short: "Functional", source: "From the functional head" },
  { key: "business", name: "Business match", short: "Business", source: "From the MD or CEO" },
  { key: "outcomes", name: "Performance outcomes", short: "Outcomes", source: "What the role is judged on" },
] as const;
export type ParameterKey = (typeof PARAMETERS)[number]["key"];

/** The locked Join and Stay wording (V-54). */
export const JOIN_STAY_FOOTNOTE = "Based on what the candidate told us. Not a promise.";

export interface JoinStaySample {
  horizon: string;
  join: { grade: GradeWord; paragraph: string };
  stay: { grade: GradeWord; paragraph: string };
  drivers: Array<{ name: string; fit: "Fits" | "Partly fits" | "Falls short" }>;
  tenure: { pattern: string; source: "From the candidate" | "Confirmed by employer" };
  leaving: string;
  questions: string[];
}

export interface SampleCandidate {
  id: string;
  name: string;
  role: string;
  overall: OverallPhrase;
  nextRound: NextRound;
  summary: string;
  focus: string;
  grades: Record<ParameterKey, { grade: GradeWord; remark: string }>;
  questions: string[];
  facts: Array<{ label: string; value: string }>;
  decision: string;
  joinStay?: JoinStaySample;
  bgv: { day: string; replies: Array<{ employer: string; status: BgvStatus }> };
}

export const SAMPLE_CANDIDATES: SampleCandidate[] = [
  {
    id: "priya",
    name: "Priya N.",
    role: "Senior Data Engineer",
    overall: "Matching",
    nextRound: "Proceed with focus areas",
    summary:
      "Strong in the data work the function runs every day. Has led pipeline rebuilds before. Less exposure to a business of your size.",
    focus: "Business priorities and the way your teams work.",
    grades: {
      job: { grade: "High", remark: "Meets the experience range and shows every must-have skill." },
      function: { grade: "Very High", remark: "Deep in data platforms and the practices the function relies on." },
      business: { grade: "Medium", remark: "Knows the sector, less so the scale your business runs at." },
      outcomes: { grade: "High", remark: "Most outcomes reached in past roles; the rest not clear." },
    },
    questions: [
      "Tell us about a pipeline you rebuilt while the old one kept running.",
      "How did you decide what to fix when data quality slipped?",
      "Describe working with a business team that kept changing its priorities.",
    ],
    facts: [
      { label: "Expected pay", value: "Within range" },
      { label: "Notice period", value: "Within the joining window" },
      { label: "Work mode and location", value: "Matches" },
      { label: "Documents available", value: "PAN, Aadhaar, PF/UAN: Yes" },
    ],
    decision: "Proceed to next round, recorded by the hiring manager.",
    joinStay: {
      horizon: "3 years",
      join: {
        grade: "High",
        paragraph:
          "Priya’s notice period is longer than the date you need, but she is open to a buy-out. She has no other offer in progress and calls this role her first choice. Her pay ask is within your range. Her current employer may counter-offer, and she has not ruled it out. Confirm her decision in the final round.",
      },
      stay: {
        grade: "Medium",
        paragraph:
          "Priya wants growth into a team lead role and a strong manager. This role offers the team lead path in about two years, and the manager style she describes is offered. The pay path is only partly offered. She says she left her last two jobs after about two years, both times for growth. A clear growth plan in the first year will matter for her.",
      },
      drivers: [
        { name: "Growth", fit: "Fits" },
        { name: "Manager style", fit: "Fits" },
        { name: "Pay path", fit: "Partly fits" },
      ],
      tenure: { pattern: "The last two jobs, about two years each", source: "From the candidate" },
      leaving: "Growth, both times",
      questions: [
        "If your current employer makes a counter-offer, what will you decide?",
        "A year in, what would show you that you are growing?",
        "What do you expect from the pay path here?",
      ],
    },
    bgv: {
      day: "Day 4 of 7",
      replies: [
        { employer: "Most recent employer", status: "Employer confirmed" },
        { employer: "Employer before that", status: "Awaiting response" },
      ],
    },
  },
  {
    id: "daniel",
    name: "Daniel R.",
    role: "Senior Data Engineer",
    overall: "Partly Matching",
    nextRound: "Hold",
    summary:
      "Solid on the core skills of the job. Thin on the function's wider practices and on what your business is building toward.",
    focus: "Practices and process fit, business context and business priorities.",
    grades: {
      job: { grade: "High", remark: "Shows the must-have skills; one nice-to-have skill partly shown." },
      function: { grade: "Medium", remark: "Has worked inside one part of the function." },
      business: { grade: "Low", remark: "Little contact with the kind of business you run." },
      outcomes: { grade: "Medium", remark: "Some outcomes reached, some not clear, some not reached." },
    },
    questions: [
      "Walk us through how your last team planned its data work.",
      "What did the business expect from your team, and how did you know?",
      "Tell us about a goal you did not reach and what you changed.",
    ],
    facts: [
      { label: "Expected pay", value: "Above range" },
      { label: "Notice period", value: "Longer than required" },
      { label: "Work mode and location", value: "Matches" },
      { label: "Documents available", value: "PAN, Aadhaar, PF/UAN: Yes" },
    ],
    decision: "Not recorded yet. The hiring manager decides.",
    bgv: {
      day: "Day 2 of 7",
      replies: [
        { employer: "Most recent employer", status: "Awaiting response" },
        { employer: "Employer before that", status: "Awaiting response" },
      ],
    },
  },
];

/** Sample rows for the Performance outcomes section. */
export const SAMPLE_OUTCOMES: Array<{ outcome: string; answer: string; status: OutcomeStatus }> = [
  {
    outcome: "Daily pipelines run on time",
    answer: "Kept the nightly loads on schedule through a platform move.",
    status: "Reached",
  },
  {
    outcome: "Fewer data quality incidents",
    answer: "Describes new checks, but not what changed afterwards.",
    status: "Not clear",
  },
  {
    outcome: "Platform spend held to plan",
    answer: "Spend rose during the move and was not brought back.",
    status: "Not reached",
  },
];
