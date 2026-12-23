// The demo's papers, which of them a job gets, and what an answer is worth.
// The report side reads the same structure: `DEMO_PAPERS[key]` holds every
// question with its key, levels, notes and explanation, and
// `outcomeOf(question, answer)` says how one answer did, in a word.
import type { AnswerPayload } from "@/lib/assessment/contracts";
import { GRADES, PARAMETERS, type Grade, type Job, type Report } from "@/lib/demo-sim/types";
import { ENTRY_OPERATIONS } from "./entry-operations";
import { JUNIOR_ACCOUNTS } from "./junior-accounts";
import { JUNIOR_DATA } from "./junior-data";
import { JUNIOR_FRONTEND } from "./junior-frontend";
import { JUNIOR_LEGAL } from "./junior-legal";
import { JUNIOR_MARKETING } from "./junior-marketing";
import { JUNIOR_MOBILE } from "./junior-mobile";
import { JUNIOR_PAYROLL } from "./junior-payroll";
import { JUNIOR_PEOPLE_OPERATIONS } from "./junior-people-operations";
import { JUNIOR_PLANNING } from "./junior-planning";
import { JUNIOR_RECRUITING } from "./junior-recruiting";
import { JUNIOR_SALES } from "./junior-sales";
import { JUNIOR_SOFTWARE } from "./junior-software";
import { JUNIOR_SUPPORT } from "./junior-support";
import { LEADERSHIP_ENGINEERING } from "./leadership-engineering";
import { LEADERSHIP_FINANCE } from "./leadership-finance";
import { MANAGERIAL_ENGINEERING } from "./managerial-engineering";
import { MANAGERIAL_FINANCE } from "./managerial-finance";
import { MANAGERIAL_PEOPLE } from "./managerial-people";
import { MANAGERIAL_PLATFORM } from "./managerial-platform";
import { MANAGERIAL_SALES } from "./managerial-sales";
import { MANAGERIAL_SUPPORT } from "./managerial-customer-support";
import { SENIOR_BUSINESS } from "./senior-business";
import type { CaseLevel, ChoiceOption, DemoPaper, PaperEntry } from "./types";

export type * from "./types";

export const DEMO_PAPERS: Record<string, DemoPaper> = Object.fromEntries(
  [
    JUNIOR_FRONTEND, JUNIOR_SOFTWARE, JUNIOR_MOBILE, JUNIOR_DATA, JUNIOR_ACCOUNTS, JUNIOR_PAYROLL, JUNIOR_PLANNING, JUNIOR_RECRUITING, JUNIOR_PEOPLE_OPERATIONS, JUNIOR_SALES, JUNIOR_MARKETING, JUNIOR_SUPPORT, JUNIOR_LEGAL, ENTRY_OPERATIONS,
    MANAGERIAL_ENGINEERING, MANAGERIAL_PLATFORM, MANAGERIAL_FINANCE, MANAGERIAL_SALES, MANAGERIAL_SUPPORT, MANAGERIAL_PEOPLE, SENIOR_BUSINESS, LEADERSHIP_ENGINEERING, LEADERSHIP_FINANCE,
  ].map((paper) => [paper.key, paper])
);

/** Work that is not IT, whatever else the title says ("Software Sales Manager"). */
const OTHER_WORK =
  /\b(sales|marketing|recruit\w*|talent|hr|human resources|people|financ\w*|account\w*|payroll|legal|customer|civil|mechanical|electrical|chemical|office|warehouse)\b/i;
const COMPUTING =
  /\b(software|developer|programmer|engineering|technology|front.?end|back.?end|full.?stack|devops|sre|site reliability|platform|cloud|web|mobile|android|ios|database|data (engineer|scientist)|machine learning|ai|ml|api|qa|test automation|cto)\b/i;

/** Whether a job is IT. The title decides; a title that names no field, such
 *  as "Team Lead", takes its department's. */
export function isComputing(job: Pick<Job, "title" | "department">): boolean {
  if (OTHER_WORK.test(job.title)) return false;
  return COMPUTING.test(job.title) || (!/\b(analyst|analytics)\b/i.test(job.title) && COMPUTING.test(job.department));
}

