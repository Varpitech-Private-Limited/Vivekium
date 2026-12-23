// The assessment paper, answered the way the server answers it
// (docs/architecture/ASSESSMENT_PAPER_DESIGN.md section 2): one clock that
// starts once, a final submit, a mark that takes a whole linked case with it,
// and a paper that hands itself in when the time is up.
import { findCandidate, finishAssessment, findJob } from "@/lib/demo-sim/actions";
import { isMatched } from "@/lib/demo-sim/evaluation";
import { inputsFor } from "@/lib/demo-sim/hiring";
import { getState, update } from "@/lib/demo-sim/store";
import type { Application, DemoState } from "@/lib/demo-sim/types";
import { needReportToStart } from "@/lib/demo-sim/workspace";
import type { AnswerBehaviour, AnswerPayload } from "@/lib/assessment/contracts";
import type {
  PaperAction,
  PaperItemStatus,
  PaperQuestion,
  PaperSection,
  PaperSectionKey,
  PaperView,
} from "@/lib/assessment/paper";
import type { WarningOut } from "@/lib/proctoring/api";
import { answerText, factsFor, itJob, LANGUAGES, paperFor, paperTexts, shapeOf, type DemoPaper, type PaperEntry } from "../content/papers";
import { paperReport, readPaper } from "../content/papers/reading";
import { PAPERS } from "../content/question-sets";
import { projectsHold, projectsOf } from "../project-reading";
import { refuse, route } from "../router";
import { ENDINGS, isAttempt, LOSSES, MAX_WARNINGS, countNewText, fastAnswer, judgeTyping, quickAnswer, SAME_ACT_MS, SILENCE_MS, uniformAnswer, WARNING_HOLD_MS, warningFor, warningsUsed, type Ending, type MonitoringEvent } from "../proctoring";
import { CONFIG, graceEnds, linkOf, MAX_PAUSES, pauseState, PROCTORING, readRuntime, ready, runtimeOf, type Runtime } from "./candidate-assessment";
import { change, me, myApplication, now } from "./candidate-common";

/** One candidate's paper: what was answered, kept with the application so the
 *  report can be built from it after it is handed in. */
export interface PaperRecord {
  /** The whole paper as it was written for this candidate, with its key. */
  paper: DemoPaper;
  /** When the questions are ready; the demo takes a moment to write them. */
  readyAt: string;
  startedAt: string | null;
  deadlineAt: string | null;
  finishedAt: string | null;
  submitReason: PaperView["submit_reason"];
  /** By question id: the submitted answer, or the choice kept so far. */
  answers: Record<string, AnswerPayload | null>;
  submitted: string[];
  /** The place of the furthest question reached. Every one before it was submitted or marked. */
  reached: number;
  /** A marked question that was opened again, or null when the one reached is on screen. */
  pending: string | null;
}

const MINUTES = 60;
const PREPARING_MS = 4_000;
const MAX_CODE = 20_000;
/** How long after the hour an answer sent in time may still arrive. */
export const GRACE_MS = 5_000;
export const LABELS: Record<PaperSectionKey, string> = { conceptual: "Conceptual questions", case_study: "Case study", coding: "Coding" };
/** The server's own sentences. */
export const SAID = {
  preparing: "Preparing your assessment",
  unmatched:
    "The company has one more step to complete before your questions can be written. There is nothing you need to do. Your invitation stays open and the clock has not started.",
  notStarted: "This assessment has not started yet.",
  paused: "The assessment is paused because your camera or microphone stopped. Fix it to continue; your answers so far are saved.",
  notFound: "That question was not found in this assessment.",
  notOpen: "That question is not open. Your assessment shows the questions you can answer.",
  already: "You have already submitted that question, so its answer cannot change.",
  needed: "Choose or write an answer before you submit this question.",
  shape: "That answer does not fit this question. Please answer it again.",
};
export const FINISHED: Record<NonNullable<PaperView["submit_reason"]>, string> = {
  candidate: "Your assessment is submitted. There is nothing more to answer.",
  time_up: "Your time is over, so your assessment was submitted. The answers you submitted and the choices you saved are counted.",
  session_ended: "This assessment has ended. Your answers up to that point were saved and the hiring team has been informed why it ended.",
};

/** The paper an application holds, for the report. Null before it is begun. */
export function paperOf(application: Application): { paper: DemoPaper; record: PaperRecord } | null {
  const record = readRuntime(application).paper;
  return record ? { paper: record.paper, record } : null;
}

