// The routes a candidate meets around the portal: direct uploads (shared by
// every page that uploads a file), signing up, the password screens, the
// session recording the hiring team plays, and the employment form a
// previous employer's HR team fills in from their email.
import { getState } from "@/lib/demo-sim/store";
import { findJob } from "@/lib/demo-sim/actions";
import { blankProfile } from "@/lib/demo-sim/seed";
import { CHECK_DONE, answerCheck, setupOf } from "@/lib/demo-sim/hiring";
import { CHECK_ITEMS } from "@/lib/demo-sim/seed-hiring";
import { EMAIL, findStaff } from "@/lib/demo-sim/workspace";
import type { Application } from "@/lib/demo-sim/types";
import { blobUrl, createUpload, findUpload, storedBlob } from "../blobs";
import { refuse, reply, route } from "../router";
import { sessionUser, signedIn, signIn } from "../session";
import { requireSession } from "./auth";
import { addDays, change, field, now } from "./candidate-common";
import { readRuntime, recordingBlob } from "./candidate-assessment";

// ── Direct uploads (lib/direct-upload.ts) ───────────────────────────────────

const MB = 1024 * 1024;
const UPLOAD_LIMITS: Record<string, number> = {
  resume: 10 * MB,
  "sourced-resume": 10 * MB,
  "compliance-document": 20 * MB,
  "project-file": 25 * MB,
  "chat-attachment": 20 * MB,
  "kpi-file": 20 * MB,
  "company-logo": 2 * MB,
  "candidate-photo": 2 * MB,
};

route("POST", "/uploads/:kind", ({ params, body }) => {
  requireSession();
  const limit = UPLOAD_LIMITS[params.kind];
  if (!limit) throw refuse(404, "Not found");
  const filename = field(null, body, "filename");
  const contentType = field(null, body, "content_type") || "application/octet-stream";
  const size = Number((body as { size_bytes?: unknown } | undefined)?.size_bytes ?? 0);
  if (!filename) throw refuse(422, "The file has no name.");
  if (!Number.isFinite(size) || size <= 0) throw refuse(422, "The file is empty.");
  if (size > limit) throw refuse(413, `This file is larger than ${limit / MB} MB. Choose a smaller one.`);
  const upload = createUpload(params.kind, filename, contentType, size);
  return reply(201, { upload_id: upload.id, url: blobUrl(upload.key), headers: {} });
});

route("GET", "/uploads/:id", ({ params }) => {
  requireSession();
  const upload = findUpload(params.id);
  if (!upload) throw refuse(404, "Not found");
  return storedBlob(upload.key) ? { state: "ready", message: null } : { state: "pending", message: null };
});

// ── Signing up on the demo host (components/register-flow.tsx) ──────────────

/**
 * The demo's stand-in for the Firebase exchange: a new candidate, or an
 * existing sample candidate by address, signed in at once. No password is
 * kept or checked; nothing leaves the browser.
 */
route("POST", "/auth/demo/session", ({ body }) => {
  const email = field(null, body, "email").toLowerCase();
  const name = field(null, body, "full_name");
  if (field(null, body, "portal") !== "candidate") throw refuse(404, "Not found");
  if (!EMAIL.test(email)) throw refuse(422, "Enter a valid email address.");
  const personaId = change((draft) => {
    const known = draft.personas.find((persona) => persona.portal === "candidate" && persona.email.toLowerCase() === email);
    if (known) {
      if (name) throw refuse(409, "An account with this email already exists. Sign in instead.");
      return known.id;
    }
    if (!name) throw refuse(404, "No account uses this email address.");
    const id = `cand-${crypto.randomUUID().slice(0, 8)}`;
    draft.personas.push({ id, portal: "candidate", name, role: "Candidate", email, organisation: "Looking for a role", about: "Signed up on the demo." });
    draft.candidates.unshift({ id, profile: blankProfile(name, email) });
    return id;
  });
  signIn({ portal: "candidate", personaId });
  const session = sessionUser();
  if (!session) throw refuse(500, "The demo could not sign you in.");
  return session;
});

// ── Changing and resetting a password (no password exists in the demo) ─────

const CODE_SENT = "We have sent a six-digit code to your email. In the demo, any six digits are accepted.";
const sixDigits = (body: unknown) => {
  if (!/^\d{6}$/.test(field(null, body, "code"))) throw refuse(422, "Enter the six-digit code from the email.");
};
const strong = (body: unknown) => {
  const password = field(null, body, "password");
  if (password.length < 8 || !/[A-Z]/.test(password) || !/[a-z]/.test(password) || !/\d/.test(password)) {
    throw refuse(422, "Use at least 8 characters with uppercase, lowercase, and a number.");
  }
};

route("POST", "/auth/password-change/request", () => {
  requireSession();
  return { message: CODE_SENT };
});
route("POST", "/auth/password-change/verify", ({ body }) => {
  requireSession();
  sixDigits(body);
  return { change_token: `change-${crypto.randomUUID()}` };
});
route("POST", "/auth/password-change/complete", ({ body }) => {
  requireSession();
  if (!field(null, body, "change_token")) throw refuse(422, "Start again: the code was not confirmed.");
  strong(body);
  return { message: "Your password has been changed." };
});
route("POST", "/auth/password-reset/request", ({ body }) => {
  if (!EMAIL.test(field(null, body, "email"))) throw refuse(422, "Enter a valid email address.");
  return { message: "If an account uses this address, we have sent it a six-digit code. In the demo, any six digits are accepted." };
});
route("POST", "/auth/password-reset/verify", ({ body }) => {
  sixDigits(body);
  return { reset_token: `reset-${crypto.randomUUID()}` };
});
route("POST", "/auth/password-reset/complete", ({ body }) => {
  if (!field(null, body, "reset_token")) throw refuse(422, "Start again: the code was not confirmed.");
  strong(body);
  return { message: "Your password has been reset. Sign in with your new password." };
});

