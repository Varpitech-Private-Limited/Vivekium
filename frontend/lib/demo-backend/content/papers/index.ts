// The demo's written papers, which of them a job's questions come from, and
// what an answer is worth. The report side reads the same structure: a paper
// holds every question with its key, levels, notes and explanation, and
// `outcomeOf(question, answer)` says how one answer did, in a word.
import type { AnswerPayload } from "@/lib/assessment/contracts";
import type { JobSetup } from "@/lib/demo-sim/seed-hiring";
import { reviewCode, type CodeBand } from "./code-review";
import { composePaper, itJob, type Brief, type Pools } from "./compose";
import { ENTRY_OPERATIONS } from "./entry-operations";
import { PATTERNS } from "./it-role";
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
export { LANGUAGES } from "./code-review";
export { itJob, paperTexts, shapeOf } from "./compose";
export { factsFor } from "./facts";

export const DEMO_PAPERS: Record<string, DemoPaper> = Object.fromEntries(
  [
    JUNIOR_FRONTEND, JUNIOR_SOFTWARE, JUNIOR_MOBILE, JUNIOR_DATA, JUNIOR_ACCOUNTS, JUNIOR_PAYROLL, JUNIOR_PLANNING, JUNIOR_RECRUITING, JUNIOR_PEOPLE_OPERATIONS, JUNIOR_SALES, JUNIOR_MARKETING, JUNIOR_SUPPORT, JUNIOR_LEGAL, ENTRY_OPERATIONS,
    MANAGERIAL_ENGINEERING, MANAGERIAL_PLATFORM, MANAGERIAL_FINANCE, MANAGERIAL_SALES, MANAGERIAL_SUPPORT, MANAGERIAL_PEOPLE, SENIOR_BUSINESS, LEADERSHIP_ENGINEERING, LEADERSHIP_FINANCE,
  ].map((paper) => [paper.key, paper])
);

/** The departments with questions of their own: the words that name one, its
 *  paper for the first levels and its paper above them, or null. The narrower come first:
 *  payroll sits in Finance, "Accounts Executive" is a finance title and
 *  "Account Executive" a sales one. */
const DEPARTMENTS: [RegExp, DemoPaper, DemoPaper | null][] = [
  [/\bpayroll\b/i, JUNIOR_PAYROLL, MANAGERIAL_FINANCE],
  [/\b(onboarding|(people|hr) operations)\b/i, JUNIOR_PEOPLE_OPERATIONS, MANAGERIAL_PEOPLE],
  [/\b(talent|recruit\w*|hr|human resources|people|hiring)\b/i, JUNIOR_RECRUITING, MANAGERIAL_PEOPLE],
  [/\b(legal|lawyer|counsel|paralegal|contracts?|compliance)\b/i, JUNIOR_LEGAL, null],
  [/\b(marketing|brand|content|seo|social media|campaigns?|communications?)\b/i, JUNIOR_MARKETING, null],
  [/\b(\w*sales|business development|account (executive|manager|coordinator))\b/i, JUNIOR_SALES, MANAGERIAL_SALES],
  [/\b(customer|support|help ?desk|service desk|call cent(re|er))\b/i, JUNIOR_SUPPORT, MANAGERIAL_SUPPORT],
  [/\b(accounts|accountant|accounting|financ\w*|audit\w*|tax\w*|treasury|book-?keep\w*|cfo)\b/i, JUNIOR_ACCOUNTS, MANAGERIAL_FINANCE],
  [/\b(planner|planning|logistics|supply chain|dispatch\w*|fleet)\b/i, JUNIOR_PLANNING, null],
];
const OPERATIONS = /\b(operations|office|administrat\w*|data entry)\b/i;
const department = (words: string) => DEPARTMENTS.find(([about]) => about.test(words));

/** The paper of an IT job above the first levels. A lead of a platform team is
 *  asked about the team, so the word "lead" keeps to the general paper. */
function seniorComputing(title: string): DemoPaper {
  if (/\b(head|director|vp|vice president|chief|cto)\b/i.test(title)) return LEADERSHIP_ENGINEERING;
  return /\b(platform|devops|sre|site reliability|cloud|infrastructure)\b/i.test(title) && !/\blead\b/i.test(title) ? MANAGERIAL_PLATFORM : MANAGERIAL_ENGINEERING;
}

function juniorComputing(title: string): DemoPaper {
  if (/\b(mobile|android|ios|kotlin)\b/i.test(title)) return JUNIOR_MOBILE;
  if (/\b(data|analyst|analytics|bi|business intelligence)\b/i.test(title) && !/\b(database|qa)\b/i.test(title)) return JUNIOR_DATA;
  return /front.?end|\bweb\b|\bui\b/i.test(title) ? JUNIOR_FRONTEND : JUNIOR_SOFTWARE;
}