function mustHave(application: Application): { paper: DemoPaper; record: PaperRecord } {
  const held = paperOf(application);
  if (!held || !held.record.startedAt) throw refuse(409, SAID.notStarted);
  if (readRuntime(application).pause) throw refuse(409, SAID.paused);
  return held;
}

const linked = (paper: DemoPaper, question: PaperEntry) => paper.cases.some((item) => item.id === question.caseId && item.parts > 1);

/** Every question's place in the paper. In a linked case only the first part that is not submitted can be open. */
function statuses(paper: DemoPaper, record: PaperRecord): Map<string, PaperItemStatus> {
  const waiting = new Set<string>();
  return new Map(
    paper.questions.map((question, index): [string, PaperItemStatus] => {
      if (record.submitted.includes(question.id)) return [question.id, "submitted"];
      if (question.caseId && waiting.has(question.caseId)) return [question.id, "locked"];
      if (question.caseId && index <= record.reached) waiting.add(question.caseId);
      return [question.id, index === record.reached ? "current" : index < record.reached ? "marked" : "unseen"];
    })
  );
}

/** The question the candidate is looking at, or none when every one was seen and none is open again. */
function onScreen(paper: DemoPaper, record: PaperRecord): PaperEntry | null {
  const again = paper.questions.find((question) => question.id === record.pending);
  if (again && statuses(paper, record).get(again.id) === "marked") return again;
  return paper.questions[record.reached] ?? null;
}

/** Choose what comes on screen after a question was submitted or marked. */
function moveOn(paper: DemoPaper, record: PaperRecord, question: PaperEntry, was: PaperItemStatus, submitted: boolean): void {
  const { questions } = paper;
  const place = questions.indexOf(question);
  if (was === "current") {
    record.reached = place + 1;
    // Only a whole case can be marked.
    while (!submitted && question.caseId && questions[record.reached]?.caseId === question.caseId) record.reached += 1;
    return;
  }
  if (record.pending !== question.id) return;
  const states = statuses(paper, record);
  const later = questions.slice(place + 1).find((item) => states.get(item.id) === "marked");
  const nextPart = submitted && question.caseId && later?.caseId === question.caseId;
  record.pending = later && (nextPart || record.reached >= questions.length) ? later.id : null;
}

/** What the candidate may see of a question: never a key, a level or a note. */
function candidateView(paper: DemoPaper, question: PaperEntry, record: PaperRecord, status: "current" | "marked"): PaperQuestion {
  const group = paper.cases.find((item) => item.id === question.caseId);
  return {
    id: question.id,
    number: question.number,
    section: question.section,
    type: question.type,
    prompt: question.prompt,
    payload:
      question.type === "coding"
        ? {
            language: LANGUAGES[0],
            language_options: LANGUAGES,
            starter_code: "",
            constraints: question.constraints,
          }
        : {
            options: question.options.map(({ id, text }) => ({ id, text })),
            select_count: question.type === "mcq_multi" ? null : 1,
            code: question.code,
          },
    case: group
      ? { id: group.id, title: group.title, situation: group.situation, part: question.casePart ?? 1, parts: group.parts }
      : null,
    saved_answer: record.answers[question.id] ?? null,
    status,
  };
}

/** The paper this person gets for this job, from what the job, the company and the person have on record now. */
export function writePaper(state: DemoState, application: Application): DemoPaper | null {
  const { job, setup } = inputsFor(state, application);
  return job ? paperFor({ job, setup, facts: factsFor(state, application), seen: askedBefore(state, application), person: application.candidateId }) : null;
}

function sectionsOf(level: string, it: boolean): PaperSection[] {
  const { single, reading, multi, cases, coding } = shapeOf(level, it);
  const counts: Record<PaperSectionKey, number> = { conceptual: single + reading + multi, case_study: cases, coding };
  return (Object.keys(LABELS) as PaperSectionKey[]).map((key) => ({ key, label: LABELS[key], count: counts[key] })).filter((section) => section.count > 0);
}

/** What this person was asked for their other applications, so that nothing is asked twice. */
export const askedBefore = (state: DemoState, application: Application): string[] =>
  state.applications
    .filter((other) => other.candidateId === application.candidateId && other.id !== application.id)
    .flatMap((other) => {
      const held = paperOf(other);
      if (held) return paperTexts(held.paper);
      // The sample people's finished papers are written as a report quotes them.
      const sat = other.assessment.status === "complete" && PAPERS[other.jobId];
      if (!sat) return [];
      return [
        ...sat.conceptual.map(({ question, code, right, wrong }) => [question, code?.text, right, wrong].flat().join("\n")),
        ...sat.cases.flatMap(({ situation, parts }) => [situation, ...parts.map(({ question, strongest, acceptable, weak, harmful }) => [question, strongest, acceptable, weak, harmful].join("\n"))]),
        ...sat.coding.map(({ question }) => question),
      ];
    });

