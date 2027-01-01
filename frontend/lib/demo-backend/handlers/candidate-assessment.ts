// What stands around the candidate's assessment: the invitation link, the one
// agreement, the optional Join and Stay questions and the proctoring session.
// The interview itself is `candidate-interview.ts`. No video or sound is
// recorded: the AI interview takes none.
import { getState } from "@/lib/demo-sim/store";
import { agreeToAssessment, findCompany, findJob } from "@/lib/demo-sim/actions";
import { setupOf } from "@/lib/demo-sim/hiring";
import type { Application, Assessment, DemoState } from "@/lib/demo-sim/types";
import type { MonitoringEvent } from "../proctoring";
import { refuse, route } from "../router";
import { sessionUser, signedIn } from "../session";
import { invitedApplication } from "./auth";
import { change, myApplication, now } from "./candidate-common";
import { startRefusal } from "./jobs-shared";
import type { InterviewRun } from "./candidate-interview";

// ── What the demo keeps beside an application's assessment ─────────────────

/** Kept on the application, so a reset of the demo clears it too. */
export interface Runtime {
  /** Absent until the interview is first asked for. */
  interview?: InterviewRun;
  joinStay: Record<string, unknown>;
  joinStayFinished: boolean;
  sessionId: string | null;
  /** What the monitoring saw, for the report. */
  events?: MonitoringEvent[];
  /** When the page was last heard from. */
  heardAt?: string;
  /** When the candidate last left the screen, for the merge window. */
  awayAt?: string;
  /** The candidate's consent to download was taken back, through Vivekium support. */
  downloadWithdrawn: boolean;
}

type Kept = Assessment & { runtime?: Runtime };

const blankRuntime = (): Runtime => ({
  joinStay: {},
  joinStayFinished: false,
  sessionId: null,
  downloadWithdrawn: false,
});

/** The runtime to change, made on first use. */
export const runtimeOf = (application: Application): Runtime => ((application.assessment as Kept).runtime ??= blankRuntime());
/** The runtime to read; never written. */
export const readRuntime = (application: Application): Runtime => (application.assessment as Kept).runtime ?? blankRuntime();

const NOT_SHARED = (what: string) => `This ${what} is not available, because there is no current consent to share it with the hiring team for this job.`;

/** What the hiring team may do with one application's report and any stored video: null is open, words
 *  are why not (`services/report_access.py`, `sharing`). A withdrawal closes the report too. Only a
 *  sample assessment taken before the AI interview has a stored video. */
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

export const conversationId = (linkId: string) => `conv-${linkId}`;
export const linkOf = (id: string) => id.replace(/^(conv|sess)-/, "");

const jobClosed = (state: DemoState, application: Application) => {
  const { closedAt, archivedAt } = setupOf(state, application.jobId);
  return Boolean(closedAt || archivedAt);
};

/** A closed, held or expired job starts no assessment. One that was started can be finished. */
function startable(state: DemoState, application: Application) {
  const refused = application.assessment.status === "invited" ? startRefusal(setupOf(state, application.jobId)) : null;
  if (refused) throw refuse(409, refused);
}

function invited(state: DemoState, application: Application) {
  if (application.assessment.status === "not invited") {
    throw refuse(409, "The hiring team has not invited you to this assessment yet.");
  }
  startable(state, application);
}

// ── The one agreement (spec 3.2) ────────────────────────────────────────────

/** The start screen (Final Build Document section 5), word for word, as the server serves it. */
const START_SCREEN = [
    "Please take your time and answer with real examples: what happened, what you did, why, and the result.",
    "Clear and complete answers usually mean fewer questions and a shorter conversation. If something is unclear, we will ask again, so that you get a fair chance to show your experience.",
    "Please keep 90 minutes free. Many conversations can end earlier.",
    "",
    "Your answers will be used only for this job and only by this employer.",
    "You may speak or type. If you speak, your browser changes your voice into text. Depending on your device, this happens on your computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text.",
    "Your text answers become part of your V-HINT Analysis. They cannot be changed after you give them.",
    "For some Join and Stay questions, the employer will see only the topic, not your exact words.",
    "Please answer in your own words, on one device, and stay on this screen. We note if you leave the screen or paste text.",
];
export const TERMS = {
  text: START_SCREEN.join("\n"),
  statements: START_SCREEN.filter(Boolean),
  checkbox_label: "I agree, and the answers will be my own.",
  voice_checkbox_label:
    "I agree to use my voice on these terms. If you speak, your browser changes your voice into text. Depending on your device, this happens on your computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text.",
  voice_version: 3,
  consent_version: "2027-01-01.1",
  privacy_policy_version: "2027-01-01",
  terms_version: "2027-01-01",
};

