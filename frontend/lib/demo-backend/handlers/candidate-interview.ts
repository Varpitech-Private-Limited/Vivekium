// The AI interview, answered the way the server answers it
// (docs/architecture/AI_INTERVIEW_DESIGN.md section 5): readiness, start, one
// answer a turn with at most one follow-up or redirect, a warning for abuse or
// an attempt to manipulate the AI, one 60 minute clock that stops while the
// next question is prepared, and an interview that ends itself at the hour.
//
// Voice: the demo offers no microphone (`voice_input_available` is false), so
// its page hides the mic, and the stream route refuses. The product's own run
// covers speaking an answer.
import { findJob, finishAssessment } from "@/lib/demo-sim/actions";
import { isMatched } from "@/lib/demo-sim/evaluation";
import { inputsFor, setupOf } from "@/lib/demo-sim/hiring";
import {
  inspect,
  interviewRecord,
  partlyQuestion,
  MINUTES,
  readInterview,
  SAYS,
  writeInterview,
  type AnswerRecord,
  type DemoInterview,
  type InterviewQuestion,
  type Label,
} from "@/lib/demo-sim/interview";
import { getState, update } from "@/lib/demo-sim/store";
import type { Application, DemoState } from "@/lib/demo-sim/types";
import { needReportToStart } from "@/lib/demo-sim/workspace";
import type { AnswerBehaviour } from "@/lib/assessment/contracts";
import type { WarningOut } from "@/lib/proctoring/api";
import { projectsHold, projectsOf } from "../project-reading";
import { refuse, reply, route } from "../router";
import { ENDINGS, fastAnswer, isAttempt, MAX_WARNINGS, quickAnswer, SAME_ACT_MS, SILENCE_MS, uniformAnswer, WARNING_HOLD_MS, warningFor, warningsUsed, type Ending, type MonitoringEvent } from "../proctoring";
import { CONFIG, conversationId, linkOf, NO_PAUSE, PROCTORING, readRuntime, ready, restartIfOlder, runtimeOf, type Runtime } from "./candidate-assessment";
import { change, me, myApplication, now } from "./candidate-common";
import { startRefusal } from "./jobs-shared";

type Speaker = "ai" | "candidate";
type Kind = "question" | "follow_up" | "redirect" | "warning" | "answer" | "notice";
type TurnKind = "main" | "follow_up" | "redirect";

/** One candidate's interview, kept with the application so the report can be read from it. */
export interface InterviewRun {
  interview: DemoInterview;
  /** When the prepared questions are written; the demo takes a moment. */
  readyAt: string;
  startedAt: string | null;
  /** The hour, moved on by every pause that has closed. */
  deadlineAt: string | null;
  finishedAt: string | null;
  endReason: "completed" | "time_up" | "terminated" | null;
  turnSeq: number;
  /** The main question being answered, 1 to the total. */
  position: number;
  turnKind: TurnKind;
  messages: { speaker: Speaker; kind: Kind; text: string }[];
  answers: Record<number, AnswerRecord>;
  draft: string | null;
  /** The next question is being written: the clock stands still until it is. The demo waits once. */
  waiting: { since: string; until: string } | null;
  waited: boolean;
}

const PREPARING_MS = 4_000;
const WRITING_MS = 4_000;
/** How long after the hour an answer sent in time may still arrive. */
export const GRACE_MS = 5_000;
const MAX_ANSWER = 5_000;

/** The server's own sentences. */
export const SAID = {
  preparing: "Your interview is being prepared. This takes a moment.",
  unmatched:
    "The company has one more step to complete before your questions can be written. There is nothing you need to do. Your invitation stays open and the clock has not started.",
  ready: "Your interview is ready. It runs on one clock and ends when what the job needs has been covered or the time is over.",
  inProgress: "Your interview has started. Carry on from the question you are on.",
  finished: "Your interview is complete. Your answers are with the hiring team.",
  noCheck: "Finish the system check before you start the interview.",
  stale: "That answer was for an earlier turn. The interview shows where you are now.",
  waiting: "The next question is being prepared. It will appear in a moment.",
  empty: "Write an answer before you send it.",
  tooLong: "Your answer is too long. Shorten it and send it again.",
  voice: "Voice is not available for this interview. Type your answer.",
};

