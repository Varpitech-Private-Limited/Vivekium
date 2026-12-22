// The assessment paper, answered the way the server answers it
// (docs/architecture/ASSESSMENT_PAPER_DESIGN.md section 2): one clock that
// starts once, a final submit, a mark that takes a whole linked case with it,
// and a paper that hands itself in when the time is up.
import { findCandidate, finishAssessment, findJob } from "@/lib/demo-sim/actions";
import { setupOf } from "@/lib/demo-sim/hiring";
import type { Application, DemoState } from "@/lib/demo-sim/types";
import type { AnswerPayload } from "@/lib/assessment/contracts";
import type {
  PaperAction,
  PaperItemStatus,
  PaperQuestion,
  PaperSection,
  PaperSectionKey,
  PaperView,
} from "@/lib/assessment/paper";
import { answerText, DEMO_PAPERS, paperFor, paperReport, type DemoPaper, type PaperEntry } from "../content/papers";
import { heldBack, readSkills } from "../content/papers/reading";
import { projectsHold, projectsOf } from "../project-reading";
import { refuse, route } from "../router";
import { CONFIG, graceEnds, linkOf, MAX_PAUSES, pauseState, PROCTORING, readRuntime, ready, runtimeOf } from "./candidate-assessment";
import { change, me, myApplication, now } from "./candidate-common";

/** One candidate's paper: what was answered, kept with the application so the
 *  report can be built from it after it is handed in. */
export interface PaperRecord {
  key: string;
  /** When the questions are ready; the demo takes a moment to write them. */
  readyAt: string;
  startedAt: string | null;
  deadlineAt: string | null;
  finishedAt: string | null;
  submitReason: PaperView["submit_reason"];
  /** By question id: the submitted answer, or the choice kept so far. */
  answers: Record<string, AnswerPayload | null>;
  submitted: string[];
  /** Question ids, or a case id for a whole linked case. */
  marked: string[];
}

const MINUTES = 60;
const PREPARING_MS = 4_000;
const MAX_CODE = 20_000;
const LABELS: Record<PaperSectionKey, string> = { conceptual: "Conceptual", case_study: "Case study", coding: "Coding" };
const PREPARING = "Your questions are being written for this job and this level.";
const NOT_OPEN = "That question is not open. Here is where you are now.";
const ALREADY = "That question has already been submitted. A submitted answer is final.";

/** The paper an application holds, for the report. Null before it is begun. */
export function paperOf(application: Application): { paper: DemoPaper; record: PaperRecord } | null {
  const record = readRuntime(application).paper;
  return record ? { paper: DEMO_PAPERS[record.key], record } : null;
}

function mustHave(application: Application): { paper: DemoPaper; record: PaperRecord } {
  const held = paperOf(application);
  if (!held || !held.record.startedAt) throw refuse(409, "Start the assessment first.");
  return held;
}

/** What a question is marked under: its own id, or its whole case. */
const markOf = (paper: DemoPaper, question: PaperEntry) =>
  question.caseId && paper.cases.find((item) => item.id === question.caseId)!.parts > 1 ? question.caseId : question.id;

/** Every question's place in the paper, worked out from what was answered. */
function statuses(paper: DemoPaper, record: PaperRecord): Map<string, PaperItemStatus> {
  const out = new Map<string, PaperItemStatus>();
  const opened = new Set<string>();
  let current: string | null = null;
  for (const question of paper.questions) {
    const group = markOf(paper, question);
    if (record.submitted.includes(question.id)) out.set(question.id, "submitted");
    else if (opened.has(group)) out.set(question.id, "locked");
    else if (record.marked.includes(group)) {
      out.set(question.id, "marked");
      opened.add(group);
    } else if (current === null) {
      out.set(question.id, "current");
      current = question.id;
      opened.add(group);
    } else out.set(question.id, "unseen");
  }
  return out;
}

