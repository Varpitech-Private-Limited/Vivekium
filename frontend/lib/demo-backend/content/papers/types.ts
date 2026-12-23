// A demo paper as it is written: every question with its key, its level and
// what each choice shows. Only `candidateView` in the paper handler goes to
// the candidate's screen; the report reads this whole structure.
//
// WRITTEN KEY FIRST. The author puts the correct options (or the strongest,
// then acceptable, weak, harmful) at the front, and `arrange` gives each
// question its own fixed order, so no place in the list is worth guessing.
import type { PaperQuestionType, PaperSectionKey } from "@/lib/assessment/paper";
import type { Area } from "./areas";

export type CaseLevel = "strongest" | "acceptable" | "weak" | "harmful";

export interface ChoiceOption {
  id: string;
  text: string;
  /** Conceptual questions only. */
  correct?: boolean;
  /** Case questions only. */
  level?: CaseLevel;
  /** What the candidate did, as a predicate after a name: "undid the release at once". */
  did: string;
  /** What that means for a job like this one, as a sentence of its own. */
  so: string;
}

interface Common {
  id: string;
  number: number;
  section: PaperSectionKey;
  /** What the question tests: a requirement of the job in the job's own words,
   *  or an area of judgement beside them. Every answer under one name counts
   *  towards one grade, so one name never covers two subjects. */
  skill: string;
  prompt: string;
  /** The working areas it speaks to, for a skill that SKILL_AREAS does not know. */
  areas?: Area[];
  /** The situation, to stand before the candidate's name: "with bookings failing after a release". */
  when: string;
  /** What to ask in the interview when this did not go well. */
  ask: string;
  /** Why the best answer is the best one. */
  explanation: string;
}

/** What a choice or a piece of code says of the candidate: `did` and `so`. */
export type Note = [did: string, so: string];

export interface ChoiceQuestion extends Common {
  type: Exclude<PaperQuestionType, "coding">;
  options: ChoiceOption[];
  code: { language: string; text: string } | null;
  /** Set on every part of a linked case and on a single case. */
  caseId: string | null;
  casePart: number | null;
}

export interface CodingQuestion extends Common {
  type: "coding";
  caseId: null;
  casePart: null;
  constraints: string;
  /** What a reviewer looks for, best first: what a full solution does, as a
   *  predicate, and the patterns that must all stand in the code to say so. */
  looksFor: { does: string; signs: string[] }[];
  /** What is said of a full attempt, and of one that was only started. */
  full: Note;
  started: Note;
}

export type PaperEntry = ChoiceQuestion | CodingQuestion;

export interface PaperCaseText {
  id: string;
  title: string;
  situation: string;
  parts: number;
}

export interface DemoPaper {
  key: string;
  title: string;
  /** Why each of the report's four parameters matters in a job of this kind, in their order. */
  role: string[];
  questions: PaperEntry[];
  cases: PaperCaseText[];
}

/** Questions for a job of any field, with slots for its own words (library-early.ts). */
export interface Library {
  role: string[];
  singles: Written[];
  multis: Written[];
  cases: Written[];
  /** Situations built on a fact the candidate or the hiring team gave, by where it comes from. */
  personal: Record<"background" | "project" | "duty" | "goal", Written[]>;
}

// ── Writing helpers ────────────────────────────────────────────────────────

type Draft<T> = T extends unknown ? Omit<T, "id" | "number"> : never;
export type Written = { questions: Draft<PaperEntry>[]; situation?: Omit<PaperCaseText, "parts"> };

/** A stable order for a question's options that owes nothing to the key. */
export function arrange<T>(seed: string, options: T[]): T[] {
  let state = 2166136261;
  for (const char of seed) state = Math.imul(state ^ char.charCodeAt(0), 16777619) >>> 0;
  state = Math.imul(state ^ (state >>> 15), 3266489917) >>> 0;
  const order = [...options];
  for (let index = order.length - 1; index > 0; index -= 1) {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    const other = (state >>> 16) % (index + 1);
    [order[index], order[other]] = [order[other], order[index]];
  }
  return order;
}

interface Asked {
  skill: string;
  areas?: Area[];
  prompt: string;
  code?: { language: string; text: string };
  when: string;
  ask: string;
  explanation: string;
}

/** One conceptual question. `right` options are correct, `wrong` ones are
 *  not; more than one right answer makes it a tick-all-that-apply. */
export function concept(asked: Asked, right: [string, ...Note][], wrong: [string, ...Note][]): Written {
  return {
    questions: [
      {
        section: "conceptual",
        type: right.length > 1 ? "mcq_multi" : "mcq_single",
        skill: asked.skill,
        ...(asked.areas && { areas: asked.areas }),
       
        prompt: asked.prompt,
        when: asked.when,
        ask: asked.ask,
        explanation: asked.explanation,
        code: asked.code ?? null,
        caseId: null,
        casePart: null,
        options: [
          ...right.map(([text, did, so]) => ({ id: "", text, did, so, correct: true })),
          ...wrong.map(([text, did, so]) => ({ id: "", text, did, so, correct: false })),
        ],
      },
    ],
  };
}

export interface CasePart extends Omit<Asked, "code"> {
  options: [CaseLevel, string, ...Note][];
}

/** A situation with one question, or several linked ones asked in order. */
export function caseStudy(id: string, title: string, situation: string, parts: CasePart[]): Written {
  return {
    situation: { id, title, situation },
    questions: parts.map((part, index) => ({
      section: "case_study",
      type: "case_single",
      skill: part.skill,
      ...(part.areas && { areas: part.areas }),
     
      prompt: part.prompt,
      when: part.when,
      ask: part.ask,
      explanation: part.explanation,
      code: null,
      caseId: id,
      casePart: index + 1,
      options: part.options.map(([level, text, did, so]) => ({ id: "", text, did, so, level })),
    })),
  };
}

export function coding(
  question: Pick<CodingQuestion, "skill" | "prompt" | "explanation" | "constraints" | "looksFor" | "when" | "ask" | "full" | "started">
): Written {
  const constraints = `${question.constraints}\nChoose any language on the list, and name things as is usual in it.`;
  return { questions: [{ ...question, constraints, section: "coding", type: "coding", caseId: null, casePart: null }] };
}

/** A question or a case that another paper asks as well, under the
 *  requirements of this paper's job: one name for each of its questions. */
export function tagged(item: Written, ...skills: string[]): Written {
  return { ...item, questions: item.questions.map((question, index) => ({ ...question, skill: skills[index] ?? question.skill })) };
}

/** Number the questions, order their options and collect the cases. */
export function buildPaper(key: string, title: string, role: string[], written: Written[]): DemoPaper {
  const questions = written
    .flatMap((item) => item.questions)
    .map((question, index) => {
      const id = `${key}-${index + 1}`;
      if (question.type === "coding") return { ...question, id, number: index + 1 };
      const options = arrange(id, question.options).map((option, place) => ({ ...option, id: "abcd"[place] }));
      return { ...question, id, number: index + 1, options };
    });
  return {
    key,
    title,
    role,
    questions,
    cases: written.flatMap((item) => (item.situation ? [{ ...item.situation, parts: item.questions.length }] : [])),
  };
}