/** How long the clock has waited so far: for a camera or microphone, or for the
 *  candidate to close a warning, which holds it for half a minute at most. */
function heldMs({ pause, warning }: Runtime): number {
  if (pause) return Date.now() - Date.parse(pause.openedAt);
  return warning?.open ? Math.min(WARNING_HOLD_MS, Date.now() - Date.parse(warning.at)) : 0;
}

/** Start the clock again, with the time it waited given back. */
function resume(runtime: Runtime): number {
  const waited = heldMs(runtime);
  if (runtime.paper?.deadlineAt) runtime.paper.deadlineAt = new Date(Date.parse(runtime.paper.deadlineAt) + waited).toISOString();
  runtime.pause = null;
  if (runtime.warning) runtime.warning.open = false;
  return waited;
}

function view(state: DemoState, application: Application): PaperView {
  const { job, setup } = inputsFor(state, application);
  if (!job) throw refuse(404, "This job is no longer available.");
  const level = setup.grade;
  const record = paperOf(application)?.record;
  const runtime = readRuntime(application);
  const base: PaperView = {
    state: "preparing",
    message: null,
    job_title: job.title,
    level,
    minutes: MINUTES,
    server_now: now(),
    deadline_at: null,
    remaining_seconds: null,
    paused: Boolean(runtime.pause) || (Boolean(runtime.warning?.open) && heldMs(runtime) < WARNING_HOLD_MS),
    warning: null,
    sections: sectionsOf(level, itJob(job, setup.skills)),
    items: [],
    question: null,
    marked_count: 0,
    submitted_count: record?.submitted.length ?? 0,
    submit_reason: null,
  };
  if (application.assessment.status === "complete") {
    const reason = record?.submitReason ?? "candidate";
    return { ...base, state: "finished", message: FINISHED[reason], submit_reason: reason };
  }
  const hold = record?.startedAt ? null : projectsHold(projectsOf(me(state)));
  if (hold) return { ...base, state: "waiting_projects", message: hold };
  if (!record && !isMatched(state, application)) return { ...base, state: "failed", sections: [], message: SAID.unmatched };
  if (!record || Date.now() < Date.parse(record.readyAt)) return { ...base, sections: [], message: SAID.preparing };
  if (!record.startedAt || !record.deadlineAt) return { ...base, state: "ready" };

  const { paper } = record;
  const places = statuses(paper, record);
  const shown = onScreen(paper, record);
  const place = shown && places.get(shown.id);
  return {
    ...base,
    state: "in_progress",
    deadline_at: record.deadlineAt,
    remaining_seconds: Math.max(0, Math.ceil((Date.parse(record.deadlineAt) + heldMs(runtime) - Date.now()) / 1000)),
    items: paper.questions.map((question) => ({
      id: question.id,
      number: question.number,
      section: question.section,
      case_id: linked(paper, question) ? question.caseId : null,
      case_part: linked(paper, question) ? question.casePart : null,
      status: places.get(question.id) as PaperItemStatus,
    })),
    // No question is shown while nobody watches it being read.
    question: !runtime.pause && shown && (place === "current" || place === "marked") ? candidateView(paper, shown, record, place) : null,
    marked_count: [...places.values()].filter((status) => status === "marked").length,
  };
}

/** End the paper once: the answers become the assessment's own record. */
function finish(draft: DemoState, application: Application, reason: NonNullable<PaperView["submit_reason"]>): void {
  const held = paperOf(application);
  if (!held) return;
  const { paper, record } = held;
  const runtime = runtimeOf(application);
  runtime.pause = null;
  // Code that was still open is judged by what is known of its typing.
  for (const id of Object.keys(runtime.typing ?? {})) if (record.answers[id]) typed(runtime, id, null, true);
  record.finishedAt = now();
  record.submitReason = reason;
  application.assessment.joinStay ??= {};
  application.assessment.turns = paper.questions.map((question) => ({
    kind: "main",
    question: question.prompt,
    answer: answerText(question, record.answers[question.id] ?? null) || "Not answered.",
  }));
  finishAssessment(draft, application.id, paperReport(readPaper(paper, record.answers, inputsFor(draft, application).setup)), reason !== "session_ended");
}