export const interviewOf = (application: Application): InterviewRun | null => readRuntime(application).interview ?? null;

/** The interview this person gets for this job, from what the job and the person have on record now. */
export function writeFor(state: DemoState, application: Application): DemoInterview | null {
  const { job, setup } = inputsFor(state, application);
  if (!job) return null;
  return writeInterview(setup, setup.grade, me(state).profile);
}

/** How long the clock has been held right now: for the next question, or for an open warning (thirty seconds at most). */
function heldMs(run: InterviewRun, { warning }: Runtime): number {
  if (run.waiting) return Date.now() - Date.parse(run.waiting.since);
  return warning?.open ? Math.min(WARNING_HOLD_MS, Date.now() - Date.parse(warning.at)) : 0;
}

/** Close an open warning hold, giving its time back to the clock. */
function resume(runtime: Runtime): void {
  const run = runtime.interview;
  if (run?.deadlineAt && runtime.warning?.open && !run.waiting) {
    run.deadlineAt = new Date(Date.parse(run.deadlineAt) + heldMs(run, runtime)).toISOString();
  }
  if (runtime.warning) runtime.warning.open = false;
}

const deadlineOf = (run: InterviewRun, runtime: Runtime) => Date.parse(run.deadlineAt ?? "") + heldMs(run, runtime);
const ai = (run: InterviewRun, kind: Kind, text: string) => run.messages.push({ speaker: "ai", kind, text });
const questionAt = (run: InterviewRun, position: number) => run.interview.questions[position - 1];

/** The written question has arrived: the wait ends and its time goes back to the clock. */
function settle(run: InterviewRun): void {
  if (!run.waiting || Date.now() < Date.parse(run.waiting.until)) return;
  run.deadlineAt = new Date(Date.parse(run.deadlineAt ?? now()) + (Date.parse(run.waiting.until) - Date.parse(run.waiting.since))).toISOString();
  run.waiting = null;
  ai(run, "question", questionAt(run, run.position).text);
}

/** Show the next main question, or wait while it is written the first time one is needed live. */
function nextQuestion(run: InterviewRun): void {
  run.turnKind = "main";
  const question = questionAt(run, run.position);
  if (!question.prepared && !run.waited) {
    run.waited = true;
    run.waiting = { since: now(), until: new Date(Date.now() + WRITING_MS).toISOString() };
    return;
  }
  ai(run, "question", question.text);
}

/**
 * How much of what the job needs the answers so far covered, one line for the
 * Must-haves and one for the rest, as "Must-have needs: 3 of 5 covered". A need
 * counts once its question has an answer.
 */
export function coverageOf(run: InterviewRun, done: boolean): { label: string; covered: number; total: number }[] {
  const needs = new Map(run.interview.questions.map((question) => [question.need, question.must]));
  const answered = new Set(run.interview.questions.filter(({ position }) => done || run.answers[position]).map(({ need }) => need));
  const line = (label: string, must: boolean) => {
    const own = [...needs].filter(([, isMust]) => isMust === must).map(([need]) => need);
    return { label, covered: own.filter((need) => answered.has(need)).length, total: own.length };
  };
  return [line("Must-have needs", true), line("Other needs", false)].filter(({ total }) => total > 0);
}

/**
 * After every need has had its question: one more question for each need whose
 * answer was only partly there (it needed the extra turn and still came short
 * or off the point). Each need gets at most one. None left: the interview ends.
 */
function partlyNeeds(run: InterviewRun): InterviewQuestion[] {
  const asked = new Set(run.interview.questions.filter(({ slot }) => slot === "partly").map(({ need }) => need));
  return run.interview.questions.filter((question) => {
    const said = run.answers[question.position];
    if (question.slot === "partly" || asked.has(question.need) || !said?.extra) return false;
    return inspect(said.extra, question) !== "substantive";
  });
}

