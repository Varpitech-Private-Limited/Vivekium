// What stands around the candidate's assessment: the invitation link, the one
// agreement, the optional Join and Stay questions, the proctoring session and
// its recording. The paper itself is `candidate-paper.ts`.
import { getState } from "@/lib/demo-sim/store";
import { agreeToAssessment, findCompany, findJob } from "@/lib/demo-sim/actions";
import { setupOf } from "@/lib/demo-sim/hiring";
import type { Application, Assessment, DemoState } from "@/lib/demo-sim/types";
import type { PauseState } from "@/lib/proctoring/api";
import type { ProctoringClientConfig } from "@/lib/proctoring/config";
import { blobUrl, storedBlob } from "../blobs";
import { LOSSES, MAX_WARNINGS, warningsUsed, type MonitoringEvent, type TypingTotals } from "../proctoring";
import { refuse, route } from "../router";
import { sessionUser, signedIn } from "../session";
import { change, myApplication, now } from "./candidate-common";
import type { PaperRecord } from "./candidate-paper";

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
  /** Absent until the paper is first asked for. */
  paper?: PaperRecord;
  joinStay: Record<string, unknown>;
  joinStayFinished: boolean;
  sessionId: string | null;
  /** The camera or microphone has stopped, and the clock with it. */
  pause?: { openedAt: string; type: string } | null;
  pausesUsed?: number;
  recording: Recording | null;
  /** What the monitoring saw, for the report. */
  events?: MonitoringEvent[];
  /** When the page was last heard from. */
  heardAt?: string;
  /** How the coding answers were typed, by question id. */
  typing?: Record<string, TypingTotals>;
  /** The last warning given. The clock waits until the candidate closes it. */
  warning?: { at: string; open: boolean };
  downloadWithdrawn: boolean;
}

type Kept = Assessment & { runtime?: Runtime };

