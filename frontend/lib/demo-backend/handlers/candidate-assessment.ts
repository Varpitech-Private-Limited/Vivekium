// The candidate's assessment, end to end: the invitation link, the one
// agreement, the optional Join and Stay questions, the proctoring session and
// its recording, and the questions themselves on the server's clock. On the
// last answer the application moves on with `finishAssessment`, so the hiring
// team sees the analysis at once.
import { getState } from "@/lib/demo-sim/store";
import { agreeToAssessment, findCompany, findJob, finishAssessment } from "@/lib/demo-sim/actions";
import type { Application, Assessment, DemoState } from "@/lib/demo-sim/types";
import type { AnswerPayload, RespondBody } from "@/lib/assessment/contracts";
import type { ProctoringClientConfig } from "@/lib/proctoring/config";
import { blobUrl, storedBlob } from "../blobs";
import { refuse, reply, route } from "../router";
import { sessionUser, signedIn } from "../session";
import { change, myApplication, now } from "./candidate-common";
import { allocationOf, questionOut, questionsFor, type DemoQuestion } from "./candidate-questions";

// ── What the demo keeps beside an application's assessment ─────────────────

interface Segment {
  id: string;
  ordinal: number;
  format: string;
  parts: string[];
  complete: boolean;
}

export interface Recording {
  id: string;
  startedAt: string;
  segments: Segment[];
  finalizedAt: string | null;
}

/** Kept on the application, so a reset of the demo clears it too. */
export interface Runtime {
  issuedAt: string | null;
  draft: AnswerPayload | null;
  joinStay: Record<string, unknown>;
  joinStayFinished: boolean;
  sessionId: string | null;
  recording: Recording | null;
  downloadWithdrawn: boolean;
}

type Kept = Assessment & { runtime?: Runtime };

const blankRuntime = (): Runtime => ({
  issuedAt: null,
  draft: null,
  joinStay: {},
  joinStayFinished: false,
  sessionId: null,
  recording: null,
  downloadWithdrawn: false,
});

/** The runtime to change, made on first use. */
export const runtimeOf = (application: Application): Runtime => ((application.assessment as Kept).runtime ??= blankRuntime());
/** The runtime to read; never written. */
export const readRuntime = (application: Application): Runtime => (application.assessment as Kept).runtime ?? blankRuntime();

const conversationId = (linkId: string) => `conv-${linkId}`;
const linkOf = (id: string) => id.replace(/^(conv|sess|rec)-/, "");

function invited(application: Application) {
  if (application.assessment.status === "not invited") {
    throw refuse(409, "The hiring team has not invited you to this assessment yet.");
  }
}

// ── The one agreement (spec 3.2) ────────────────────────────────────────────

const TERMS = {
  text: "I agree to Vivekium's Terms of Service and Privacy Policy.",
  statements: [
    "My camera and microphone record the session, the employer can view the recording and my reports, and any answer I speak is turned into text.",
    "The employer may download my reports for this job only. They may not use them for another job or purpose within the organisation without my consent.",
  ],
  consent_version: "2026-12-21.2",
  privacy_policy_version: "2026-12-21",
  terms_version: "2026-12-21.2",
};

const consentState = (application: Application) => ({ consented: Boolean(application.assessment.consentedAt), consent: TERMS });

const CONSENT = "/api/v2/assessments/conversations/links/:id/consent";
route("GET", CONSENT, ({ params }) => {
  const application = myApplication(getState(), params.id);
  invited(application);
  return consentState(application);
});
route("POST", CONSENT, ({ params, body }) => {
  if ((body as { agreed?: unknown } | undefined)?.agreed !== true) {
    throw refuse(422, "Please tick the box to agree to the Terms of Service and Privacy Policy before you begin.");
  }
  return change((draft) => {
    const application = myApplication(draft, params.id);
    invited(application);
    if (!application.assessment.consentedAt) agreeToAssessment(draft, application.id, [TERMS.text, ...TERMS.statements], true);
    return consentState(application);
  });
});

// ── Join and Stay (V-56): untimed, unproctored, every question skippable ────