function view(state: DemoState, application: Application) {
  const run = interviewOf(application);
  if (!run) throw refuse(409, SAID.preparing);
  const runtime = readRuntime(application);
  const done = application.assessment.status === "complete";
  const number = Math.min(run.position, run.interview.questions.length);
  const coverage = coverageOf(run, done);
  const paused = Boolean(run.waiting) || (Boolean(runtime.warning?.open) && heldMs(run, runtime) < WARNING_HOLD_MS);
  const deadline = run.deadlineAt ? deadlineOf(run, runtime) : null;
  return {
    conversation_id: conversationId(application.id),
    status: run.endReason === "terminated" ? "terminated" : done ? "completed" : "active",
    question_number: number,
    progress_label: coverage.map(({ label, covered, total }) => `${label}: ${covered} of ${total} covered`).join(". "),
    coverage_progress: coverage,
    turn_timing: null,
    turn_seq: run.turnSeq,
    turn_kind: run.turnKind,
    waiting: Boolean(run.waiting) && !done,
    messages: run.messages,
    draft: run.draft,
    clock: {
      deadline_at: deadline === null ? null : new Date(deadline).toISOString(),
      server_now: now(),
      remaining_seconds: deadline === null || done ? 0 : Math.max(0, Math.ceil((deadline - Date.now()) / 1000)),
      paused: paused && !done,
      pause_reason: done ? null : run.waiting ? "generation" : paused ? "warning" : null,
    },
    voice_input_available: false,
    termination_message: run.endReason === "terminated" ? ENDINGS.INTEGRITY_CHECK_FAILED : null,
  };
}

/** End the interview once: the answers become the assessment's own record. */
function finish(draft: DemoState, application: Application, reason: "completed" | "time_up" | "terminated"): void {
  const run = interviewOf(application);
  if (!run || application.assessment.status === "complete") return;
  const runtime = runtimeOf(application);
  resume(runtime);
  run.waiting = null;
  run.finishedAt = now();
  run.endReason = reason;
  if (reason !== "terminated") ai(run, "notice", reason === "completed" ? SAYS.finished : SAYS.time_up);
  application.assessment.joinStay ??= {};
  application.assessment.turns = run.interview.questions.flatMap((question) => {
    const answer = run.answers[question.position];
    return [
      { kind: "main" as const, question: question.text, answer: answer?.main ?? "Not answered." },
      ...(answer?.extra !== undefined ? [{ kind: "followup" as const, question: answer.extraKind === "redirect" ? SAYS.redirect : SAYS.follow_up, answer: answer.extra }] : []),
    ];
  });
  const reading = readInterview(run.interview, run.answers, inputsFor(draft, application).setup.skills.must);
  // An interview that the monitoring ended uses no report.
  finishAssessment(draft, application.id, interviewRecord(reading), reason !== "terminated");
}

/** Why the server closes this interview now, or null while it may go on. */
function closing(application: Application): "time_up" | null {
  const runtime = readRuntime(application);
  const run = runtime.interview;
  if (application.assessment.status === "complete" || !run?.deadlineAt || run.waiting) return null;
  return Date.now() > deadlineOf(run, runtime) + GRACE_MS ? "time_up" : null;
}

/** Close the interview when its hour is over. True when it did. */
function timeUp(draft: DemoState, application: Application): boolean {
  const why = closing(application);
  if (why) finish(draft, application, why);
  return why !== null;
}

/** Close every interview whose time is over, whoever asks for whatever: the
 *  server's own sweep, which needs no page of the candidate's to be open. */
export function closeOverdue(): void {
  if (getState().applications.some(closing)) update((draft) => draft.applications.forEach((application) => timeUp(draft, application)));
}

// ── Readiness and start ─────────────────────────────────────────────────────

type Readiness = { state: "preparing" | "waiting_projects" | "waiting_company" | "ready" | "in_progress" | "finished" | "failed"; message: string };

function readiness(draft: DemoState, application: Application): Readiness {
  const runtime = runtimeOf(application);
  if (application.assessment.status === "complete") return { state: "finished", message: SAID.finished };
  if (runtime.interview?.startedAt) return { state: "in_progress", message: SAID.inProgress };
  // Nothing is written while a project is unread, and an interview written before it was added is written again.
  const hold = projectsHold(projectsOf(me(draft)));
  if (hold) {
    runtime.interview = undefined;
    return { state: "waiting_projects", message: hold };
  }
  if (!isMatched(draft, application)) return { state: "waiting_company", message: SAID.unmatched };
  if (!runtime.interview) {
    const interview = writeFor(draft, application);
    if (!interview) throw refuse(404, "This job is no longer available.");
    runtime.interview = {
      interview,
      readyAt: new Date(Date.now() + PREPARING_MS).toISOString(),
      startedAt: null,
      deadlineAt: null,
      finishedAt: null,
      endReason: null,
      turnSeq: 0,
      position: 1,
      turnKind: "main",
      messages: [],
      answers: {},
      draft: null,
      waiting: null,
      waited: false,
    };
  }
  if (Date.now() < Date.parse(runtime.interview.readyAt)) return { state: "preparing", message: SAID.preparing };
  return { state: "ready", message: SAID.ready };
}