/** An assessment begun in an earlier format starts again as an AI interview
 *  (`restart.reset_if_older`): a new consent, a fresh 90 minutes, new questions. A
 *  finished one is never touched, and running this twice changes nothing. */
export function restartIfOlder(application: Application): void {
  const runtime = readRuntime(application);
  if (application.assessment.status !== "in progress" || runtime.interview) return;
  Object.assign(application.assessment, { status: "invited", consentedAt: null, turns: [] });
  Object.assign(runtimeOf(application), { sessionId: null, events: [], awayAt: undefined });
}

const consentState = (application: Application) => ({ consented: Boolean(application.assessment.consentedAt), consent: TERMS });

const CONSENT = "/api/v2/assessments/conversations/links/:id/consent";
route("GET", CONSENT, ({ params }) =>
  change((draft) => {
    const application = myApplication(draft, params.id);
    invited(draft, application);
    restartIfOlder(application);
    return consentState(application);
  }),
);
route("POST", CONSENT, ({ params, body }) => {
  const sent = (body ?? {}) as { agreed?: unknown; voice_agreed?: unknown; consent_version?: unknown; voice_version?: unknown };
  if (sent.agreed !== true) {
    throw refuse(422, "Please read the terms to the end and tick the box to agree before you begin.");
  }
  return change((draft) => {
    const application = myApplication(draft, params.id);
    invited(draft, application);
    restartIfOlder(application);
    if (application.assessment.consentedAt) return consentState(application);
    if (sent.consent_version !== TERMS.consent_version || (sent.voice_agreed === true && sent.voice_version !== TERMS.voice_version)) {
      throw refuse(409, { code: "consent_changed", message: "These terms have changed. Please reload this page, read them again and tick the box." });
    }
    agreeToAssessment(draft, application.id, [TERMS.text, ...TERMS.statements], true);
    return consentState(application);
  });
});

// ── Join and Stay (build document section 6): every question skippable ─────
// The same questions as services/vhint/join_stay.py. A private answer is kept
// for the candidate; the hiring team reads only its topic.

const PRIVATE = "This answer is private. The employer will see only the topic, never your words.";
const CHOICE_ONLY = "The employer will see only your choice, never your explanation.";
type Shows = "answer" | "choices" | "topic";
type DemoQuestion = { key: string; part: "join" | "stay"; text: string; options: string[]; shows: Shows; employer_sees: string; checks: string[]; pick?: number; ordered?: boolean; phrases?: Record<string, string> };
const TOP = ["Pay", "Role", "Career growth", "Next grade", "Culture", "Location", "Flexibility"];
const QUESTIONS: DemoQuestion[] = [
  { key: "urgency", part: "join", text: "Do you need to move soon, are you waiting for the right role, or only exploring?", options: ["I need to move soon", "I am waiting for the right role", "I am only exploring"], shows: "answer", employer_sees: "The answer", checks: ["real_interest"] },
  { key: "top_three", part: "join", text: "Choose your top three, in order: pay, role, career growth, next grade, culture, location, flexibility.", options: TOP, shows: "choices", employer_sees: "The top three, beside what the job offers", checks: ["fit_job_company", "pay_offer"], pick: 3, ordered: true },
  { key: "leave_reason", part: "stay", text: "Why do you want to leave? Choose up to two.", options: ["Pay", "Increment", "Company policies", "HR policies", "Projects", "Work culture", "Manager", "Growth", "Other"], shows: "choices", employer_sees: "The main reason in neutral words. Any complaint is private", checks: ["past_pattern", "leave_early"], pick: 2, phrases: { Manager: "Working relationship with the manager", Other: "Another reason" } },
  { key: "same_problem", part: "stay", text: "Could the same problem exist here?", options: ["It could", "I am not sure", "I do not think so"], shows: "answer", employer_sees: "A point to discuss", checks: ["leave_early"] },
  { key: "counter_fix", part: "join", text: "If your present company fixed this, would you stay?", options: ["Yes, I would stay", "I might stay", "No, I would still leave"], shows: "choices", employer_sees: "Whether a counter-offer needs attention", checks: ["other_choices"], phrases: { "Yes, I would stay": "A counter-offer needs attention", "I might stay": "A counter-offer may need attention", "No, I would still leave": "A counter-offer is unlikely to change the decision" } },
  { key: "other_offers", part: "join", text: "Are you speaking with other companies now?", options: ["No", "Yes, in early talks", "Yes, in final rounds", "Yes, I hold an offer"], shows: "answer", employer_sees: "The answer", checks: ["other_choices"] },
  { key: "two_offers", part: "join", text: "If you had two offers today, how would you choose?", options: [...TOP, "Joining date", "Company stability"], shows: "topic", employer_sees: "Private. Only what will decide it", checks: ["other_choices"] },
  { key: "heard", part: "join", text: "What have you heard about this company? Is there anything you want cleared up? Please do not give names.", options: ["Nothing in particular", "Work culture", "Pay and increments", "Growth and promotion", "Job security", "Leadership", "Work hours and load", "Support for the role", "Policies"], shows: "topic", employer_sees: "Private. Only the topic", checks: ["fit_job_company"] },
  { key: "must_be_true", part: "stay", text: "What must be true for you to stay for the period this employer expects? Choose up to two.", options: ["A clear path to grow", "Regular pay increases", "The role as described", "A supportive manager", "A stable team", "Location or flexibility"], shows: "answer", employer_sees: "Both sides, with any difference", checks: ["leave_early"], pick: 2 },
  { key: "growth", part: "stay", text: "Where do you want to be in two or three years?", options: ["Same work, larger scope", "The next grade", "Leading a team", "A deeper specialist", "Not sure yet"], shows: "answer", employer_sees: "The answer, beside the growth the role offers", checks: ["career_growth"] },
  { key: "manager", part: "stay", text: "Which way of working with a manager helps you most?", options: ["Close guidance", "Regular check-ins", "Freedom with clear goals", "No strong preference"], shows: "answer", employer_sees: "The answer, beside the role's manager style", checks: ["manager_fit"] },
  { key: "daily_work", part: "stay", text: "Do you know the daily work of this role, including its hard parts, and does it suit you?", options: ["I know it and it suits me", "Most of it suits me, and I have questions", "I do not know it well yet", "Some of it does not suit me"], shows: "answer", employer_sees: "The answer", checks: ["daily_work", "true_picture"] },
  { key: "hiring", part: "join", text: "How has this hiring process been for you so far?", options: ["Clear and quick", "Fine so far", "Slow or unclear"], shows: "answer", employer_sees: "The answer", checks: ["hiring_experience"] },
];
const JOIN_STAY_QUESTIONS = QUESTIONS.map(({ shows, phrases: _phrases, pick = 1, ordered = false, ...rest }) => ({
  ...rest, pick, ordered, private: shows !== "answer", notice: shows === "topic" ? PRIVATE : shows === "choices" ? CHOICE_ONLY : null,
}));