const EARLY_IT = [JUNIOR_SOFTWARE, JUNIOR_DATA, JUNIOR_FRONTEND, JUNIOR_MOBILE];

/** Where a job's questions come from: by level, by IT or not, and by the kind
 *  of work. The title decides before the department does. A field without
 *  questions of its own has none here, and is asked about its own words. */
export function poolsFor(job: Brief["job"], { grade: level, skills }: Pick<JobSetup, "grade" | "skills">): Pools {
  const first = level === "Entry Level" || level === "Junior";
  const general = first ? ENTRY_OPERATIONS : SENIOR_BUSINESS;
  if (itJob(job, skills)) {
    const own = first ? juniorComputing(job.title) : seniorComputing(job.title);
    return { own, related: first ? EARLY_IT.filter((paper) => paper !== own) : [], general };
  }
  const analyst = /\b(analyst|analytics)\b/i.test(job.title);
  // Above the first levels no code is asked, so work that leads engineers belongs here whatever the rule says of the title.
  const technical = /\b(engineering|technology|platform|cto)\b/i;
  const leads = technical.test(job.title) ? !department(job.title) || !department(job.department) : !department(job.title) && !analyst && technical.test(job.department);
  if (!first && leads && !PATTERNS.otherField.test(job.title)) return { own: seniorComputing(job.title), related: [], general };
  const row = department(job.title) ?? (first && analyst ? [null, JUNIOR_DATA, null] : department(job.department));
  const own = row ? row[first ? 1 : 2] : OPERATIONS.test(`${job.title} ${job.department}`) ? general : null;
  const chief = own === MANAGERIAL_FINANCE && (level !== "Managerial" || /\bchief\b|\bcfo\b/i.test(job.title));
  return { own: chief ? LEADERSHIP_FINANCE : own, related: [], general };
}

/** The paper one person gets for one job. */
export const paperFor = (brief: Brief): DemoPaper => composePaper(brief, poolsFor(brief.job, brief.setup));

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

const BAND_WORTH: Record<CodeBand, number> = { strong: 1, workable: 0.7, weak: 0.3 };

/** INTERNAL. The part of a question's worth an answer earns, 0 to 1, by the
 *  product's own rules: wrong ticks cancel right ones and nothing falls below
 *  zero. Null for code of which nothing can be said. Never shown to anyone. */
export function credit(question: PaperEntry, answer: AnswerPayload | null): number | null {
  if (!answer) return 0;
  if (question.type === "coding") {
    if (!("code" in answer) || !answer.code.trim()) return 0;
    const { band } = reviewCode(question, answer);
    return band && BAND_WORTH[band];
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
  | "Strong solution"
  | "Workable solution"
  | "Weak solution"
  | "Not reviewed"
  | "Not answered";

const LEVEL_WORDS: Record<CaseLevel, OutcomeWord> = {
  strongest: "Strongest choice",
  acceptable: "Acceptable choice",
  weak: "Weak choice",
  harmful: "Harmful choice",
};

const BAND_WORDS: Record<CodeBand, OutcomeWord> = { strong: "Strong solution", workable: "Workable solution", weak: "Weak solution" };

export function outcomeOf(question: PaperEntry, answer: AnswerPayload | null): OutcomeWord {
  if (!answer) return "Not answered";
  if (question.type === "coding") {
    if (!("code" in answer) || !answer.code.trim()) return "Not answered";
    const { band } = reviewCode(question, answer);
    return band ? BAND_WORDS[band] : "Not reviewed";
  }
  const chosen = chosenOptions(question, answer);
  if (chosen.length === 0) return "Not answered";
  if (question.type === "case_single") return LEVEL_WORDS[chosen[0].level ?? "harmful"];
  const earned = credit(question, answer);
  return earned === 1 ? "Correct" : earned ? "Partly correct" : "Not correct";
}

/** The answer in words, as the transcript quotes it. */
export function answerText(question: PaperEntry, answer: AnswerPayload | null): string {
  if (answer && "code" in answer) return answer.code;
  return chosenOptions(question, answer).map((option) => option.text).join("; ");
}

const CODING_WEIGHT = 5;

/** INTERNAL. The part of their worth that the answers to some questions earned, 0 to 1; null when nothing was asked or could be read. */
export function shareOf(questions: PaperEntry[], answers: Record<string, AnswerPayload | null>): number | null {
  let earned = 0;
  let possible = 0;
  for (const question of questions) {
    const weight = question.type === "coding" ? CODING_WEIGHT : 1;
    const worth = credit(question, answers[question.id] ?? null);
    if (worth === null) continue;
    earned += weight * worth;
    possible += weight;
  }
  return possible ? earned / possible : null;
}