const LINKS = "/api/v2/assessments/conversations/links/:id";

route("GET", `${LINKS}/readiness`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(draft, application);
    restartIfOlder(application);
    timeUp(draft, application);
    return readiness(draft, application);
  }),
);

route("POST", `${LINKS}/start`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(draft, application);
    restartIfOlder(application);
    const run = interviewOf(application);
    // Asked again while it runs: where it stands now, also while the next question is written.
    if (run?.startedAt) {
      if (!timeUp(draft, application)) settle(run);
      return view(draft, application);
    }
    const now_ = readiness(draft, application);
    if (now_.state !== "ready") throw refuse(409, now_.message);
    const runtime = runtimeOf(application);
    // Nothing begins on a held, closed or expired job; an interview already started may finish.
    const refused = startRefusal(setupOf(draft, application.jobId));
    if (refused) throw refuse(409, refused);
    if (!runtime.sessionId) throw refuse(409, SAID.noCheck);
    needReportToStart(draft, findJob(draft, application.jobId), application.id);
    const started = runtime.interview as InterviewRun;
    started.startedAt = now();
    // Extra time the employer allowed before the start lengthens the one clock.
    started.deadlineAt = new Date(Date.now() + (MINUTES + (application.assessment.extraMinutes ?? 0)) * 60_000).toISOString();
    application.assessment.status = "in progress";
    ai(started, "notice", SAYS.greeting);
    nextQuestion(started);
    return view(draft, application);
  }),
);

// ── One turn ────────────────────────────────────────────────────────────────

const CONVERSATION = "/api/v2/assessments/conversations/:cid";

function running(draft: DemoState, cid: string): { application: Application; run: InterviewRun } {
  const application = myApplication(draft, linkOf(cid));
  ready(draft, application);
  const run = interviewOf(application);
  if (!run?.startedAt) throw refuse(409, "This interview has not started yet.");
  return { application, run };
}

/** Record a confirmed violation as the server does: a label, a proctoring event, a fixed warning. */
function violation(runtime: Runtime, run: InterviewRun, label: Label): void {
  (runtime.events ??= []).push({ type: label === "abusive" ? "ABUSIVE_INPUT" : "PROMPT_INJECTION_ATTEMPT", at: now() });
  ai(run, "warning", label === "abusive" ? SAYS.abusive : SAYS.injection);
}

/** Typed answers only: a voice answer never feeds the typing rules. */
function typing(runtime: Runtime, behaviour: AnswerBehaviour | undefined): void {
  if (!behaviour) return;
  const events = (runtime.events ??= []);
  for (const [type, durationMs] of [["FAST_TEXT_ENTRY", fastAnswer(behaviour)], ["QUICK_ANSWER_AFTER_GAP", quickAnswer(behaviour)], ["UNIFORM_TEXT_ENTRY", uniformAnswer(behaviour)]] as const) {
    if (durationMs !== null) events.push({ type, at: now(), durationMs });
  }
}