const JOIN = "About joining";
const STAY = "About staying";
const JOIN_STAY_QUESTIONS = [
  { key: "notice", section: JOIN, text: "What is your notice period? Can it be shortened or bought out?", kind: "notice" },
  { key: "other_offers", section: JOIN, text: "Are you in other interviews, or holding other offers? When will you decide?", kind: "other_offers" },
  { key: "reason_looking_now", section: JOIN, text: "Why are you looking now?", kind: "text" },
  { key: "counter_offer", section: JOIN, text: "If your employer offers you more to stay, what would you do?", kind: "choice", options: ["Would stay", "Would consider", "Would leave"] },
  { key: "interest_in_role", section: JOIN, text: "What attracts you to this role?", kind: "text" },
  { key: "earliest_join_date", section: JOIN, text: "When could you realistically join?", kind: "date" },
  { key: "keep_words", section: STAY, text: "What would keep you in a job for many years?", kind: "text" },
  { key: "top_drivers", section: STAY, text: "Of growth, scope, pay path, manager style, learning, and location or flexibility, which three matter most to you?", kind: "drivers" },
  { key: "past_jobs", section: STAY, text: "Why did you leave each of your last few jobs?", kind: "past_jobs" },
  { key: "want_next_3_years", section: STAY, text: "Where do you want to be in three years?", kind: "text" },
  { key: "leave_in_first_year", section: STAY, text: "What would make you leave within the first year?", kind: "text" },
];

function joinStayState(application: Application) {
  const runtime = readRuntime(application);
  return {
    intro: "A few questions about joining and staying. Answer in your own words. You can skip any question.",
    questions: JOIN_STAY_QUESTIONS,
    answers: runtime.joinStay,
    finished: runtime.joinStayFinished,
    due: !runtime.joinStayFinished && application.assessment.turns.length === 0 && !runtime.issuedAt,
  };
}

/** One answer as the hiring team reads it beside the question. */
function joinStayWords(answer: unknown): string {
  if (answer === null || answer === undefined) return "";
  if (typeof answer === "string") return answer;
  if (Array.isArray(answer)) return answer.map(joinStayWords).filter(Boolean).join("; ");
  if (typeof answer === "object") {
    return Object.entries(answer as Record<string, unknown>)
      .map(([, value]) => joinStayWords(value))
      .filter(Boolean)
      .join(", ");
  }
  return String(answer);
}

const JOIN_BASE = "/api/v2/assessments/conversations/links/:id/join-stay";
route("GET", JOIN_BASE, ({ params }) => joinStayState(myApplication(getState(), params.id)));
route("PUT", JOIN_BASE, ({ params, body }) => {
  const { key, answer } = (body ?? {}) as { key?: string; answer?: unknown };
  if (!JOIN_STAY_QUESTIONS.some((question) => question.key === key)) throw refuse(422, "That is not one of the questions.");
  if (typeof answer === "string" && answer.trim().split(/\s+/).length > 120) throw refuse(422, "Keep your answer to 120 words or fewer.");
  return change((draft) => {
    const application = myApplication(draft, params.id);
    if (application.assessment.status === "complete") throw refuse(409, "The assessment is complete. These answers can no longer change.");
    runtimeOf(application).joinStay[key as string] = answer ?? null;
    return joinStayState(application);
  });
});
route("POST", `${JOIN_BASE}/finish`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    const runtime = runtimeOf(application);
    runtime.joinStayFinished = true;
    application.assessment.joinStay = Object.fromEntries(
      JOIN_STAY_QUESTIONS.map((question) => [question.text, joinStayWords(runtime.joinStay[question.key])]),
    );
    return joinStayState(application);
  }),
);

// ── The questions, on the server's clock ────────────────────────────────────

const TIMED_OUT = "No answer was given in the time allowed.";
/** How long past the deadline an answer still counts as sent in time. */
const GRACE_MS = 5_000;

function questionsOf(state: DemoState, application: Application): DemoQuestion[] {
  const job = findJob(state, application.jobId);
  if (!job) throw refuse(404, "This job is no longer available.");
  return questionsFor(state, job);
}