/** The departments with papers of their own: the words that name one, its paper
 *  for the first levels and its paper above them. The narrower come first:
 *  payroll sits in Finance, "Accounts Executive" is a finance title and
 *  "Account Executive" a sales one. */
const DEPARTMENTS: [RegExp, DemoPaper, DemoPaper][] = [
  [/\bpayroll\b/i, JUNIOR_PAYROLL, MANAGERIAL_FINANCE],
  [/\b(onboarding|(people|hr) operations)\b/i, JUNIOR_PEOPLE_OPERATIONS, MANAGERIAL_PEOPLE],
  [/\b(talent|recruit\w*|hr|human resources|people|hiring)\b/i, JUNIOR_RECRUITING, MANAGERIAL_PEOPLE],
  [/\b(legal|lawyer|counsel|paralegal|contracts?|compliance)\b/i, JUNIOR_LEGAL, SENIOR_BUSINESS],
  [/\b(marketing|brand|content|seo|social media|campaigns?|communications?)\b/i, JUNIOR_MARKETING, SENIOR_BUSINESS],
  [/\b(\w*sales|business development|account (executive|manager|coordinator))\b/i, JUNIOR_SALES, MANAGERIAL_SALES],
  [/\b(customer|support|help ?desk|service desk|call cent(re|er))\b/i, JUNIOR_SUPPORT, MANAGERIAL_SUPPORT],
  [/\b(accounts|accountant|accounting|financ\w*|audit\w*|tax\w*|treasury|book-?keep\w*|cfo)\b/i, JUNIOR_ACCOUNTS, MANAGERIAL_FINANCE],
  [/\b(planner|planning|logistics|supply chain|dispatch\w*|fleet)\b/i, JUNIOR_PLANNING, SENIOR_BUSINESS],
];
const department = (words: string) => DEPARTMENTS.find(([about]) => about.test(words));

/** The paper of an IT job above the first levels. A lead of a platform team is
 *  asked about the team, so the word "lead" keeps to the general paper. */
function seniorComputing(title: string): DemoPaper {
  if (/\b(head|director|vp|vice president|chief|cto)\b/i.test(title)) return LEADERSHIP_ENGINEERING;
  return /\b(platform|devops|sre|site reliability|cloud|infrastructure)\b/i.test(title) && !/\blead\b/i.test(title) ? MANAGERIAL_PLATFORM : MANAGERIAL_ENGINEERING;
}

function juniorComputing(title: string): DemoPaper {
  if (/\b(mobile|android|ios|kotlin)\b/i.test(title)) return JUNIOR_MOBILE;
  return /front.?end|\bweb\b|\bui\b/i.test(title) ? JUNIOR_FRONTEND : JUNIOR_SOFTWARE;
}

/** The paper a job gets: by level, by IT or not, and by the kind of work. The
 *  title decides before the department does. */
export function paperFor(job: Pick<Job, "title" | "department">, level: string): DemoPaper {
  const first = level === "Entry Level" || level === "Junior";
  if (isComputing(job)) return first ? juniorComputing(job.title) : seniorComputing(job.title);
  const analyst = /\b(analyst|analytics)\b/i.test(job.title);
  const [, junior, senior] = department(job.title) ?? (first && analyst ? [null, JUNIOR_DATA, SENIOR_BUSINESS] : department(job.department)) ?? [null, ENTRY_OPERATIONS, SENIOR_BUSINESS];
  if (first) return junior;
  return senior === MANAGERIAL_FINANCE && (level !== "Managerial" || /\bchief\b|\bcfo\b/i.test(job.title)) ? LEADERSHIP_FINANCE : senior;
}

/** The options an answer picked, in the order they were shown. */
export function chosenOptions(question: PaperEntry, answer: AnswerPayload | null): ChoiceOption[] {
  if (question.type === "coding" || !answer) return [];
  const ids =
    "selected_option_ids" in answer
      ? answer.selected_option_ids
      : "selected_option_id" in answer
        ? [answer.selected_option_id]
        : [];
  return question.options.filter((option) => ids.includes(option.id));
}

const CASE_WORTH: Record<CaseLevel, number> = { strongest: 1, acceptable: 0.7, weak: 0.3, harmful: 0 };

/** INTERNAL. The part of a question's worth an answer earns, 0 to 1, by the
 *  product's own rules: wrong ticks cancel right ones and nothing falls below
 *  zero. Never shown to anyone. */