route("POST", `${CONVERSATION}/respond`, ({ params, body }) =>
  change((draft) => {
    const { application, run } = running(draft, params.cid);
    if (timeUp(draft, application) || application.assessment.status === "complete") return view(draft, application);
    settle(run);
    const sent = (body ?? {}) as { turn_seq?: unknown; answer?: unknown; input?: unknown; behaviour?: AnswerBehaviour };
    const answer = typeof sent.answer === "string" ? sent.answer.trim() : "";
    // The same answer again is a retry of a call whose reply was lost.
    const last = run.messages.findLast((message) => message.speaker === "candidate");
    if (sent.turn_seq === run.turnSeq - 1 && last?.text === answer) return view(draft, application);
    if (sent.turn_seq !== run.turnSeq) throw refuse(409, SAID.stale);
    if (run.waiting) throw refuse(409, SAID.waiting);
    if (!answer) throw refuse(422, SAID.empty);
    if (answer.length > MAX_ANSWER) throw refuse(422, SAID.tooLong);
    const input = sent.input === "voice" || sent.input === "mixed" ? sent.input : "typed";

    const runtime = runtimeOf(application);
    if (input === "typed") typing(runtime, sent.behaviour);
    const question = questionAt(run, run.position);
    const label = inspect(answer, question);
    run.messages.push({ speaker: "candidate", kind: "answer", text: answer });
    run.turnSeq += 1;
    run.draft = null;
    let moveOn = true;
    if (run.turnKind === "main") {
      run.answers[run.position] = { main: answer, input, labels: [label] };
      if (label === "abusive" || label === "injection") violation(runtime, run, label);
      else if (label === "short" || label === "off_topic") {
        // One extra turn, never two: it does not count towards the total.
        run.turnKind = label === "short" ? "follow_up" : "redirect";
        ai(run, run.turnKind, label === "short" ? SAYS.follow_up : SAYS.redirect);
        moveOn = false;
      }
    } else {
      const held = run.answers[run.position];
      Object.assign(held, { extra: answer, extraKind: run.turnKind, labels: [...held.labels, label] });
      if (label === "abusive" || label === "injection") violation(runtime, run, label);
    }
    if (moveOn) {
      run.position += 1;
      if (run.position > run.interview.questions.length) {
        for (const need of partlyNeeds(run)) run.interview.questions.push(partlyQuestion(need, run.interview.questions.length + 1));
      }
      if (run.position > run.interview.questions.length) finish(draft, application, "completed");
      else nextQuestion(run);
    }
    return view(draft, application);
  }),
);

route("PUT", `${CONVERSATION}/draft`, ({ params, body }) =>
  change((draft) => {
    const { application, run } = running(draft, params.cid);
    if (application.assessment.status === "complete") throw refuse(409, SAID.finished);
    const sent = (body ?? {}) as { turn_seq?: unknown; answer?: unknown };
    if (sent.turn_seq !== run.turnSeq) throw refuse(409, SAID.stale);
    run.draft = typeof sent.answer === "string" ? sent.answer.slice(0, MAX_ANSWER) : null;
    return reply(204);
  }),
);

// The demo streams no voice. A page that asks anyway is told to type.
route("POST", `${CONVERSATION}/voice/stream`, () => {
  throw refuse(404, SAID.voice);
});
route("POST", `${CONVERSATION}/voice/limit`, () => reply(204));

// ── Monitoring: attempts earn warnings; nothing ends the interview but a page that stops answering ──

/** Record an event that may be an attempt. The first three attempts earn a warning each. */
function attempt(runtime: Runtime, event: MonitoringEvent): WarningOut | null {
  const events = (runtime.events ??= []);
  events.push(event);
  if (!isAttempt(event)) return null;
  // Leaving fullscreen by switching tab is one act.
  if (runtime.warning && Date.now() - Date.parse(runtime.warning.at) < SAME_ACT_MS) {
    event.note = "repeat";
    return null;
  }
  const number = warningsUsed(events) + 1;
  if (number > MAX_WARNINGS) return null;
  event.warning = number;
  // An earlier warning nobody closed is settled first.
  resume(runtime);
  runtime.warning = { at: now(), open: true };
  return warningFor(event.type, number);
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
    // A session that has already ended says so again, with the same reason.
    let ended = (runtime.events?.find(({ type }) => type in ENDINGS)?.type ?? null) as Ending | null;
    for (const { event_type = "", occurred_at, duration_ms, metadata } of application.assessment.status === "complete" ? [] : events) {
      const event: MonitoringEvent = { type: event_type, at: occurred_at ?? now(), durationMs: duration_ms, action: metadata?.action };
      if (event_type === "INTEGRITY_CHECK_FAILED") {
        ended = "INTEGRITY_CHECK_FAILED";
        (runtime.events ??= []).push(event);
        finish(draft, application, "terminated");
        break;
      }
      warning = attempt(runtime, event) ?? warning;
    }
    return {
      status: ended ? "terminated" : "active",
      warnings_used: warningsUsed(runtime.events),
      warning,
      termination: ended ? { reason_code: ended, message: ENDINGS[ended] } : null,
      pause: NO_PAUSE,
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
    if (resumed) resume(runtime);
    return { resumed };
  }),
);