const questionText = (question: DemoQuestion) => (question.template ? `${question.prompt} ${question.template}` : question.prompt);

/** The answer as one line, the way the server records it. */
function answerWords(question: DemoQuestion, id: string, text: string, payload: AnswerPayload | undefined | null): string {
  if (!payload || "text" in payload) return (payload && "text" in payload ? payload.text : text).trim();
  const option = (optionId: string) => question.options?.[Number(optionId.slice(`${id}-o`.length)) - 1] ?? "";
  if ("selected_option_id" in payload) return option(payload.selected_option_id);
  if ("selected_option_ids" in payload) return payload.selected_option_ids.map(option).filter(Boolean).join("; ");
  if ("values" in payload) return payload.values.map((value) => value.trim() || "(left blank)").join(" / ");
  return "";
}

function deadlineOf(question: DemoQuestion, runtime: Runtime): number {
  return new Date(runtime.issuedAt ?? now()).getTime() + allocationOf(question) * 1000;
}

/** Record one answer and open the next question, or finish. */
function record(draft: DemoState, application: Application, question: DemoQuestion, answer: string): void {
  const runtime = runtimeOf(application);
  application.assessment.turns.push({ topic: question.topic, kind: "main", question: questionText(question), answer: answer || TIMED_OUT });
  runtime.draft = null;
  runtime.issuedAt = now();
  if (application.assessment.turns.length >= questionsOf(draft, application).length) {
    application.assessment.joinStay ??= {};
    runtime.issuedAt = null;
    finishAssessment(draft, application.id);
  }
}

/** The conversation as `ConversationOut` carries it. */
function conversationOut(state: DemoState, application: Application) {
  const questions = questionsOf(state, application);
  const total = questions.length;
  const { turns, status } = application.assessment;
  const history = turns.map((turn) => ({ question: turn.question, answer: turn.answer ?? "" }));
  const base = {
    conversation_id: conversationId(application.id),
    total_questions: total,
    is_reask: false,
    voice_input_available: false,
    history,
    answer_message_id: null,
    termination_message: null,
  };
  if (status === "complete" || turns.length >= total) {
    return { ...base, status: "completed", prompt: null, progress_label: "Conversation complete", answered_questions: total, turn_seq: 0, turn: null, question: null };
  }
  const index = turns.length;
  const question = questions[index];
  const runtime = readRuntime(application);
  return {
    ...base,
    status: "active",
    prompt: question.prompt,
    progress_label: `Question ${index + 1} of ${total}`,
    answered_questions: index,
    turn_seq: index + 1,
    question: questionOut(`${application.id}-q${index + 1}`, question),
    turn: {
      kind: question.type,
      allocation_seconds: allocationOf(question),
      deadline_at: new Date(deadlineOf(question, runtime)).toISOString(),
      server_now: now(),
      paused: false,
      pause_reason: null,
    },
  };
}

function ready(application: Application) {
  invited(application);
  if (!application.assessment.consentedAt) {
    throw refuse(409, "Before this assessment can begin you need to review and accept the consent terms. Please go back to the consent step and accept them.");
  }
}

route("POST", "/api/v2/assessments/conversations/links/:id/start", ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(application);
    const { assessment } = application;
    if (assessment.status === "complete") return conversationOut(draft, application);
    assessment.status = "in progress";
    const runtime = runtimeOf(application);
    runtime.issuedAt ??= now();
    // The server's clock ran out while nobody was here: it submits the last
    // draft it holds, exactly as the product does.
    const question = questionsOf(draft, application)[assessment.turns.length];
    if (question && Date.now() > deadlineOf(question, runtime) + GRACE_MS) {
      const id = `${application.id}-q${assessment.turns.length + 1}`;
      record(draft, application, question, answerWords(question, id, "", runtime.draft));
    }
    return conversationOut(draft, application);
  }),
);

route("GET", "/api/v2/assessments/conversations/links/:id/preparation", ({ params }) => {
  myApplication(getState(), params.id);
  return { status: "ready", message: null };
});