export function credit(question: PaperEntry, answer: AnswerPayload | null): number {
  if (!answer) return 0;
  if (question.type === "coding") {
    // The demo has no reviewer: code that goes beyond the starter with a
    // result in it reads as a fair attempt, a few words do not.
    const code = "code" in answer ? answer.code.trim() : "";
    if (!code || code === question.starter.trim()) return 0;
    const written = code.length - question.starter.trim().length;
    return written > 250 && /\breturn\b/.test(code) ? 0.75 : written > 60 ? 0.4 : 0.1;
  }
  const chosen = chosenOptions(question, answer);
  if (chosen.length === 0) return 0;
  if (question.type === "case_single") return CASE_WORTH[chosen[0].level ?? "harmful"];
  const right = question.options.filter((option) => option.correct).length;
  const hits = chosen.filter((option) => option.correct).length;
  if (question.type === "mcq_multi" && chosen.length === question.options.length) return 0;
  return Math.max(0, (hits - (chosen.length - hits)) / right);
}

export type OutcomeWord =
  | "Correct"
  | "Partly correct"
  | "Not correct"
  | "Strongest choice"
  | "Acceptable choice"
  | "Weak choice"
  | "Harmful choice"
  | "Reviewed"
  | "Not answered";

const LEVEL_WORDS: Record<CaseLevel, OutcomeWord> = {
  strongest: "Strongest choice",
  acceptable: "Acceptable choice",
  weak: "Weak choice",
  harmful: "Harmful choice",
};

export function outcomeOf(question: PaperEntry, answer: AnswerPayload | null): OutcomeWord {
  if (!answer) return "Not answered";
  if (question.type === "coding") return "Reviewed";
  const chosen = chosenOptions(question, answer);
  if (chosen.length === 0) return "Not answered";
  if (question.type === "case_single") return LEVEL_WORDS[chosen[0].level ?? "harmful"];
  const earned = credit(question, answer);
  return earned === 1 ? "Correct" : earned > 0 ? "Partly correct" : "Not correct";
}

/** The answer in words, as the transcript quotes it. */
export function answerText(question: PaperEntry, answer: AnswerPayload | null): string {
  if (answer && "code" in answer) return answer.code;
  return chosenOptions(question, answer).map((option) => option.text).join("; ");
}

const CODING_WEIGHT = 5;
const gradeOf = (share: number): Grade => GRADES[share >= 0.8 ? 0 : share >= 0.6 ? 1 : share >= 0.35 ? 2 : 3];

const SUMMARIES: Record<Grade, string> = {
  "Very High": "Sound answers across the paper, with strong judgement in the cases.",
  High: "Mostly sound answers. A few of the choices are worth asking about in person.",
  Medium: "Some sound answers and some gaps. Ask about the questions that did not go well.",
  Low: "Few sound answers, or many left open. Speak to the candidate before deciding.",
};
const NOTES: Record<Grade, string> = {
  "Very High": "The answers in this area were sound almost throughout.",
  High: "Most answers in this area were sound.",
  Medium: "Answers in this area were mixed.",
  Low: "Few answers in this area were sound.",
};

/** The grade that the answers to some of a paper's questions support. */
export function gradeAnswers(questions: PaperEntry[], answers: Record<string, AnswerPayload | null>): Grade {
  let earned = 0;
  let possible = 0;
  for (const question of questions) {
    const weight = question.type === "coding" ? CODING_WEIGHT : 1;
    earned += weight * credit(question, answers[question.id] ?? null);
    possible += weight;
  }
  return gradeOf(possible ? earned / possible : 0);
}

/** The demo's report for a finished paper, in words only. */
export function paperReport(paper: DemoPaper, answers: Record<string, AnswerPayload | null>): Report {
  const overall = gradeAnswers(paper.questions, answers);
  return {
    overall,
    summary: SUMMARIES[overall],
    parameters: Object.fromEntries(
      PARAMETERS.map((name, topic) => {
        const grade = gradeAnswers(paper.questions.filter((question) => question.topic === topic), answers);
        return [name, { grade, note: NOTES[grade] }];
      })
    ) as Report["parameters"],
  };
}
