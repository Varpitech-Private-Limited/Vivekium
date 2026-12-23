// How the demo's V-HINT content is written: one paper for each job, and one
// dossier for each application that has a report. `demo-sim/hiring-report.ts`
// puts the two together as the 4.0 report. Everything is invented.
import type { Code } from "@/lib/vhint-report";

/** Where a case question shows in the report: a part of one of the three later parameters. */
export type Axis =
  | "depth" | "leadership" | "execution" | "stakeholders" // Functional Alignment
  | "sector" | "model" | "stage" | "agenda" // Business Match
  | "impact" | "delivery" | "scale" | "sustain"; // Performance Outcomes

export interface Conceptual {
  skill: string;
  question: string;
  /** More than one right answer makes a "choose every correct answer" question. */
  right: string | string[];
  why: string;
  /** The wrong answers a candidate here may have picked. */
  wrong: string[];
  code?: Code;
}

/** One question of a case. Every choice starts with a verb: "Ask the depot lead ...". */
export interface CasePart {
  skill: string;
  axis: Axis;
  /** What the choice shows, as the report names it. */
  label: string;
  question: string;
  strongest: string;
  acceptable?: string;
  weak?: string;
  harmful?: string;
  why: string;
}

export interface CaseStudy {
  title: string;
  situation: string;
  parts: CasePart[];
}

export interface CodingTask {
  skill: string;
  title: string;
  question: string;
}

export interface Paper {
  conceptual: Conceptual[];
  cases: CaseStudy[];
  coding: CodingTask[];
}

/** H Highly Matching, M Matching, P Partly Matching, N Not Matching, U Not assessed. */
export type Letter = "H" | "M" | "P" | "N" | "U";

export interface Written {
  /** At least 75 words. */
  remarks: string;
  aligned: string[];
  partial: string[];
  gaps: string[];
  probes: string[];
  contradictions?: string[];
  assumptions?: string[];
}

type Four<Key extends string> = Record<Key, [Letter, string]>;

export interface Outlook {
  likelihood: "Very High" | "High" | "Medium" | "Low" | "Not assessed";
  statement: string;
  rationale: string;
  unknowns: string[];
  probes: string[];
}

export interface Dossier {
  /**
   * What the candidate chose, in paper order. Conceptual: R right, W or V one
   * of the wrong answers, P part of a set, N no response. Cases: S strongest,
   * A acceptable, K weak, X harmful, N no response.
   */
  marks: { conceptual: string; cases: string; coding?: { result: "Strong solution" | "Workable solution" | "Weak solution"; answer: string; code: Code; review: string }[] };
  grades: { overall: Letter; job: Letter; functional: Letter; business: Letter; outcomes: Letter };
  narrative: string;
  focus: string[];
  /** Every skill of the job: its grade, what was found, and what the resume says of it. */
  skills: Record<string, [Letter, string, string?]>;
  job: Written & { groups: { must: [Letter, string]; nice?: [Letter, string]; capabilities: [Letter, string] } };
  functional: Written & { groups: Four<"depth" | "leadership" | "execution" | "stakeholders"> };
  business: Written & { groups: Four<"sector" | "model" | "stage" | "agenda"> };
  outcomes: Written & {
    groups: Four<"impact" | "delivery" | "scale" | "sustain">;
    /** One for each performance outcome the job is locked on, in order. */
    results: [Letter, string][];
  };
  joining: Outlook;
  stay: Outlook;
  /** A session the proctoring flagged for a person to look at. */
  flagged?: { summary: string; events: { minute: number; label: string; detail: string }[] };
}

/** A prediction as the earlier assessment recorded it. */
export interface EarlierOutlook {
  likelihood: "Very High" | "High" | "Medium" | "Low";
  line: string;
  rationale: string;
  signals: { label: string; reading: string }[];
  probes: string[];
}

type Said = Pick<Written, "remarks" | "probes">;

/** What was recorded of an assessment taken before the paper of today: fewer areas, no case studies, written answers. */
export interface EarlierDossier {
  grades: Dossier["grades"];
  narrative: string;
  focus: string[];
  skills: Dossier["skills"];
  job: Said & { must: [Letter, string]; nice?: [Letter, string]; capabilities: [Letter, string]; background: [string, Letter, string][] };
  functional: Said & { areas: [string, Letter, string][] };
  business: Said & { areas: [string, Letter, string][] };
  outcomes: Said & { results: [Letter, string][] };
  joining: EarlierOutlook;
  stay: EarlierOutlook;
  asked: {
    key: string;
    label: string;
    items: { kind: string; question: string; answer: string; result?: "Right" | "Partly right" | "Wrong"; right?: string; remark: string }[];
  }[];
}

/** Compact authoring of a conceptual question. */
export const ask = (skill: string, question: string, right: string | string[], why: string, wrong: string[], code?: Code): Conceptual => ({
  skill,
  question,
  right,
  why,
  wrong,
  ...(code ? { code } : {}),
});

/** Compact authoring of a case question: strongest, acceptable, weak, harmful. */
export const part = (skill: string, axis: Axis, label: string, question: string, choices: [string, string?, string?, string?], why: string): CasePart => ({
  skill,
  axis,
  label,
  question,
  strongest: choices[0],
  acceptable: choices[1],
  weak: choices[2],
  harmful: choices[3],
  why,
});