const withStatus = (paper: DemoPaper, places: Map<string, PaperItemStatus>, wanted: PaperItemStatus) =>
  paper.questions.find((question) => places.get(question.id) === wanted) ?? null;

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
            language: question.language,
            language_options: question.languages,
            starter_code: question.starter,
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

function sectionsOf(paper: DemoPaper): PaperSection[] {
  return (Object.keys(LABELS) as PaperSectionKey[])
    .map((key) => ({ key, label: LABELS[key], count: paper.questions.filter((question) => question.section === key).length }))
    .filter((section) => section.count > 0);
}

function view(state: DemoState, application: Application, shownId?: string): PaperView {
  const job = findJob(state, application.jobId);
  if (!job) throw refuse(404, "This job is no longer available.");
  const level = setupOf(state, job.id).grade;
  const held = paperOf(application);
  const paper = held?.paper ?? paperFor(job, level);
  const record = held?.record;
  const { pause } = readRuntime(application);
  const base: PaperView = {
    state: "preparing",
    message: null,
    job_title: job.title,
    level,
    minutes: MINUTES,
    server_now: now(),
    deadline_at: null,
    remaining_seconds: null,
    paused: Boolean(pause),
    sections: sectionsOf(paper),
    items: [],
    question: null,
    marked_count: 0,
    submitted_count: record?.submitted.length ?? 0,
    submit_reason: null,
  };
  if (application.assessment.status === "complete") {
    return { ...base, state: "finished", submit_reason: record?.submitReason ?? "candidate" };
  }
  const hold = record?.startedAt ? null : projectsHold(projectsOf(me(state)));
  if (hold) return { ...base, state: "waiting_projects", message: hold };
  if (!record || Date.now() < Date.parse(record.readyAt)) return { ...base, message: PREPARING };
  if (!record.startedAt || !record.deadlineAt) return { ...base, state: "ready" };

  const places = statuses(paper, record);
  const shown = shownId ? paper.questions.find((question) => question.id === shownId) : withStatus(paper, places, "current");
  const place = shown && places.get(shown.id);
  return {
    ...base,
    state: "in_progress",
    deadline_at: record.deadlineAt,
    remaining_seconds: Math.max(0, Math.ceil((Date.parse(record.deadlineAt) - (pause ? Date.parse(pause.openedAt) : Date.now())) / 1000)),
    items: paper.questions.map((question) => ({
      id: question.id,
      number: question.number,
      section: question.section,
      case_id: markOf(paper, question) === question.caseId ? question.caseId : null,
      case_part: markOf(paper, question) === question.caseId ? question.casePart : null,
      status: places.get(question.id) as PaperItemStatus,
    })),
    question: shown && (place === "current" || place === "marked") ? candidateView(paper, shown, record, place) : null,
    marked_count: [...places.values()].filter((status) => status === "marked").length,
  };
}

/** End the paper once: the answers become the assessment's own record. */
function finish(draft: DemoState, application: Application, reason: NonNullable<PaperView["submit_reason"]>): void {
  const held = paperOf(application);
  if (!held) return;
  const { paper, record } = held;
  runtimeOf(application).pause = null;
  record.finishedAt = now();
  record.submitReason = reason;
  application.assessment.joinStay ??= {};
  application.assessment.turns = paper.questions.map((question) => ({
    topic: question.topic,
    kind: "main",
    question: question.prompt,
    answer: answerText(question, record.answers[question.id] ?? null) || "Not answered.",
  }));
  const { must } = setupOf(draft, application.jobId).skills;
  const needed = readSkills(paper, record.answers, must, "work", findCandidate(draft, application.candidateId)?.profile);
  finishAssessment(draft, application.id, heldBack(paperReport(paper, record.answers), needed));
}

/** Hand the paper in when its time has gone, or when a pause has outlasted
 *  its two minutes. True when it did. The clock stands still in a pause. */
function timeUp(draft: DemoState, application: Application): boolean {
  const { paper, pause } = readRuntime(application);
  const deadline = paper?.deadlineAt;
  if (pause && application.assessment.status !== "complete") {
    if (Date.now() < graceEnds(pause.openedAt)) return false;
    finish(draft, application, "session_ended");
    return true;
  }
  if (application.assessment.status === "complete" || !deadline || Date.now() < Date.parse(deadline)) return false;
  finish(draft, application, "time_up");
  return true;
}