const applicationFor = (draft: DemoState, conversation: string) => myApplication(draft, linkOf(conversation));

route("POST", "/api/v2/assessments/conversations/:cid/respond", ({ params, body }) =>
  change((draft) => {
    const application = applicationFor(draft, params.cid);
    ready(application);
    const sent = (body ?? {}) as RespondBody;
    const questions = questionsOf(draft, application);
    const index = application.assessment.turns.length;
    if (application.assessment.status === "complete" || index >= questions.length) {
      throw refuse(409, "This assessment is complete. Your answers are saved.");
    }
    if (sent.turn_seq !== index + 1) {
      throw refuse(409, "That question has already been answered. Here is the one you are on now.");
    }
    const question = questions[index];
    const answer = answerWords(question, `${application.id}-q${index + 1}`, sent.answer ?? "", sent.answer_payload);
    if (!answer && !sent.timed_out) throw refuse(422, "Write or choose an answer before sending it.");
    record(draft, application, question, answer);
    return conversationOut(draft, application);
  }),
);

route("PUT", "/api/v2/assessments/conversations/:cid/draft", ({ params, body }) =>
  change((draft) => {
    const application = applicationFor(draft, params.cid);
    const sent = (body ?? {}) as { turn_seq?: number; answer?: string; answer_payload?: AnswerPayload };
    if (sent.turn_seq !== application.assessment.turns.length + 1) throw refuse(409, "That question is no longer the current one.");
    runtimeOf(application).draft = sent.answer_payload ?? { text: sent.answer ?? "" };
    return reply(204);
  }),
);

// ── The invitation link from the email ──────────────────────────────────────

const mask = (email: string) => email.replace(/^(.{2})[^@]*/, "$1***");

route("GET", "/api/v2/assessments/invitations/:token", ({ params }) => {
  const state = getState();
  const linkId = params.token.replace(/^invite-/, "");
  const application = state.applications.find((item) => item.id === linkId);
  const job = application && findJob(state, application.jobId);
  if (!application || !job) {
    return { state: "invalid", redirect_to: null, invited_email_masked: null, signed_in_email: null, job_title: null, company_name: null, message: "This link is not one of ours. Open the latest email from the hiring team." };
  }
  const invitedEmail = state.candidates.find((item) => item.id === application.candidateId)?.profile.email ?? "";
  const context = { job_title: job.title, company_name: findCompany(state, job.companyId)?.name ?? null, invited_email_masked: null as string | null, signed_in_email: null as string | null };
  const out = (stateWord: string, message: string, redirect: string | null = null) => ({ ...context, state: stateWord, redirect_to: redirect, message });
  const who = signedIn();
  if (!who || who.portal !== "candidate") {
    context.invited_email_masked = mask(invitedEmail);
    return out("needs_auth", "Sign in with the email address this invitation was sent to, and you will come straight back here.");
  }
  context.signed_in_email = sessionUser(state)?.user.email ?? null;
  if (who.personaId !== application.candidateId) {
    context.invited_email_masked = mask(invitedEmail);
    return out("wrong_account", "You are signed in with a different account from the one this invitation was sent to.");
  }
  const { status, turns } = application.assessment;
  if (status === "not invited") return out("not_invited", "The hiring team has not invited this application to an assessment yet.");
  if (status === "complete") return out("completed", "You have already completed this assessment. Your answers are with the hiring team.", `/portal/applications?application=${application.id}`);
  const assessment = `/portal/assessments/${application.id}`;
  if (turns.length > 0) return out("in_progress", "You have started this assessment. Carry on from the question you are on.", assessment);
  return out("ready", "Your assessment is ready. It takes about an hour, one question at a time.", assessment);
});

// ── Proctoring: every check is answered as passed, nothing is ever flagged ──

const CONFIG: ProctoringClientConfig = {
  max_warnings: 3,
  focus_loss_ignore_under_seconds: 2,
  display_check_interval_seconds: 5,
  heartbeat_interval_seconds: 30,
  integrity_failure_termination_seconds: 60,
  device_glitch_seconds: 5,
  mouse_sample_hz: 10,
  max_keystroke_samples: 2000,
  event_batch_max: 50,
};