/** The monitoring ends the session, and the report says why. */
function endSession(draft: DemoState, application: Application, reason: Ending): void {
  (runtimeOf(application).events ??= []).push({ type: reason, at: now() });
  finish(draft, application, "session_ended");
}

/** The moment the paper's time is over. The clock stands still in a pause. */
const deadlineOf = (runtime: Runtime) => Date.parse(runtime.paper?.deadlineAt ?? "") + heldMs(runtime);

/** Why the server closes this paper now, or null while it may go on: the hour
 *  and its grace are over, or a pause has outlasted its two minutes. */
function closing(application: Application): "time_up" | "DEVICE_RECOVERY_TIMED_OUT" | null {
  const runtime = readRuntime(application);
  if (application.assessment.status === "complete" || !runtime.paper?.deadlineAt) return null;
  if (runtime.pause) return Date.now() < graceEnds(runtime.pause.openedAt) ? null : "DEVICE_RECOVERY_TIMED_OUT";
  return Date.now() > deadlineOf(runtime) + GRACE_MS ? "time_up" : null;
}

/** Close the paper when it is time to. True when it did. */
function timeUp(draft: DemoState, application: Application): boolean {
  const why = closing(application);
  if (why === "time_up") finish(draft, application, why);
  else if (why) endSession(draft, application, why);
  return why !== null;
}

/** Close every paper whose time is over, whoever asks for whatever: the
 *  server's own sweep, which needs no page of the candidate's to be open. */
export function closeOverdue(): void {
  if (getState().applications.some(closing)) update((draft) => draft.applications.forEach((application) => timeUp(draft, application)));
}

/** Judge how a coding answer was typed. Typing no hand can do, and a quick answer
 *  after a long wait, are attempts; the rest is for the hiring team to read. */
function typed(runtime: Runtime, id: string, behaviour: AnswerBehaviour | null, final: boolean): WarningOut | null {
  const held = runtime.typing?.[id];
  if (!held) return null;
  const { totals, found } = judgeTyping(held, behaviour, final);
  runtime.typing![id] = totals;
  let warning: WarningOut | null = null;
  if (behaviour && held.fresh) {
    for (const [type, durationMs] of [["FAST_TEXT_ENTRY", fastAnswer(behaviour)], ["QUICK_ANSWER_AFTER_GAP", quickAnswer(behaviour)]] as const) {
      if (durationMs !== null) warning = attempt(runtime, { type, at: now(), durationMs }) ?? warning;
    }
    const uniform = uniformAnswer(behaviour);
    if (uniform !== null) (runtime.events ??= []).push({ type: "UNIFORM_TEXT_ENTRY", at: now(), durationMs: uniform });
  }
  if (found) (runtime.events ??= []).push({ type: found, at: now() });
  return warning;
}

/** The answer as it is stored: the shapes the server accepts, or null for no response. */
function checked(question: PaperEntry, answer: unknown): AnswerPayload | null {
  if (answer === null || answer === undefined) return null;
  const sent = answer as Record<string, unknown>;
  const known = (id: unknown) => question.type !== "coding" && question.options.some((option) => option.id === id);
  if (question.type === "coding") {
    const code = String(sent.code ?? "");
    if (!code.trim()) return null;
    if (typeof sent.code !== "string" || !LANGUAGES.includes(String(sent.language)) || code.length > MAX_CODE) throw refuse(422, SAID.shape);
    return { language: String(sent.language), code };
  }
  if (question.type === "mcq_multi") {
    const ids = sent.selected_option_ids;
    if (!Array.isArray(ids) || !ids.every(known)) throw refuse(422, SAID.shape);
    return ids.length ? { selected_option_ids: [...(ids as string[])].sort() } : null;
  }
  if (!known(sent.selected_option_id)) throw refuse(422, SAID.shape);
  return { selected_option_id: String(sent.selected_option_id) };
}

const PAPER = "/api/v2/assessments/papers/:id";

