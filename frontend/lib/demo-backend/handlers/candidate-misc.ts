// The routes a candidate meets around the portal: direct uploads (shared by
// every page that uploads a file), signing up, the password screens, the
// session recording the hiring team plays, and the employment form a
// previous employer's HR team fills in from their email.
import { getState } from "@/lib/demo-sim/store";
import { findJob } from "@/lib/demo-sim/actions";
import { CHECK_DONE, answerCheck, setupOf, visibleJobs } from "@/lib/demo-sim/hiring";
import { CHECK_ITEMS } from "@/lib/demo-sim/seed-hiring";
import { EMAIL, findStaff } from "@/lib/demo-sim/workspace";
import type { Application } from "@/lib/demo-sim/types";
import { blobUrl, createUpload, fileUrl, findUpload, storedBlob } from "../blobs";
import { refuse, reply, route } from "../router";
import { accountOf, checkCode, emailCode, issueCode, mintTicket, redeemTicket } from "../security-codes";
import { signedIn } from "../session";
import { enterCandidate, requireSession } from "./auth";
import { addDays, change, field, now } from "./candidate-common";
import { readRuntime, sharingOf } from "./candidate-assessment";
import { mayOn } from "./jobs-shared";

// ── Direct uploads (lib/direct-upload.ts) ───────────────────────────────────

const MB = 1024 * 1024;
interface UploadKind {
  megabytes: number;
  tooLarge: string;
  allowed: RegExp;
  /** The status and the words for a file of another type. */
  refused: [status: number, words: string];
}
const RESUME: UploadKind = { megabytes: 10, tooLarge: "Resume files must be 10 MB or smaller.", allowed: /\.(pdf|docx)$/i, refused: [422, "Resume files must be PDF or DOCX."] };
/** What each kind takes, in the server's words (services/direct_uploads.py). */
const UPLOAD_KINDS: Record<string, UploadKind> = {
  resume: RESUME,
  "sourced-resume": RESUME,
  "compliance-document": { megabytes: 10, tooLarge: "Compliance documents must be 10 MB or smaller.", allowed: /\.(pdf|jpe?g|png)$/i, refused: [422, "Compliance documents must be PDF, JPG or PNG, up to 10 MB."] },
  "project-file": { megabytes: 25, tooLarge: "The file is larger than the per-file limit of 25 MB.", allowed: /\.zip$/i, refused: [422, "Upload your project as a ZIP file, or give a public GitHub link."] },
  "chat-attachment": { megabytes: 25, tooLarge: "Attachments are limited to 25MB.", allowed: /\.(pdf|png|jpe?g|webp|txt|csv|docx?|xlsx)$/i, refused: [415, "That file type cannot be attached here."] },
  "kpi-file": { megabytes: 10, tooLarge: "KPI or KRA files are limited to 10MB.", allowed: /\.(pdf|docx)$/i, refused: [415, "Attach the KPI or KRA file as a PDF or DOCX."] },
  "company-logo": { megabytes: 1, tooLarge: "The logo must be 1 MB or smaller.", allowed: /\.(png|jpe?g|svg|webp)$/i, refused: [415, "Upload the logo as PNG, JPEG, SVG or WebP, up to 1 MB."] },
  "candidate-photo": { megabytes: 2, tooLarge: "Photos are limited to 2MB.", allowed: /\.(jpe?g|png|webp)$/i, refused: [415, "Upload the photo as a JPEG, PNG or WebP image."] },
};