// ── The session recording, for the hiring team (videos.py) ──────────────────

function teamApplication(linkId: string): Application {
  requireSession();
  const state = getState();
  const who = signedIn();
  const member = who?.portal === "company" ? findStaff(state, who.personaId) : undefined;
  const application = state.applications.find((item) => item.id === linkId);
  const job = application && findJob(state, application.jobId);
  const allowed = who?.portal === "provider" || (member && job?.companyId === member.companyId);
  if (!application || !allowed) throw refuse(404, "Not found");
  return application;
}

/** A drawn sample session, captioned as one, for every seeded candidate who
 *  finished: no real person appears in it. */
const SAMPLE_VIDEO = "/demo/assessment-session.mp4";
const SAMPLE_SECONDS = 16;

/** The recording in the server's words (services/assessment_video_access.py).
 *  The candidates list and the player both read it from here. */
export function videoState(application: Application): { word: string; detail: string; stage: string } {
  const { status } = application.assessment;
  if (setupOf(getState(), application.jobId).closedAt && status === "complete") {
    return { word: "No recording", stage: "missing", detail: "The recording for this assessment has been deleted under the platform's retention and deletion policy." };
  }
  if (status === "complete") return { word: "Ready", stage: "ready", detail: "The assessment video is ready to preview." };
  if (status === "in progress") {
    return { word: "Processing", stage: "recording", detail: "The recording is still being processed. Check back shortly." };
  }
  return { word: "No recording", stage: "missing", detail: "There is no recording yet. The candidate has not finished the assessment." };
}

function videoAccess(application: Application) {
  const { recording } = readRuntime(application);
  const { word, detail, stage } = videoState(application);
  const ready = word === "Ready";
  const own = recordingBlob(recording);
  const downloadable = ready && application.assessment.reportDownload;
  const started = ["in progress", "complete"].includes(application.assessment.status);
  return {
    job_candidate_link_id: application.id,
    recording_id: started ? recording?.id ?? `recording-${application.id}` : null,
    assessment_mode: started ? "conversational" : null,
    assessment_mode_label: started ? "Conversational" : "Not started",
    video_status: word,
    video_status_detail: detail,
    video_stage: stage,
    video_stage_detail: detail,
    last_reported_at: recording?.finalizedAt ?? recording?.startedAt ?? null,
    duration_seconds: ready && !own ? SAMPLE_SECONDS : null,
    compressed_size_bytes: own?.size ?? null,
    preview_available: ready,
    download_available: downloadable,
    download_blocked_reason: ready && !downloadable ? "The candidate has not consented to the recording being downloaded for this job." : null,
    can_retry: false,
  };
}

route("GET", "/videos/links/:id", ({ params }) => videoAccess(teamApplication(params.id)));

function delivery(linkId: string, disposition: "inline" | "attachment") {
  const application = teamApplication(linkId);
  const access = videoAccess(application);
  if (!access.preview_available) throw refuse(409, access.video_status_detail);
  if (disposition === "attachment" && !access.download_available) throw refuse(403, access.download_blocked_reason ?? "Download is not available.");
  const own = recordingBlob(readRuntime(application).recording);
  return {
    url: own ? URL.createObjectURL(own) : SAMPLE_VIDEO,
    expires_in_seconds: 300,
    disposition,
    filename: disposition === "attachment" ? `assessment-${linkId}.${own ? "webm" : "mp4"}` : null,
  };
}

route("POST", "/videos/links/:id/preview", ({ params }) => delivery(params.id, "inline"));
route("POST", "/videos/links/:id/download", ({ params }) => delivery(params.id, "attachment"));
route("POST", "/api/v2/assessments/videos/recordings/:id/retry", () => {
  requireSession();
  throw refuse(409, "This recording does not need to be processed again.");
});

// ── The employment form a previous employer's HR team opens ─────────────────

route("GET", "/bgv/form/:token", ({ params }) => {
  const state = getState();
  const check = state.hiring.checks.find((item) => item.token === params.token);
  if (!check) throw refuse(404, "This link is not valid. Please use the link in the latest email.");
  if (check.answeredAt) throw refuse(409, CHECK_DONE);
  const candidate = state.candidates.find((item) => item.id === check.candidateId);
  return {
    candidate_name: candidate?.profile.name ?? null,
    employer_name: check.employer,
    designation: check.title,
    started_on: check.from,
    ended_on: check.to,
    items: CHECK_ITEMS.map(({ key, label, required }) => ({ key, label, required })),
    expires_at: addDays(check.sentAt, 14),
  };
});

route("POST", "/bgv/form/:token", ({ params, body }) => {
  const answers = (body as { answers?: unknown } | undefined)?.answers;
  if (!answers || typeof answers !== "object") throw refuse(422, "Answer every required statement.");
  const clean = Object.fromEntries(Object.entries(answers as Record<string, unknown>).map(([key, value]) => [key, value === true]));
  return change((draft) => {
    answerCheck(draft, params.token, clean);
    return { ok: true, submitted_at: now() };
  });
});