/** The same shapes the server accepts, and nothing else. */
function checked(question: PaperEntry, answer: unknown): AnswerPayload | null {
  if (answer === null || answer === undefined) return null;
  const sent = answer as Record<string, unknown>;
  const known = (id: unknown) => question.type !== "coding" && question.options.some((option) => option.id === id);
  if (question.type === "coding") {
    if (typeof sent.code !== "string" || !question.languages.includes(String(sent.language))) throw refuse(422, "Send your code with its language.");
    if (sent.code.length > MAX_CODE) throw refuse(422, "Your code is longer than this question allows. Shorten it and try again.");
    return { language: String(sent.language), code: sent.code };
  }
  if (question.type === "mcq_multi") {
    const ids = sent.selected_option_ids;
    if (!Array.isArray(ids) || ids.length === 0 || !ids.every(known)) throw refuse(422, "Choose from the answers shown.");
    return { selected_option_ids: ids as string[] };
  }
  if (!known(sent.selected_option_id)) throw refuse(422, "Choose one of the answers shown.");
  return { selected_option_id: String(sent.selected_option_id) };
}

const PAPER = "/api/v2/assessments/papers/:id";

route("GET", PAPER, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(application);
    const runtime = runtimeOf(application);
    const job = findJob(draft, application.jobId);
    // Nothing is written while a project is unread, and a paper written before
    // it was added is written again, so the questions know every project.
    const held = !runtime.paper?.startedAt && projectsHold(projectsOf(me(draft)));
    if (held) runtime.paper = undefined;
    if (!held && !runtime.paper && job && application.assessment.status !== "complete") {
      runtime.paper = {
        key: paperFor(job, setupOf(draft, job.id).grade).key,
        readyAt: new Date(Date.now() + PREPARING_MS).toISOString(),
        startedAt: null,
        deadlineAt: null,
        finishedAt: null,
        submitReason: null,
        answers: {},
        submitted: [],
        marked: [],
      };
    }
    timeUp(draft, application);
    return view(draft, application);
  })
);

route("POST", `${PAPER}/start`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(application);
    const runtime = runtimeOf(application);
    if (timeUp(draft, application) || view(draft, application).state !== "ready") return view(draft, application);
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
    if (!place) throw refuse(404, "Not found");
    if (place === "submitted") throw refuse(409, ALREADY);
    if (place !== "marked" && place !== "current") throw refuse(409, NOT_OPEN);
    return view(draft, application, params.qid);
  })
);

route("PUT", `${PAPER}/questions/:qid`, ({ params, body }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    if (timeUp(draft, application) || application.assessment.status === "complete") return view(draft, application);
    const { paper, record } = mustHave(application);
    const question = paper.questions.find((item) => item.id === params.qid);
    if (!question) throw refuse(404, "Not found");
    const sent = (body ?? {}) as { answer?: unknown; action?: PaperAction };
    const answer = checked(question, sent.answer);
    const place = statuses(paper, record).get(question.id);
    if (place === "submitted") {
      // The same answer again is a retry of a call whose reply was lost.
      if (JSON.stringify(record.answers[question.id]) === JSON.stringify(answer)) return view(draft, application);
      throw refuse(409, ALREADY);
    }
    if (place !== "current" && place !== "marked") throw refuse(409, NOT_OPEN);

    if (sent.action === "save") {
      record.answers[question.id] = answer;
      return view(draft, application, question.id);
    }
    const group = markOf(paper, question);
    if (sent.action === "mark") {
      record.answers[question.id] = answer;
      if (!record.marked.includes(group)) record.marked.push(group);
      return view(draft, application);
    }
    if (sent.action !== "submit") throw refuse(422, "Submit the answer, mark it for later or save it.");
    if (!answer) throw refuse(422, "Choose or write an answer before you submit it.");
    record.answers[question.id] = answer;
    record.submitted.push(question.id);
    // A marked case stays marked until its last part is in, and its next part
    // is what opens now.
    const next = paper.questions.find((item) => markOf(paper, item) === group && !record.submitted.includes(item.id));
    if (!next) record.marked = record.marked.filter((item) => item !== group);
    return view(draft, application, place === "marked" ? next?.id : undefined);
  })
);