route("POST", "/uploads/:kind", ({ params, body }) => {
  requireSession();
  const kind = UPLOAD_KINDS[params.kind];
  if (!kind) throw refuse(404, "Not found");
  const filename = field(null, body, "filename");
  const contentType = field(null, body, "content_type") || "application/octet-stream";
  const size = Number((body as { size_bytes?: unknown } | undefined)?.size_bytes ?? 0);
  if (!Number.isFinite(size) || size <= 0) throw refuse(422, "The selected file is empty.");
  if (!kind.allowed.test(filename)) throw refuse(...kind.refused);
  if (size > kind.megabytes * MB) throw refuse(413, kind.tooLarge);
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
  const known = getState().personas.some((persona) => persona.portal === "candidate" && persona.email.toLowerCase() === email);
  if (known && name) throw refuse(409, "An account with this email already exists. Sign in instead.");
  if (!known && !name) throw refuse(404, "No account uses this email address.");
  return enterCandidate(email, name);
});

// ── Changing and resetting a password (api/auth.py). No password is kept: the
// code, its email and the refusals are the product's.

const CODE_REFUSED = "That security code is not valid or has expired. Check the latest email, or ask for a new code.";
const TICKET_REFUSED = "This password change has expired. Start again and ask for a new security code.";
const masked = (email: string) => email.replace(/^(.)[^@]*@/, "$1***@");
const strong = (body: unknown) => {
  const password = field(null, body, "password");
  if (password.length < 8 || !/[A-Z]/.test(password) || !/[a-z]/.test(password) || !/\d/.test(password)) {
    throw refuse(422, "Use at least 8 characters with uppercase, lowercase, and a number.");
  }
};

/** Exchange a right code for a ticket. A wrong one is counted, so the refusal comes after the change is kept. */
function verified(purpose: "password_change" | "password_reset", subject: string, body: unknown): string {
  const ticket = change((draft) =>
    checkCode(draft, purpose, subject, field(null, body, "code")) ? mintTicket(draft, purpose, subject) : null,
  );
  if (!ticket) throw refuse(400, CODE_REFUSED);
  return ticket;
}

route("POST", "/auth/password-change/request", () => {
  const { user } = requireSession();
  const email = user.email ?? "";
  change((draft) => emailCode(draft, email, user.full_name ?? "", issueCode(draft, "password_change", user.id), "change"));
  return { message: `We sent a security code to ${masked(email)}.` };
});
route("POST", "/auth/password-change/verify", ({ body }) => ({
  change_token: verified("password_change", requireSession().user.id, body),
}));
route("POST", "/auth/password-change/complete", ({ body }) => {
  const { user } = requireSession();
  strong(body);
  if (change((draft) => redeemTicket(draft, "password_change", field(null, body, "change_token"))) !== user.id) throw refuse(400, TICKET_REFUSED);
  return { message: "Your password has been changed. Other devices have been signed out." };
});
route("POST", "/auth/password-reset/request", ({ body }) => {
  const email = field(null, body, "email").toLowerCase();
  if (!EMAIL.test(email)) throw refuse(422, "Enter a valid email address.");
  // The same answer either way; only an address with an account is written to.
  change((draft) => {
    const code = issueCode(draft, "password_reset", email);
    const name = accountOf(draft, email);
    if (name) emailCode(draft, email, name, code, "reset");
  });
  return { message: "If an account uses this address, we have sent a security code to it. Check your inbox and your spam folder." };
});
route("POST", "/auth/password-reset/verify", ({ body }) => ({
  reset_token: verified("password_reset", field(null, body, "email").toLowerCase(), body),
}));
route("POST", "/auth/password-reset/complete", ({ body }) => {
  strong(body);
  if (!change((draft) => redeemTicket(draft, "password_reset", field(null, body, "reset_token")))) throw refuse(400, TICKET_REFUSED);
  return { message: "Your password has been changed. Sign in with your new password." };
});

// ── The session recording, for the hiring team (videos.py) ──────────────────

function teamApplication(linkId: string, capability = "view_detailed_analysis"): Application {
  requireSession();
  const state = getState();
  const who = signedIn();
  const member = who?.portal === "company" ? findStaff(state, who.personaId) : undefined;
  const application = state.applications.find((item) => item.id === linkId);
  if (!application || !member || !visibleJobs(state, member).some((job) => job.id === application.jobId)) throw refuse(404, "Application not found");
  if (!mayOn(state, member, linkId, capability)) throw refuse(403, "You do not have permission to do this.");
  return application;
}