const RULES = [
  "Your camera and microphone record the session for the hiring team and must stay on for the whole assessment. Nothing is judged from the picture or the sound.",
  "Stay in fullscreen and keep this window in front until you finish. Each of these counts as one attempt to break the rules: leaving fullscreen, switching tab or leaving the window, trying to copy or paste, typing far faster than you did earlier, and entering an answer very quickly after a long pause. You are warned for the first three. The assessment is never stopped for them: you can always finish, and every attempt is recorded for the hiring team.",
  "If your camera or microphone stops, the assessment pauses, its clock stops, and you have two minutes to fix it. This can happen at most twice. A further stop, or not fixing it within two minutes, ends the assessment.",
  "Copying, cutting, pasting and dragging text are blocked, and every attempt is noted in the report.",
  "Questions come one at a time in a fixed order. You cannot skip a question or change an answer once you submit it.",
  "Each question has its own time limit, measured by our server. When the time runs out, whatever you have written is submitted.",
];

const NO_PAUSE = { paused: false, message: null, grace_deadline_at: null, pauses_used: 0, max_pauses: 2 };
const PROCTORING = "/api/v2/proctoring";

route("GET", `${PROCTORING}/config`, () => ({ config: CONFIG, max_warnings: CONFIG.max_warnings, candidate_rules: RULES }));

route("POST", `${PROCTORING}/links/:id/session`, ({ params, body }) => {
  if ((body as { consent?: unknown } | undefined)?.consent !== true) throw refuse(422, "Agree to the monitoring rules before you start.");
  return change((draft) => {
    const application = myApplication(draft, params.id);
    ready(application);
    if (application.assessment.status === "complete") throw refuse(409, "This assessment is complete. Your answers are saved.");
    const runtime = runtimeOf(application);
    runtime.sessionId = `sess-${application.id}`;
    return {
      session_id: runtime.sessionId,
      conversation_id: conversationId(application.id),
      status: "active",
      warnings_used: 0,
      max_warnings: CONFIG.max_warnings,
      consented_at: application.assessment.consentedAt ?? now(),
      config: CONFIG,
      pause: NO_PAUSE,
    };
  });
});

const sessionApplication = (sessionId: string) => myApplication(getState(), linkOf(sessionId));

route("POST", `${PROCTORING}/sessions/:sid/events`, ({ params, body }) => {
  sessionApplication(params.sid);
  const events = (body as { events?: unknown[] } | undefined)?.events ?? [];
  return { accepted: events.length, warnings_used: 0, max_warnings: CONFIG.max_warnings, status: "active", warning: null, termination: null, pause: NO_PAUSE };
});
route("POST", `${PROCTORING}/sessions/:sid/heartbeat`, ({ params }) => {
  sessionApplication(params.sid);
  return { status: "active", warnings_used: 0, server_time: now(), interval_seconds: CONFIG.heartbeat_interval_seconds, termination: null, pause: NO_PAUSE };
});
route("POST", `${PROCTORING}/sessions/:sid/warnings/ack`, ({ params }) => {
  sessionApplication(params.sid);
  return { acknowledged: true };
});

// ── The session recording: parts go to the demo's in-tab storage ───────────

const MIB = 1024 * 1024;
const ASSESSMENTS = "/api/v2/assessments";

route("POST", `${ASSESSMENTS}/conversations/links/:id/session-media/start`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(application);
    const runtime = runtimeOf(application);
    runtime.recording ??= { id: `rec-${application.id}`, startedAt: now(), segments: [], finalizedAt: null };
    return {
      conversation_id: conversationId(application.id),
      recording_id: runtime.recording.id,
      status: "recording",
      part_min_bytes: 5 * MIB,
      part_max_bytes: 8 * MIB,
      video_bits_per_second: 300_000,
      audio_bits_per_second: 32_000,
      max_width: 640,
      max_height: 360,
    };
  }),
);

