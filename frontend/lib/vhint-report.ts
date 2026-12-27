// V-HINT Analysis 4.0, as backend/app/schemas/vhint_report.py fixes it. The
// screen and both PDFs read 5.0 (lib/vhint-report-v14.ts); this shape remains
// the demo's own record of its sample people, read into 5.0 by
// lib/demo-sim/analysis.ts. Every grade is a word; nothing here holds a score.

export type Match = "Highly Matching" | "Matching" | "Partly Matching" | "Not Matching" | "Not assessed";
export type Confidence = "Strong evidence" | "Moderate evidence" | "Limited evidence";

export type Evidence = {
  source: "Resume" | "Assessment" | "Coding" | "Project" | "Employer input" | "Candidate input" | "Document";
  status:
    | "Verified"
    | "Candidate-reported"
    | "Employer-reported"
    | "Document-supported"
    | "Observed in assessment"
    | "Pending"
    | "Contradictory";
  text: string;
};

export type Line = { name: string; grade: Match; finding: string; evidence: Evidence[] };

export type Group = { key: string; label: string; grade: Match; remarks: string; lines: Line[] };

export type ParameterKey = "job_requirements" | "functional_alignment" | "business_match" | "performance_outcomes";

export type ReportParameter = {
  key: ParameterKey;
  label: string;
  purpose: string;
  grade: Match;
  confidence: Confidence;
  coverage: string;
  chart: { label: string; grade: Match }[];
  groups: Group[];
  aligned: string[];
  partial: string[];
  gaps: string[];
  contradictions: string[];
  assumptions: string[];
  remarks: string;
  probes: string[];
};

export type Prediction = {
  grade: Match;
  likelihood: "Very High" | "High" | "Medium" | "Low" | "Not assessed";
  statement: string;
  rationale: string;
  signals: { label: string; reading: string }[];
  unknowns: string[];
  probes: string[];
  limits: string;
};

export type Result =
  | "Right"
  | "Partly right"
  | "Wrong"
  | "Strongest choice"
  | "Acceptable choice"
  | "Weak choice"
  | "Harmful choice"
  | "Strong solution"
  | "Workable solution"
  | "Weak solution"
  | "No response recorded";

export type Code = { language: string; text: string };

export type TranscriptItem = {
  number: number;
  kind: string;
  case_title: string | null;
  situation: string | null;
  question: string;
  code: Code | null;
  answer: string;
  answer_code: Code | null;
  result: Result | null;
  correct_answer: string | null;
  explanation: string | null;
};

/** One main question of an AI interview (AI_INTERVIEW_DESIGN.md section 6): the
 * question, its one extra turn when there was one, the answers, one grade word
 * and a short reason. The position is the only number. */
export type InterviewItem = {
  position: number;
  question: string;
  extra_question?: string | null;
  answer: string;
  extra_answer?: string | null;
  grade_word: Match;
  reason: string;
};

/** A paper or older transcript item reads as before; an interview item carries a grade word. */
export const isInterviewItem = (item: TranscriptItem | InterviewItem): item is InterviewItem => "grade_word" in item;

/** Every item of a paper or older report, in order. Interview items are left out. */
export const paperItems = (transcript: VHintReport["transcript"]): TranscriptItem[] =>
  transcript.sections.flatMap((section) => section.items.filter((item): item is TranscriptItem => !isInterviewItem(item)));

export type EmployerCheck = {
  employer: string;
  response: string;
  period: string;
  title: string;
  compensation: string;
  education: string;
  address: string;
  identity: string;
};

export type VHintReport = {
  /** 4.0 is the paper and every older report; 4.1 is the AI interview. */
  report_version: "4.0" | "4.1";
  from_earlier_assessment: boolean;
  header: {
    title: string;
    subtitle: string;
    company: string;
    legal_name: string;
    confidentiality: string;
    report_date: string;
    candidate_reference: string;
    job_reference: string;
  };
  candidate: { name: string; headline: string | null; facts: { label: string; value: string }[] };
  job: {
    employer: string;
    title: string;
    grade_level: string;
    location: string | null;
    reporting_line: string | null;
    compensation: string | null;
    joining_requirement: string | null;
  };
  scale: { grade: Match; meaning: string }[];
  overall: {
    grade: Match;
    recommendation: string;
    narrative: string;
    confidence: Confidence;
    radar: { key: string; label: string; grade: Match }[];
    strengths: string[];
    gaps: string[];
    focus: string[];
    must_have_note: string | null;
  };
  parameters: ReportParameter[];
  joining: Prediction;
  stay: Prediction;
  proctoring: {
    status: "No flags observed" | "Flagged for review" | "Not captured" | "Not enabled";
    summary: string;
    checks: { label: string; status: string }[];
    events: { at: string; label: string; detail: string }[];
    review_note: string | null;
  };
  background: { status: string; employers: EmployerCheck[] };
  transcript: {
    note: string;
    /** Why the overall grade was lowered for abuse or an attempt to manipulate the AI. Interview reports only. */
    conduct_note?: string | null;
    sections: { key: string; label: string; items: (TranscriptItem | InterviewItem)[] }[];
  };
};

/** The company behind the report, printed in its header. */
export const LEGAL_NAME = "Varpitech Private Limited";

/** Best first. Order is all a reader sees of it; no rank is shown. */
export const MATCH_WORDS = ["Highly Matching", "Matching", "Partly Matching", "Not Matching"] as const;

/** Blocks of text separated by a blank line. */
export const paragraphs = (text: string): string[] =>
  text
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