/** A drawn sample session, captioned as one, for every seeded candidate who
 *  finished: no real person appears in it. */
const SAMPLE_VIDEO = "/demo/assessment-session.mp4";
const SAMPLE_SECONDS = 17;

/** `gate.WRITING_FAILED`: the candidates list and the report page say the same. */
export const WRITING_FAILED = "The V-HINT Analysis could not be written after several attempts. Locking the job's V-HINT settings, or changing them with a reason, orders it again.";

/** The stored video in the server's words (services/assessment_video_access.py).
 *  The candidates list and the player both read it from here. Only a sample
 *  assessment taken before the AI interview has one: an interview records none. */
export function videoState(application: Application): { word: string; detail: string; stage: string } {
  const { status } = application.assessment;
  if (readRuntime(application).interview || status !== "complete") {
    return { word: "No recording", stage: "missing", detail: "The AI interview records no video." };
  }
  if (setupOf(getState(), application.jobId).closedAt && status === "complete") {
    return { word: "No recording", stage: "missing", detail: "The recording for this assessment has been deleted under the platform's retention and deletion policy." };
  }
  const { watch } = sharingOf(application);
  if (watch) return { word: "Not shared", stage: "ready", detail: watch };
  return { word: "Ready", stage: "ready", detail: "A video stored from an earlier assessment is ready to preview." };
}

function videoAccess(application: Application) {
  const { word, detail, stage } = videoState(application);
  const ready = word === "Ready";
  const { keepVideo } = sharingOf(application);
  const started = ["in progress", "complete"].includes(application.assessment.status);
  return {
    job_candidate_link_id: application.id,
    recording_id: ready ? `recording-${application.id}` : null,
    assessment_mode: started ? "conversational" : null,
    assessment_mode_label: started ? "Conversational" : "Not started",
    video_status: word,
    video_status_detail: detail,
    video_stage: stage,
    video_stage_detail: detail,
    last_reported_at: null,
    duration_seconds: ready ? SAMPLE_SECONDS : null,
    compressed_size_bytes: null,
    preview_available: ready,
    download_available: ready && keepVideo === null,
    download_blocked_reason: ready ? keepVideo : null,
    can_retry: false,
  };
}

route("GET", "/videos/links/:id", ({ params }) => videoAccess(teamApplication(params.id)));

// Conversation notes on the Candidates list: what was noted during the
// session, in words (build document 2026-12-27, items 6 and 10).
route("GET", "/api/v2/proctoring/links/:id/report", ({ params }) => {
  const application = teamApplication(params.id, "view_candidate_reports");
  if (!application.assessment.report) throw refuse(404, "The proctoring report is not ready");
  return {
    outcome: "Nothing needed attention.",
    summary: "The session ran without a break in the connection.",
    findings: { screen_browser: [], audio: [], answer_patterns: [] },
    activity_log: [],
    closing: "Identity: to be checked by the employer at the first meeting.",
  };
});

function delivery(linkId: string, disposition: "inline" | "attachment") {
  const application = teamApplication(linkId, disposition === "attachment" ? "download_reports" : undefined);
  const access = videoAccess(application);
  const { watch, keepVideo } = sharingOf(application);
  if (watch) throw refuse(403, watch);
  if (!access.preview_available) throw refuse(409, access.video_status_detail);
  if (disposition === "attachment" && keepVideo) throw refuse(403, keepVideo);
  return {
    url: SAMPLE_VIDEO,
    expires_in_seconds: 300,
    disposition,
    filename: disposition === "attachment" ? `assessment-${linkId}.mp4` : null,
  };
}

route("POST", "/videos/links/:id/preview", ({ params }) => delivery(params.id, "inline"));
route("POST", "/videos/links/:id/download", ({ params }) => delivery(params.id, "attachment"));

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