route("GET", PAPER, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(draft, application);
    const runtime = runtimeOf(application);
    // Nothing is written while a project is unread, and a paper written before
    // it was added is written again, so the questions know every project.
    const held = !runtime.paper?.startedAt && projectsHold(projectsOf(me(draft)));
    if (held) runtime.paper = undefined;
    const paper = !held && !runtime.paper && isMatched(draft, application) && application.assessment.status !== "complete" ? writePaper(draft, application) : null;
    if (paper) {
      runtime.paper = {
        paper,
        readyAt: new Date(Date.now() + PREPARING_MS).toISOString(),
        startedAt: null,
        deadlineAt: null,
        finishedAt: null,
        submitReason: null,
        answers: {},
        submitted: [],
        reached: 0,
        pending: null,
      };
    }
    timeUp(draft, application);
    return view(draft, application);
  })
);

route("POST", `${PAPER}/start`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(draft, application);
    const runtime = runtimeOf(application);
    if (timeUp(draft, application)) return view(draft, application);
    if (!runtime.paper?.startedAt && application.assessment.status !== "complete") {
      needReportToStart(draft, findJob(draft, application.jobId), application.id);
    }
    if (view(draft, application).state !== "ready") return view(draft, application);
    if (!runtime.sessionId) throw refuse(409, "Agree to the rules and check your camera and microphone before you start.");
    const record = runtime.paper as PaperRecord;
    record.startedAt = now();
    record.deadlineAt = new Date(Date.now() + MINUTES * 60_000).toISOString();
    application.assessment.status = "in progress";
    return view(draft, application);
  })
);

route("GET", `${PAPER}/questions/:qid`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    if (timeUp(draft, application) || application.assessment.status === "complete") return view(draft, application);
    const { paper, record } = mustHave(application);
    const place = statuses(paper, record).get(params.qid);
    if (!place) throw refuse(404, SAID.notFound);
    if (place === "submitted") throw refuse(409, SAID.already);
    if (place !== "marked" && place !== "current") throw refuse(409, SAID.notOpen);
    record.pending = place === "marked" ? params.qid : null;
    return view(draft, application);
  })
);

route("PUT", `${PAPER}/questions/:qid`, ({ params, body }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    if (timeUp(draft, application) || application.assessment.status === "complete") return view(draft, application);
    const { paper, record } = mustHave(application);
    const question = paper.questions.find((item) => item.id === params.qid);
    if (!question) throw refuse(404, SAID.notFound);
    const sent = (body ?? {}) as { answer?: unknown; action?: PaperAction; behaviour?: AnswerBehaviour };
    if (!["submit", "mark", "save"].includes(sent.action ?? "")) throw refuse(422, "Submit the answer, mark it for later or save it.");
    const answer = checked(question, sent.answer);
    const place = statuses(paper, record).get(question.id);
    if (place === "submitted") {
      // The same answer again is a retry of a call whose reply was lost.
      if (JSON.stringify(record.answers[question.id]) === JSON.stringify(answer)) return view(draft, application);
      throw refuse(409, SAID.already);
    }
    if (place !== "current" && place !== "marked") throw refuse(409, SAID.notOpen);

    const runtime = runtimeOf(application);
    if (question.type === "coding") {
      const code = (from: AnswerPayload | null | undefined) => (from && "code" in from ? from.code : null);
      (runtime.typing ??= {})[question.id] = countNewText(runtime.typing?.[question.id], code(record.answers[question.id]) ?? "", code(answer) ?? "");
    }
    if (sent.action === "save") {
      record.answers[question.id] = answer;
      return view(draft, application);
    }
    const submitted = sent.action === "submit";
    if (submitted && !answer) throw refuse(422, SAID.needed);
    const warning = typed(runtime, question.id, sent.behaviour ?? null, submitted);
    record.answers[question.id] = answer;
    if (submitted) record.submitted.push(question.id);
    moveOn(paper, record, question, place, submitted);
    return { ...view(draft, application), warning };
  })
);

route("POST", `${PAPER}/submit`, ({ params, body }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    if (timeUp(draft, application) || application.assessment.status === "complete") return view(draft, application);
    mustHave(application);
    if ((body as { confirm?: unknown } | undefined)?.confirm !== true) throw refuse(422, "Confirm that you want to hand in the paper.");
    finish(draft, application, Date.now() < deadlineOf(readRuntime(application)) ? "candidate" : "time_up");
    return view(draft, application);
  })
);

// ── Monitoring: attempts earn warnings, a lost device stops the clock ───────

/** Record an event that may be an attempt. The first three attempts earn a
 *  warning each; the paper is never stopped for them. */