route("POST", `${PAPER}/submit`, ({ params, body }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    if (timeUp(draft, application) || application.assessment.status === "complete") return view(draft, application);
    if ((body as { confirm?: unknown } | undefined)?.confirm !== true) throw refuse(422, "Confirm that you want to hand in the paper.");
    finish(draft, application, "candidate");
    return view(draft, application);
  })
);

// ── Monitoring: a camera or microphone that stops, stops the clock ─────────

const LOSSES: Record<string, "camera" | "microphone"> = {
  CAMERA_PERMISSION_LOST: "camera",
  CAMERA_STREAM_FAILED: "camera",
  MIC_PERMISSION_LOST: "microphone",
  MIC_STREAM_FAILED: "microphone",
};
const SAVED = " Your answers up to this point have been saved, and the hiring team has been told why the assessment ended.";
const ENDINGS = {
  DEVICE_PAUSE_LIMIT_EXCEEDED: "Your assessment has ended because your camera or microphone stopped again after every pause allowed had been used.",
  DEVICE_RECOVERY_TIMED_OUT: "Your assessment has ended because your camera or microphone was not working again within the time allowed.",
};

/** What the monitoring session is told, after the events it sent. */
function monitored(sid: string, events: { event_type?: string; occurred_at?: string }[]) {
  return change((draft) => {
    const application = myApplication(draft, linkOf(sid));
    const runtime = runtimeOf(application);
    let ended: keyof typeof ENDINGS | null = null;
    // Kept for the report's proctoring section.
    if (events.length && application.assessment.status !== "complete") {
      runtime.events = [...(runtime.events ?? []), ...events.map(({ event_type = "", occurred_at }) => ({ type: event_type, at: occurred_at ?? now() }))];
    }
    if (runtime.pause && timeUp(draft, application)) ended = "DEVICE_RECOVERY_TIMED_OUT";
    for (const { event_type = "" } of application.assessment.status === "complete" ? [] : events) {
      const used = runtime.pausesUsed ?? 0;
      if (LOSSES[event_type] && !runtime.pause) {
        if (used >= MAX_PAUSES) {
          finish(draft, application, "session_ended");
          ended = "DEVICE_PAUSE_LIMIT_EXCEEDED";
          break;
        }
        runtime.pause = { openedAt: now(), device: LOSSES[event_type] };
        runtime.pausesUsed = used + 1;
      } else if (event_type === "DEVICE_RECOVERED" && runtime.pause) {
        const lasted = Date.now() - Date.parse(runtime.pause.openedAt);
        if (runtime.paper?.deadlineAt) runtime.paper.deadlineAt = new Date(Date.parse(runtime.paper.deadlineAt) + lasted).toISOString();
        runtime.pause = null;
      }
    }
    return {
      status: ended ? "terminated" : "active",
      warnings_used: 0,
      termination: ended ? { reason_code: ended, message: ENDINGS[ended] + SAVED } : null,
      pause: pauseState(runtime),
    };
  });
}

route("POST", `${PROCTORING}/sessions/:sid/events`, ({ params, body }) => {
  const events = (body as { events?: { event_type?: string; occurred_at?: string }[] } | undefined)?.events ?? [];
  return { ...monitored(params.sid, events), accepted: events.length, max_warnings: CONFIG.max_warnings, warning: null };
});
route("POST", `${PROCTORING}/sessions/:sid/heartbeat`, ({ params }) => ({
  ...monitored(params.sid, []),
  server_time: now(),
  interval_seconds: CONFIG.heartbeat_interval_seconds,
}));