const blankRuntime = (): Runtime => ({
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

const NOT_SHARED = (what: string) => `This ${what} is not available, because there is no current consent to share it with the hiring team for this job.`;

/** What the hiring team may do with one application's report and video: null is open, words are why not
 *  (`services/report_access.py`, `sharing`). A withdrawal closes the report too. A refusal given before
 *  the tick named the video, Kiran's in the sample, leaves the report readable. */
export function sharingOf(application: Application): { read: string | null; download: string | null; watch: string | null; keepVideo: string | null } {
  const { consentedAt, reportDownload, employerRequest } = application.assessment as Kept & { employerRequest?: string };
  const { downloadWithdrawn } = readRuntime(application);
  if (!consentedAt) {
    return {
      read: null, download: "The candidate consented to view-only access for this assessment.",
      watch: null, keepVideo: "There is no consent to a copy of the session video, so it can be watched here but not downloaded.",
    };
  }
  if (reportDownload && !downloadWithdrawn) return { read: null, download: null, watch: null, keepVideo: null };
  const video = NOT_SHARED("session video");
  if (employerRequest === "Accepted") return { read: null, download: null, watch: video, keepVideo: video };
  const read = downloadWithdrawn ? NOT_SHARED("V-HINT Analysis") : null;
  return { read, download: read ?? "This V-HINT Analysis cannot be downloaded, because there is no current consent to download it for this job.", watch: video, keepVideo: video };
}

const conversationId = (linkId: string) => `conv-${linkId}`;
export const linkOf = (id: string) => id.replace(/^(conv|sess|rec)-/, "");

const jobClosed = (state: DemoState, application: Application) => {
  const { closedAt, archivedAt } = setupOf(state, application.jobId);
  return Boolean(closedAt || archivedAt);
};

/** A closed job starts no assessment. One that was started can be finished. */
function startable(state: DemoState, application: Application) {
  if (application.assessment.status === "invited" && jobClosed(state, application)) {
    throw refuse(409, "This job has closed, so this assessment can no longer be started.");
  }
}

function invited(state: DemoState, application: Application) {
  if (application.assessment.status === "not invited") {
    throw refuse(409, "The hiring team has not invited you to this assessment yet.");
  }
  startable(state, application);
}

// ── The one agreement (spec 3.2) ────────────────────────────────────────────

const TERMS = {
  text: "I agree to Vivekium's Terms of Service and Privacy Policy.",
  statements: [
    "My camera and microphone record the session.",
    "My report and the video of the session are shared with the hiring team for this job. They may view and download both, for this job only, and may not use them for another job or purpose within the organisation without my consent.",
  ],
  consent_version: "2026-12-24.1",
  privacy_policy_version: "2026-12-22",
  terms_version: "2026-12-24",
};

const consentState = (application: Application) => ({ consented: Boolean(application.assessment.consentedAt), consent: TERMS });

const CONSENT = "/api/v2/assessments/conversations/links/:id/consent";
route("GET", CONSENT, ({ params }) => {
  const application = myApplication(getState(), params.id);
  invited(getState(), application);
  return consentState(application);
});
route("POST", CONSENT, ({ params, body }) => {
  if ((body as { agreed?: unknown } | undefined)?.agreed !== true) {
    throw refuse(422, "Please tick the box to agree to the Terms of Service and Privacy Policy before you begin.");
  }
  return change((draft) => {
    const application = myApplication(draft, params.id);
    invited(draft, application);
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
    due: !runtime.joinStayFinished && application.assessment.status === "invited",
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
route("GET", JOIN_BASE, ({ params }) => {
  const application = myApplication(getState(), params.id);
  startable(getState(), application);
  return joinStayState(application);
});
route("PUT", JOIN_BASE, ({ params, body }) => {
  const { key, answer } = (body ?? {}) as { key?: string; answer?: unknown };
  if (!JOIN_STAY_QUESTIONS.some((question) => question.key === key)) throw refuse(422, "That is not one of the questions.");
  if (typeof answer === "string" && answer.trim().split(/\s+/).length > 120) throw refuse(422, "Keep your answer to 120 words or fewer.");
  return change((draft) => {
    const application = myApplication(draft, params.id);
    startable(draft, application);
    if (application.assessment.status === "complete") throw refuse(409, "The assessment is complete. These answers can no longer change.");
    runtimeOf(application).joinStay[key as string] = answer ?? null;
    return joinStayState(application);
  });
});
route("POST", `${JOIN_BASE}/finish`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    startable(draft, application);
    const runtime = runtimeOf(application);
    runtime.joinStayFinished = true;
    application.assessment.joinStay = Object.fromEntries(
      JOIN_STAY_QUESTIONS.map((question) => [question.text, joinStayWords(runtime.joinStay[question.key])]),
    );
    return joinStayState(application);
  }),
);

// ── The conversation the paper replaced ─────────────────────────────────────

/** Invited and agreed: what every step of the assessment itself needs. */
export function ready(state: DemoState, application: Application) {
  invited(state, application);
  if (!application.assessment.consentedAt) {
    throw refuse(409, "Before this assessment can begin you need to review and accept the consent terms. Please go back to the consent step and accept them.");
  }
}

// The product still serves a conversation somebody began before the paper.
// Nobody in the demo has one, so its calls refuse as the product does.
const NO_CONVERSATION = "There is no earlier conversation to finish. This assessment is a paper.";
for (const [method, path] of [
  ["POST", "/api/v2/assessments/conversations/links/:id/start"],
  ["POST", "/api/v2/assessments/conversations/:cid/respond"],
  ["PUT", "/api/v2/assessments/conversations/:cid/draft"],
  ["POST", "/api/v2/assessments/conversations/:cid/voice/begin"],
  ["POST", "/api/v2/assessments/conversations/:cid/voice/:vid/upload-link"],
  ["POST", "/api/v2/assessments/conversations/:cid/voice/:vid/audio"],
  ["GET", "/api/v2/assessments/conversations/:cid/voice/:vid"],
  ["POST", "/api/v2/assessments/conversations/:cid/voice/:vid/acknowledge"],
  ["POST", "/api/v2/assessments/conversations/:cid/coding/:qid/runs"],
  ["GET", "/api/v2/assessments/conversations/:cid/coding/:qid/runs/:rid"],
] as const) {
  route(method, path, () => {
    throw refuse(409, NO_CONVERSATION);
  });
}

const applicationFor = (draft: DemoState, conversation: string) => myApplication(draft, linkOf(conversation));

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
  const { status } = application.assessment;
  if (status === "not invited") return out("not_invited", "The hiring team has not invited this application to an assessment yet.");
  if (status === "complete") return out("completed", "You have already completed this assessment. Your answers are with the hiring team.", `/portal/applications?application=${application.id}`);
  const assessment = `/portal/assessments/${application.id}`;
  if (status === "in progress") return out("in_progress", "You have started this assessment. Carry on from the question you are on.", assessment);
  if (jobClosed(state, application)) return out("window_closed", "This job posting has closed, so the assessment is no longer open. Nothing you have already sent is lost.");
  return out("ready", "Your assessment is ready. It is one paper of up to an hour.", assessment);
});

// ── Proctoring: the rules and the session; what is recorded is decided in
// candidate-paper.ts and worded in ../proctoring.ts ─────────────────────────

export const CONFIG: ProctoringClientConfig = {
  max_warnings: MAX_WARNINGS,
  focus_loss_ignore_under_seconds: 2,
  display_check_interval_seconds: 5,
  heartbeat_interval_seconds: 10,
  integrity_failure_termination_seconds: 60,
  device_glitch_seconds: 5,
  mouse_sample_hz: 10,
  max_keystroke_samples: 2000,
  event_batch_max: 50,
};

const RULES = [
  "Your camera and microphone record the session for the hiring team and must stay on for the whole assessment. Nothing is judged from the picture or the sound.",
  "Stay in fullscreen and keep this window in front until you finish. Each of these counts as one attempt to break the rules: leaving fullscreen, switching tab or leaving the window, trying to copy or paste, typing far faster than you did earlier, and entering an answer very quickly after a long pause. You are warned for the first three. The assessment is never stopped for them: you can always finish, and every attempt is recorded for the hiring team.",
  "If your camera or microphone stops, the assessment pauses, its clock stops, and you have about two minutes to fix it. This can happen at most twice. A further stop, or not fixing it within about two minutes, ends the assessment.",
  "Copying, cutting, pasting and dragging text are blocked, and every attempt is noted in the report.",
  "The paper has 30 questions, shown one at a time. You can mark a question for later and come back to it. Only marked questions open again. An answer you submit is final.",
  "One clock of 60 minutes covers the whole paper, measured by our server. It keeps running if you lose your internet connection. When the time runs out, your paper is handed in with the answers you have chosen.",
];

export const MAX_PAUSES = 2;
const GRACE_MS = 120_000;
export const graceEnds = (openedAt: string) => Date.parse(openedAt) + GRACE_MS;

/** The pause in the server's words (services/proctoring/phrasing.py). */
export function pauseState({ pause, pausesUsed = 0 }: Runtime): PauseState {
  const last =
    pausesUsed >= MAX_PAUSES
      ? "This is the last pause allowed: if your camera or microphone stops again, the assessment will end."
      : "One more pause is allowed after this one. After that, the assessment will end if your camera or microphone stops again.";
  const lost = LOSSES[pause?.type ?? ""];
  return {
    paused: Boolean(pause),
    message: lost
      ? `Your ${lost.device} has stopped, so the assessment is paused and its clock has stopped. You have about two minutes to fix it: ${lost.fix}. ${last} Your answers so far are saved.`
      : null,
    grace_deadline_at: pause ? new Date(graceEnds(pause.openedAt)).toISOString() : null,
    pauses_used: pausesUsed,
    max_pauses: MAX_PAUSES,
  };
}
export const PROCTORING = "/api/v2/proctoring";

route("GET", `${PROCTORING}/config`, () => ({ config: CONFIG, max_warnings: CONFIG.max_warnings, candidate_rules: RULES }));

route("POST", `${PROCTORING}/links/:id/session`, ({ params, body }) => {
  if ((body as { consent?: unknown } | undefined)?.consent !== true) throw refuse(422, "Agree to the monitoring rules before you start.");
  return change((draft) => {
    const application = myApplication(draft, params.id);
    ready(draft, application);
    if (application.assessment.status === "complete") throw refuse(409, "This assessment is complete. Your answers are saved.");
    const runtime = runtimeOf(application);
    runtime.sessionId = `sess-${application.id}`;
    runtime.heardAt ??= now();
    return {
      session_id: runtime.sessionId,
      conversation_id: conversationId(application.id),
      status: "active",
      warnings_used: warningsUsed(runtime.events),
      max_warnings: CONFIG.max_warnings,
      consented_at: application.assessment.consentedAt ?? now(),
      config: CONFIG,
      pause: pauseState(runtime),
    };
  });
});

// ── The session recording: parts go to the demo's in-tab storage ───────────

const MIB = 1024 * 1024;
const ASSESSMENTS = "/api/v2/assessments";

route("POST", `${ASSESSMENTS}/conversations/links/:id/session-media/start`, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    ready(draft, application);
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

function recordingOf(state: DemoState, application: Application): Recording {
  startable(state, application);
  const recording = runtimeOf(application).recording;
  if (!recording || recording.finalizedAt) throw refuse(409, "This recording is closed.");
  return recording;
}

const segmentOut = (segment: Segment) => ({ segment_id: segment.id, ordinal: segment.ordinal });
const RECORDING = `${ASSESSMENTS}/conversations/:cid/recording`;

route("POST", `${RECORDING}/segments`, ({ params, body }) =>
  change((draft) => {
    const recording = recordingOf(draft, applicationFor(draft, params.cid));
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
    const recording = recordingOf(draft, applicationFor(draft, params.cid));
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
    const segment = segmentOf(recordingOf(draft, applicationFor(draft, params.cid)), params.sid);
    segment.complete = true;
    return segmentOut(segment);
  }),
);

route("POST", `${RECORDING}/finalize`, ({ params }) =>
  change((draft) => {
    const recording = recordingOf(draft, applicationFor(draft, params.cid));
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
