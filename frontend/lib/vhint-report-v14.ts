// V-HINT Analysis 5.0, the Version 14 report, exactly as
// backend/app/schemas/vhint_report_v14.py fixes it. One payload feeds the screen and the PDF.
// Every grade is a word; nothing here holds a score. Change this shape additively only.

import type { AiActivityPayload } from "@/lib/ai-activity";

export type Grade = "Very High" | "High" | "Medium" | "Low" | "Not enough information";
export type Proof = "Shown" | "Only stated" | "Not shown";
export type Reached = "Reached" | "Not reached" | "Not clear";
export type PartKey = "job_requirements" | "functional_alignment" | "business_match" | "performance_outcomes";
export type ItemKind = "Must-have" | "Nice-to-have" | "Capability" | "AI skills" | "Area" | "Agreed result";
export type Reply = "Replied" | "Waiting" | "Not asked";
export type Settled = "Meets the need" | "Please discuss";

/** The grades best first, for ordering and for the meaning table. */
export const GRADES: readonly Grade[] = ["Very High", "High", "Medium", "Low", "Not enough information"];

export type Header = {
  title: string;
  company: string;
  legal_name: string;
  confidentiality: string;
  report_date: string;
  candidate_reference: string;
  job_reference: string;
};

export type Candidate = { name: string; headline: string };

export type Job = {
  employer: string;
  title: string;
  level: string;
  /** "Assessed at Managerial level", or null. */
  assessed_at: string | null;
  location: string | null;
  reporting_to: string | null;
  pay: string | null;
  joining: string | null;
};

export type Scale = { note: string; rows: { grade: Grade; meaning: string }[] };

export type PartGrade = { key: PartKey; label: string; grade: Grade };

export type Summary = {
  overall: Grade;
  parts: PartGrade[];
  remark: string;
  strengths: string[];
  /** "Confirm before you decide". */
  confirm: string[];
  missing_note: string | null;
  /** "Code reading and reasoning was checked. Code writing was not tested.", or null. */
  coverage_note: string | null;
};

export type GroupGrade = { key: string; label: string; grade: Grade };

export type Item = {
  key: string;
  name: string;
  kind: ItemKind;
  group: string;
  grade: Grade;
  proof: Proof | null;
  /** "Resume, Q4, Q5". */
  source: string;
  remark: string;
  /** Why it reads "Not enough information", e.g. "Not asked". */
  reason: string | null;
  reached?: Reached | null;
};

export type ResumeClaim = {
  claim: string;
  answers: string;
  result: "Supported" | "Partly supported" | "To be checked" | "Not supported";
};

export type AfterJoining = { grade: Grade; proof: Proof | null; source: string; remark: string; reason: string | null };

export type Part = {
  key: PartKey;
  label: string;
  purpose: string;
  grade: Grade;
  groups: GroupGrade[];
  remark: string;
  /** "Her words", copied exactly from a stored answer. */
  quote: string | null;
  note: string | null;
  items: Item[];
  resume_claims: ResumeClaim[];
  after_joining: AfterJoining | null;
  questions: string[];
  /** The proof level beside the part's grade. */
  proof?: Proof | null;
};

export type Check = { label: string; grade: Grade; reason: string };

export type Likely = { label: string; grade: Grade; remark: string; checks: Check[]; survey: string | null; proof?: Proof | null };

export type JoinStay = { note: string; join: Likely; stay: Likely; questions: string[] };

export type ExpectOffer = { point: string; expects: string; offers: string; result: Settled };

export type FirstDays = { period: string; support: string; agree: string };

export type Employer = {
  employer: string;
  present: boolean;
  reply: Reply;
  period: string;
  title: string;
  pay: string;
  education: string;
  address: string;
  identity: string;
  /** "Confirmed", "Not confirmed", "After reply"; null when not asked. */
  period_note?: string | null;
  title_note?: string | null;
};

export type Background = { status: string; employers: Employer[]; remark: string; note: string };

export type ConversationNotes = {
  note: string;
  facts: { label: string; value: string }[];
  remark: string;
  identity: string;
  /** Abuse or an attempt to direct the AI, as a fact; never changes a grade. */
  conduct?: string | null;
};

export type Clarity = { grade: Grade; remark: string; proof?: Proof | null };

export type Answer = {
  /** "Q1" or "J1". */
  ref: string;
  kind: string;
  mode: string;
  question: string;
  /** The exact words; null for a private answer. */
  answer: string | null;
  private_topic: string | null;
};

export type QuestionsAnswers = { note: string; items: Answer[] };

export type VHintReport = {
  report_version: "5.0";
  earlier_format: boolean;
  header: Header;
  candidate: Candidate;
  job: Job;
  scale: Scale;
  summary: Summary;
  parts: Part[];
  join_stay: JoinStay;
  expects_offers: ExpectOffer[];
  first_90_days: FirstDays[];
  background: Background;
  conversation_notes: ConversationNotes;
  clarity: Clarity | null;
  questions_answers: QuestionsAnswers;
};

export type RecordedDecision = { choice: string; reason: string | null; at: string };

export type VHintReportOut = VHintReport & { job_id: string; decision: RecordedDecision | null; can_decide: boolean };

export type ReportState = "ready" | "being_written" | "waiting" | "failed" | "waiting_for_credits";

export type ReportStateOut = {
  state: ReportState;
  message: string;
  waiting_for: string[];
  /** True when the reader may press Try again: POST /vhint/links/{id}/retry. */
  can_retry?: boolean;
  activity?: AiActivityPayload | null;
};