function joinStayState(application: Application) {
  const runtime = readRuntime(application);
  return {
    intro: "About twelve short questions about joining and staying. Choose an answer, and add one short explanation if you like. You can skip any question.",
    questions: JOIN_STAY_QUESTIONS,
    answers: runtime.joinStay,
    finished: runtime.joinStayFinished,
    due: !runtime.joinStayFinished && application.assessment.status === "invited",
  };
}

const lowerFirst = (word: string) => (/^.[A-Z]/.test(word) ? word : word.charAt(0).toLowerCase() + word.slice(1));
const listed = (words: string[]) => [words[0], ...words.slice(1).map(lowerFirst)].join(", ");

/** One answer as every employer account reads it: a private answer is its topic only. */
function joinStayWords(question: DemoQuestion, answer: unknown): string {
  const given = answer as { choices?: string[]; explanation?: string | null } | null;
  if (!given?.choices?.length) return "The candidate chose not to answer.";
  const words = given.choices.map((choice) => question.phrases?.[choice] ?? choice);
  if (question.shows === "topic") {
    return words[0] === "Nothing in particular" ? "Private answer. No topic raised." : `Private answer. Topic for discussion: ${lowerFirst(listed(words))}.`;
  }
  return question.shows === "answer" && given.explanation ? `${listed(words)}. "${given.explanation}"` : `${listed(words)}.`;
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
  const explanation = (answer as { explanation?: unknown } | null)?.explanation;
  if (typeof explanation === "string" && (explanation.length > 400 || explanation.trim().split(/\s+/).length > 40)) throw refuse(422, "Keep the explanation to 40 words or fewer.");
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
      QUESTIONS.filter((question) => question.key in runtime.joinStay).map((question) => [question.text, joinStayWords(question, runtime.joinStay[question.key])]),
    );
    return joinStayState(application);
  }),
);

// ── What every step of the interview needs ──────────────────────────────────

/** Invited and agreed: what every step of the assessment itself needs. */
export function ready(state: DemoState, application: Application) {
  invited(state, application);
  if (!application.assessment.consentedAt) {
    throw refuse(409, "Before this assessment can begin you need to review and accept the consent terms. Please go back to the consent step and accept them.");
  }
}

// ── The invitation link from the email ──────────────────────────────────────

