// The V-HINT Analysis in the layout of the owner's Version 14 sample report
// (build document 2026-12-27, section 8). Every grade is a word with its proof
// level beside it; nothing here holds a score. Every sentence is the server's.

export type Grade = "Very High" | "High" | "Medium" | "Low" | "Not enough information";
export type Proof = "Shown" | "Only stated" | "Not shown";

/** Best first. Order is all a reader sees of it; no rank is shown. */
export const GRADE_WORDS = ["Very High", "High", "Medium", "Low"] as const;

/** How far a bar or a chart reaches for a grade. Geometry only, never shown. */
export function gradeReach(grade: string): number {
  const index = (GRADE_WORDS as readonly string[]).indexOf(grade);
  return index < 0 ? 0 : GRADE_WORDS.length - index;
}

export type GradedLine = { label: string; grade: Grade; proof?: Proof | null };

/** One sub-parameter, agreed result or check, with its own grade, proof, remark and source. */
export type Item = {
  title: string;
  /** Must-have, Nice-to-have, Capability, or Reached / Not reached / Not clear. */
  tag?: string | null;
  grade: Grade;
  proof: Proof | null;
  remark: string;
  /** Where it was read: "Resume, Q4, Q5". */
  source?: string | null;
};

export type Part = {
  key: "job_requirements" | "functional_alignment" | "business_match" | "performance_outcomes";
  label: string;
  purpose: string;
  grade: Grade;
  proof?: Proof | null;
  /** The four areas drawn on the chart and listed beside it. */
  lines: GradedLine[];
  remark: string;
  /** The candidate's own words, quoted once. */
  words: string | null;
  /** "Each requirement", "Each area" or "Each agreed result". */
  items_title: string;
  /** A line above the items, such as where the agreed results came from. */
  items_note?: string | null;
  items: Item[];
  /** Job requirements only: which resume claims the answers supported. */
  resume_claims?: { claim: string; answers: string; result: string }[];
  /** Performance outcomes only: the last block. */
  after_joining?: { note: string; item: Item } | null;
  questions: string[];
};

export type JoinStayCheck = { label: string; grade: Grade; reason: string };

export type JoinStayPart = {
  title: string;
  grade: Grade;
  proof?: Proof | null;
  remark: string;
  checks: JoinStayCheck[];
  /** The survey line. It never affects the grade. */
  note: string | null;
};

export type V14Report = {
  header: {
    title: string;
    company: string;
    legal_name: string;
    confidentiality: string;
    report_date: string;
    candidate_reference: string;
    audience: string;
  };
  candidate: { name: string; headline: string | null };
  job: {
    employer: string;
    title: string;
    location: string | null;
    reporting_line: string | null;
    compensation: string | null;
    joining_requirement: string | null;
  };
  /** "Assessed at Managerial level", when the employer kept a lower level than suggested. */
  assessed_level_note: string | null;
  /** "Code reading and reasoning was checked. Code writing was not tested." */
  code_note: string | null;
  overall: {
    grade: Grade;
    proof?: Proof | null;
    remark: string;
    lines: GradedLine[];
    strengths: string[];
    confirm: string[];
    /** A must-have that was not asked, named on the first page. */
    missing_note: string | null;
  };
  scale: { note: string; rows: { grade: Grade; meaning: string }[] };
  parts: Part[];
  join_stay: { purpose: string; join: JoinStayPart; stay: JoinStayPart; questions: string[] };
  expects_offers: { purpose: string; rows: { point: string; expects: string; offers: string; result: string }[] };
  first_90_days: { purpose: string; rows: { time: string; support: string; agree: string }[] };
  background: {
    purpose: string;
    status: string;
    employers: {
      employer: string;
      note: string | null;
      reply: string;
      period: string;
      period_note: string | null;
      title: string;
      title_note: string | null;
      pay: string;
      education: string;
      address: string;
      identity: string;
    }[];
    remark: string;
    note: string | null;
  };
  conversation_notes: { purpose: string; facts: { label: string; value: string }[]; remark: string };
  clarity: { grade: Grade; proof?: Proof | null; remark: string } | null;
  conversation: {
    purpose: string;
    items: {
      ref: string;
      tag: string;
      mode: string;
      question: string;
      /** Exact words. Null for a private answer, which shows only its topic. */
      answer: string | null;
      private_topic: string | null;
    }[];
  };
};