function attempt(runtime: Runtime, event: MonitoringEvent): WarningOut | null {
  const events = (runtime.events ??= []);
  events.push(event);
  if (!isAttempt(event)) return null;
  // Leaving full screen by switching tab is one act.
  if (runtime.warning && Date.now() - Date.parse(runtime.warning.at) < SAME_ACT_MS) {
    event.note = "repeat";
    return null;
  }
  const number = warningsUsed(events) + 1;
  if (number > MAX_WARNINGS) return null;
  event.warning = number;
  // An earlier warning nobody closed is settled first; a pause already holds the clock.
  if (!runtime.pause) resume(runtime);
  runtime.warning = { at: now(), open: !runtime.pause };
  return warningFor(event.type, number);
}

/** A camera or microphone that stopped, or came back. True when the session ends for it. */
function device(runtime: Runtime, event: MonitoringEvent): boolean {
  const events = (runtime.events ??= []);
  events.push(event);
  if (event.type === "DEVICE_RECOVERED") {
    if (runtime.pause) Object.assign(event, { note: "resumed", durationMs: resume(runtime) });
    return false;
  }
  if (runtime.pause) {
    event.note = "repeat";
    return false;
  }
  if ((runtime.pausesUsed ?? 0) >= MAX_PAUSES) return true;
  resume(runtime);
  event.note = "paused";
  runtime.pause = { openedAt: now(), type: event.type };
  runtime.pausesUsed = (runtime.pausesUsed ?? 0) + 1;
  return false;
}

interface Sent {
  event_type?: string;
  occurred_at?: string;
  duration_ms?: number | null;
  metadata?: { action?: string };
}

/** What the monitoring session is told, after the events it sent. */
function monitored(sid: string, events: Sent[]) {
  return change((draft) => {
    const application = myApplication(draft, linkOf(sid));
    const runtime = runtimeOf(application);
    let warning: WarningOut | null = null;
    if (runtime.pause) timeUp(draft, application);
    // A session that has already ended says so again, with the same reason.
    let ended = (runtime.events?.find(({ type }) => type in ENDINGS)?.type ?? null) as Ending | null;
    for (const { event_type = "", occurred_at, duration_ms, metadata } of application.assessment.status === "complete" ? [] : events) {
      const event: MonitoringEvent = { type: event_type, at: occurred_at ?? now(), durationMs: duration_ms, action: metadata?.action };
      if (event_type === "INTEGRITY_CHECK_FAILED") ended = "INTEGRITY_CHECK_FAILED";
      else if (LOSSES[event_type] || event_type === "DEVICE_RECOVERED") {
        if (device(runtime, event)) ended = "DEVICE_PAUSE_LIMIT_EXCEEDED";
      } else warning = attempt(runtime, event) ?? warning;
      if (ended) {
        endSession(draft, application, ended);
        break;
      }
    }
    return {
      status: ended ? "terminated" : "active",
      warnings_used: warningsUsed(runtime.events),
      warning,
      termination: ended ? { reason_code: ended, message: ENDINGS[ended] } : null,
      pause: pauseState(runtime),
    };
  });
}

route("POST", `${PROCTORING}/sessions/:sid/events`, ({ params, body }) => {
  const events = (body as { events?: Sent[] } | undefined)?.events ?? [];
  return { ...monitored(params.sid, events), accepted: events.length, max_warnings: MAX_WARNINGS };
});
route("POST", `${PROCTORING}/sessions/:sid/heartbeat`, ({ params }) => {
  // A lost connection is a silence: it is told in the report and stops no clock.
  change((draft) => {
    const application = myApplication(draft, linkOf(params.sid));
    const runtime = runtimeOf(application);
    const heard = runtime.heardAt ?? now();
    const silent = Date.now() - Date.parse(heard);
    if (application.assessment.status !== "complete") {
      if (silent > SILENCE_MS) (runtime.events ??= []).push({ type: "MONITORING_INTERRUPTED", at: heard, durationMs: silent });
      runtime.heardAt = now();
    }
  });
  const { status, warnings_used, termination, pause } = monitored(params.sid, []);
  return { status, warnings_used, termination, pause, server_time: now(), interval_seconds: CONFIG.heartbeat_interval_seconds };
});
/** The candidate closed the warning: the clock runs again. */
route("POST", `${PROCTORING}/sessions/:sid/warnings/ack`, ({ params }) =>
  change((draft) => {
    const runtime = runtimeOf(myApplication(draft, linkOf(params.sid)));
    const resumed = Boolean(runtime.warning?.open);
    if (resumed && !runtime.pause) resume(runtime);
    return { resumed };
  })
);