const mask = (email: string) => email.replace(/^(.{2})[^@]*/, "$1***");

route("GET", "/api/v2/assessments/invitations/:token", ({ params }) => {
  const state = getState();
  const invited = invitedApplication(state, params.token);
  const job = invited && findJob(state, invited.application.jobId);
  if (!invited || !job) {
    return { state: "invalid", invited_email: null, redirect_to: null, invited_email_masked: null, signed_in_email: null, job_title: null, company_name: null, message: "This link is not one of ours. Open the latest email from the hiring team." };
  }
  const { application, email: invitedEmail } = invited;
  const context = { invited_email: null as string | null, job_title: job.title, company_name: findCompany(state, job.companyId)?.name ?? null, invited_email_masked: null as string | null, signed_in_email: null as string | null };
  const out = (stateWord: string, message: string, redirect: string | null = null) => ({ ...context, state: stateWord, redirect_to: redirect, message });
  if (invited.replaced) return out("replaced", "If you are expecting an assessment, please open the latest email from the hiring team.");
  const who = signedIn();
  if (!who || who.portal !== "candidate") {
    context.invited_email = invitedEmail;
    return out("needs_auth", "Sign in with the email address this invitation was sent to, and you will come straight back here.");
  }
  context.signed_in_email = sessionUser(state)?.user.email ?? null;
  if (who.personaId !== application.candidateId) {
    context.invited_email_masked = mask(invitedEmail);
    return out("wrong_account", "This invitation was sent to a different email address. Sign out, then sign in with that address. If your Vivekium account uses another email, ask the hiring team to change the email on the invitation to the one you sign in with.");
  }
  const { status } = application.assessment;
  if (status === "not invited") return out("not_invited", "The hiring team has not invited this application to an assessment yet.");
  if (status === "complete") return out("completed", "You have already completed this assessment. Your answers are with the hiring team.", `/portal/applications?application=${application.id}`);
  const assessment = `/portal/assessments/${application.id}`;
  if (status === "in progress") return out("in_progress", "You have started this assessment. Carry on from the question you are on.", assessment);
  if (jobClosed(state, application)) return out("window_closed", "This job posting has closed, so the assessment is no longer open. Nothing you have already sent is lost.");
  return out("ready", "Your assessment is ready. It is an AI interview of up to ninety minutes.", assessment);
});

// ── Conversation notes: what is noted and the session; what is recorded is
// decided in candidate-interview.ts and worded in ../proctoring.ts ──────────

export const CONFIG = {
  focus_loss_ignore_under_seconds: 2,
  display_check_interval_seconds: 5,
  heartbeat_interval_seconds: 10,
  mouse_sample_hz: 10,
  max_keystroke_samples: 2000,
  event_batch_max: 50,
};

/** What the candidate is told is noted (`phrasing.candidate_rules`). */
export const RULES = [
  "We note if you leave the screen or paste text.",
  "Please answer on one device.",
];

/** The interview never pauses for a device: a lost microphone only hides the mic. */
export const NO_PAUSE = { paused: false, message: null, grace_deadline_at: null, pauses_used: 0, max_pauses: 0 };
export const PROCTORING = "/api/v2/proctoring";

route("GET", `${PROCTORING}/config`, () => ({ config: CONFIG, candidate_rules: RULES }));

route("POST", `${PROCTORING}/links/:id/session`, ({ params, body }) => {
  if ((body as { consent?: unknown } | undefined)?.consent !== true) throw refuse(422, "Agree to what is noted before you start.");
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
      consented_at: application.assessment.consentedAt ?? now(),
      config: CONFIG,
      pause: NO_PAUSE,
    };
  });
});

// ── The candidate's side of the report download choice (V-13) ──────────────

const TICK_TEXT = TERMS.statements[4];
const UNDERTAKING = "I will delete my copy when the job closes, and will not use it for another job or purpose.";

function myAccess(application: Application) {
  const runtime = readRuntime(application);
  const consented = application.assessment.reportDownload && !runtime.downloadWithdrawn;
  return {
    report_download: application.assessment.consentedAt ? (runtime.downloadWithdrawn ? "Withdrawn" : consented ? "Consented" : "Did not consent") : null,
    tick_text: TICK_TEXT,
    employer_request: null,
    undertaking: UNDERTAKING,
    bgv_follow_up: { prompt: null, employers: [] },
  };
}

const ACCESS = "/api/v2/report-access/me/links/:id";
route("GET", ACCESS, ({ params }) => myAccess(myApplication(getState(), params.id)));
route("POST", `${ACCESS}/request`, () => {
  throw refuse(409, "There is no request from the employer to answer.");
});
