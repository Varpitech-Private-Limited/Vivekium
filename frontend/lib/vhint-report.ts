// V-HINT Analysis 4.0, exactly as docs/spec/V_HINT_ANALYSIS.md section 13 and
// backend/app/schemas/vhint_report.py fix it. One payload feeds the screen, the server PDF and the demo
// PDF. Every grade is a word; nothing here holds a score.

import type { AiActivityPayload } from "@/lib/ai-activity";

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

const STANDING: Record<Exclude<Evidence["status"], "Observed in assessment">, string> = {
  Verified: "verified",
  "Candidate-reported": "as the candidate stated it",
  "Employer-reported": "as the employer reported it",
  "Document-supported": "supported by a document",
  Pending: "not confirmed yet",
  Contradictory: "does not agree with other evidence",
};

/** The words before an evidence line on the screen and in the PDF. What was seen in the assessment names its own place. */
export const evidenceLead = ({ source, status }: Evidence): string => (status === "Observed in assessment" ? "" : `${source}, ${STANDING[status]}: `);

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

export type LikelyGrade = "Very High" | "High" | "Medium" | "Low" | "Not enough information";

/** One of the seven checks of Likely to join or Likely to stay. */
export type LikelyCheck = { key: string; label: string; grade: LikelyGrade; reason: string };

/** Likely to join, or Likely to stay for the employer's years (build document section 6). */
/** The survey line of each part (sample report V14); it never affects a grade. */
export const SURVEY = {
  join: "In a Gartner survey in early 2025, about a third of candidates said they had withdrawn after accepting an offer. This does not affect the grade.",
  stay: "In India, nearly two in three employees expect to look for a new job within a year (Ipsos, 2026). This does not affect the grade.",
} as const;

export type Likely = {
  title: string;
  grade: LikelyGrade;
  remark: string;
  checks: LikelyCheck[];
  survey: string;
  questions: string[];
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
  /** "J1" for a Join and Stay question; absent elsewhere. */
  reference?: string | null;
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
  joining: Likely;
  stay: Likely;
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

/** What `GET /vhint/links/{link_id}` adds beside the report for the reader: the
 * manager's recorded decision, and whether this person may record one. */
export type VHintReportResponse = VHintReport & {
  job_id?: string;
  decision?: { choice: string; reason: string | null; at: string } | null;
  can_decide?: boolean;
};

/** `GET /vhint/links/{link_id}/state`: where a report stands before it can be read. */
export type ReportState = {
  state: "ready" | "being_written" | "waiting" | "failed" | "waiting_for_credits";
  message: string;
  /** What has to happen first, one sentence each. */
  waiting_for: string[];
  /** The writing run's milestones, once one has started: the block AI Matching shows. */
  activity?: AiActivityPayload | null;
};

/** The company behind the report, printed in its header. */
export const LEGAL_NAME = "Varpitech Private Limited";

/** Best first. Order is all a reader sees of it; no rank is shown. */
export const MATCH_WORDS = ["Highly Matching", "Matching", "Partly Matching", "Not Matching"] as const;

/** How far a chart reaches for a grade. Geometry only, never shown. */
export function reach(grade: Match): number {
  const index = (MATCH_WORDS as readonly string[]).indexOf(grade);
  return index < 0 ? 0 : MATCH_WORDS.length - index;
}

/** The options of a question with several correct answers, one a line. Null for any other text: a line break there is the writer's own. */
export const optionsIn = ({ kind }: TranscriptItem, text: string): string[] | null =>
  kind === "More than one correct answer" && text.includes("\n") ? text.split("\n") : null;

export const correctLabel = (item: TranscriptItem): string =>
  item.case_title ? "Strongest choice" : optionsIn(item, item.correct_answer ?? "") ? "Correct answers" : "Correct answer";

/** Blocks of text separated by a blank line. */
export const paragraphs = (text: string): string[] =>
  text
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
