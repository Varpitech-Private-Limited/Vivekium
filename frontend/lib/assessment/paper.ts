// The assessment paper: the shape the server answers with and the five calls
// behind it (docs/architecture/ASSESSMENT_PAPER_DESIGN.md section 2).
//
// EVERY CALL ANSWERS WITH THE WHOLE PAPER VIEW, so no screen here keeps a
// status of its own: what is submitted, marked, locked or finished is always
// what the server last said. No key, level, point or grade is ever a field of
// this view.

import { ApiError, apiGet, apiPost, apiPut } from "@/lib/api";
import type { AnswerBehaviour, AnswerPayload, McqOptionView } from "@/lib/assessment/contracts";
import type { WarningOut } from "@/lib/proctoring/api";

export type PaperState =
  | "waiting_projects"
  | "preparing"
  | "failed"
  | "ready"
  | "in_progress"
  | "finished";

export type PaperSectionKey = "conceptual" | "case_study" | "coding";
export type PaperItemStatus = "current" | "unseen" | "marked" | "submitted" | "locked";
export type PaperQuestionType = "mcq_single" | "mcq_multi" | "case_single" | "coding";

export interface PaperSection {
  key: PaperSectionKey;
  label: string;
  count: number;
}

export interface PaperItem {
  id: string;
  number: number;
  section: string;
  case_id: string | null;
  case_part: number | null;
  status: PaperItemStatus;
}

export interface PaperCase {
  id: string;
  title: string;
  situation: string;
  part: number;
  parts: number;
}

/** The three choice formats. `code` is read-only code the question is about. */
export interface PaperChoicePayload {
  options: McqOptionView[];
  select_count: number | null;
  code?: { language: string; text: string } | null;
}

export interface PaperCodingPayload {
  language: string;
  language_options: string[];
  starter_code: string;
  constraints: string;
}

export interface PaperQuestion {
  id: string;
  number: number;
  section: string;
  type: PaperQuestionType;
  prompt: string;
  payload: PaperChoicePayload | PaperCodingPayload;
  case: PaperCase | null;
  saved_answer: AnswerPayload | null;
  status: "current" | "marked";
}

export interface PaperView {
  state: PaperState;
  /** A sentence shown as written. */
  message: string | null;
  job_title: string;
  level: string;
  minutes: number;
  server_now: string;
  deadline_at: string | null;
  remaining_seconds: number | null;
  paused: boolean;
  /** Set only on the answer to the submit or mark that earned it. */
  warning: WarningOut | null;
  sections: PaperSection[];
  items: PaperItem[];
  /** Null when only marked questions are left, and, with `paused`, while the
   *  camera or microphone is off. A warning on screen keeps its question. */
  question: PaperQuestion | null;
  marked_count: number;
  submitted_count: number;
  submit_reason: "candidate" | "time_up" | "session_ended" | null;
}

export type PaperAction = "submit" | "mark" | "save";

export const readPaper = (linkId: string) =>
  apiGet<PaperView>(`/api/v2/assessments/papers/${linkId}`);

/** Starts the clock once. A second call returns the running paper, and on a
 *  failed one it asks for the questions again. */
export const startPaper = (linkId: string) =>
  apiPost<PaperView>(`/api/v2/assessments/papers/${linkId}/start`);

export const openQuestion = (linkId: string, questionId: string) =>
  apiGet<PaperView>(`/api/v2/assessments/papers/${linkId}/questions/${questionId}`);

export const answerQuestion = (
  linkId: string,
  questionId: string,
  answer: AnswerPayload | null,
  action: PaperAction,
  /** Counts and timings of the typing, never what was typed. */
  behaviour?: AnswerBehaviour | null
) =>
  apiPut<PaperView>(`/api/v2/assessments/papers/${linkId}/questions/${questionId}`, {
    answer,
    action,
    ...(behaviour ? { behaviour } : {}),
  });

export const submitPaper = (linkId: string) =>
  apiPost<PaperView>(`/api/v2/assessments/papers/${linkId}/submit`, { confirm: true });

/** The server's refusal for a conversation that began before the paper: it is
 *  finished on the screen it was started on. */
export function isEarlierAssessment(error: unknown): boolean {
  if (!(error instanceof ApiError) || error.status !== 409) return false;
  const detail = (error.detail as { detail?: { code?: unknown } } | null)?.detail;
  return detail?.code === "earlier_assessment";
}

export function isCodingQuestion(
  question: PaperQuestion
): question is PaperQuestion & { payload: PaperCodingPayload } {
  return question.type === "coding";
}

/** The answer a question opens with when nothing has been saved for it. */
export function blankAnswer(question: PaperQuestion): AnswerPayload {
  if (isCodingQuestion(question)) {
    return { language: question.payload.language, code: question.payload.starter_code };
  }
  return question.type === "mcq_multi" ? { selected_option_ids: [] } : { selected_option_id: "" };
}

/** Whether a question can be opened from the answer sheet: only the current
 *  one and the marked ones. The server refuses the rest. */
export const isOpenable = (item: PaperItem) =>
  item.status === "current" || item.status === "marked";