function recordingOf(application: Application): Recording {
  const recording = runtimeOf(application).recording;
  if (!recording || recording.finalizedAt) throw refuse(409, "This recording is closed.");
  return recording;
}

const segmentOut = (segment: Segment) => ({ segment_id: segment.id, ordinal: segment.ordinal });
const RECORDING = `${ASSESSMENTS}/conversations/:cid/recording`;

route("POST", `${RECORDING}/segments`, ({ params, body }) =>
  change((draft) => {
    const recording = recordingOf(applicationFor(draft, params.cid));
    const segment = {
      id: `seg-${recording.segments.length + 1}`,
      ordinal: recording.segments.length + 1,
      format: String((body as { source_format?: unknown } | undefined)?.source_format ?? "video/webm"),
      parts: [],
      complete: false,
    };
    recording.segments.push(segment);
    return segmentOut(segment);
  }),
);

function segmentOf(recording: Recording, id: string): Segment {
  const segment = recording.segments.find((item) => item.id === id);
  if (!segment || segment.complete) throw refuse(409, "This part of the recording is closed.");
  return segment;
}

route("POST", `${RECORDING}/segments/:sid/parts/:n`, ({ params }) =>
  change((draft) => {
    const recording = recordingOf(applicationFor(draft, params.cid));
    const segment = segmentOf(recording, params.sid);
    const key = `recordings/${recording.id}/${segment.id}/${params.n}`;
    const index = Number(params.n) - 1;
    if (!Number.isInteger(index) || index < 0) throw refuse(422, "Part numbers start at one.");
    segment.parts[index] = key;
    return { url: blobUrl(key), segment: segmentOut(segment) };
  }),
);

route("POST", `${RECORDING}/segments/:sid/complete`, ({ params }) =>
  change((draft) => {
    const segment = segmentOf(recordingOf(applicationFor(draft, params.cid)), params.sid);
    segment.complete = true;
    return segmentOut(segment);
  }),
);

route("POST", `${RECORDING}/finalize`, ({ params }) =>
  change((draft) => {
    const recording = recordingOf(applicationFor(draft, params.cid));
    recording.finalizedAt = now();
    return { recording_id: recording.id, status: "ready", message: "The recording is saved.", can_retry_upload: false };
  }),
);

/** The recording's bytes, while the tab that recorded them is open. */
export function recordingBlob(recording: Recording | null): Blob | null {
  if (!recording) return null;
  const parts = recording.segments.flatMap((segment) => segment.parts.filter(Boolean).map((key) => storedBlob(key)));
  if (parts.length === 0 || parts.some((part) => !part)) return null;
  return new Blob(parts as Blob[], { type: recording.segments[0]?.format.split(";")[0] || "video/webm" });
}

// ── The candidate's side of the report download choice (V-13) ──────────────

const TICK_TEXT = TERMS.statements[1];
const UNDERTAKING = "I will delete my copy when the job closes, and will not use it for another job or purpose.";

function myAccess(application: Application) {
  const runtime = readRuntime(application);
  const consented = application.assessment.reportDownload && !runtime.downloadWithdrawn;
  return {
    report_download: application.assessment.consentedAt ? (runtime.downloadWithdrawn ? "Withdrawn" : consented ? "Consented" : "Did not consent") : null,
    tick_text: TICK_TEXT,
    can_withdraw: consented,
    employer_request: null,
    undertaking: UNDERTAKING,
    bgv_follow_up: { prompt: null, employers: [] },
  };
}

const ACCESS = "/api/v2/report-access/me/links/:id";
route("GET", ACCESS, ({ params }) => myAccess(myApplication(getState(), params.id)));
route("POST", `${ACCESS}/withdraw`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    if (!myAccess(application).can_withdraw) throw refuse(409, "There is no download consent to withdraw for this job.");
    runtimeOf(application).downloadWithdrawn = true;
    application.assessment.reportDownload = false;
    return myAccess(application);
  }),
);
route("POST", `${ACCESS}/request`, () => {
  throw refuse(409, "There is no request from the employer to answer.");
});
