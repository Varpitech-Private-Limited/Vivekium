// Demo backend routes: the candidate portal. The board, applying, Applied
// Jobs and Updates live here; the assessment, messages, the profile and the
// public pages a candidate reaches by email are in the candidate-*.ts files
// this module loads. See ../README.md.
import { getState } from "@/lib/demo-sim/store";
import { apply, findCompany, findJob } from "@/lib/demo-sim/actions";
import { setupOf } from "@/lib/demo-sim/hiring";
import type { DemoState, Notice } from "@/lib/demo-sim/types";
import { removeBlob } from "../blobs";
import { readUpload } from "../resume-reading";
import { refuse, reply, route } from "../router";
import { jobOut } from "./jobs-shared";
import { companySlug, logoPath } from "./workspace-shared";
import { addDays, change, field, me, mine, myApplication, now, pipelineStatus, portalJob, postingWindow, productPath, timeline, visibleJob } from "./candidate-common";
import { profileFormOut, profileMissingLabels, storedResume, takeResume } from "./candidate-profile";
import "./candidate-assessment";
import "./candidate-interview";
import "./candidate-messages";
import "./candidate-misc";
import "./retention-period";

// ── The New Jobs board ──────────────────────────────────────────────────────

const words = (text: string) => text.toLowerCase().split(/[^a-z0-9+#]+/).filter(Boolean);

route("GET", "/portal/jobs", ({ query }) => {
  const state = getState();
  me(state);
  const search = (query.get("search") ?? "").trim().toLowerCase();
  const open = state.jobs.filter((job) => job.status === "Open" && postingWindow(job).status === "active");
  const found = search
    ? open.filter((job) => {
        const haystack = [job.title, job.department, job.location, findCompany(state, job.companyId)?.name ?? "", ...job.jd.skills].join(" ").toLowerCase();
        return words(search).every((word) => haystack.includes(word));
      })
    : open;
  return { jobs: found.sort((a, b) => b.postedAt.localeCompare(a.postedAt)).map((job) => portalJob(state, job)), next_cursor: null };
});

route("GET", "/portal/jobs/:id", ({ params }) => {
  const state = getState();
  me(state);
  return portalJob(state, visibleJob(state, params.id));
});

// The public job page (/apply/{id}): anyone may read a published job.
route("GET", "/jobs/public/:id", ({ params }) => {
  const state = getState();
  const job = findJob(state, params.id);
  if (!job || job.status === "Draft" || setupOf(state, job.id).archivedAt) throw refuse(404, "Job not found");
  if (job.status !== "Open" || postingWindow(job).status !== "active") throw refuse(404, "This job posting has expired");
  const out = jobOut(state, job);
  return {
    id: out.id,
    title: out.title,
    department: out.department,
    jd_json: out.jd_json,
    jd: out.jd,
    jd_markdown: out.jd_markdown,
    experience_min_years: out.experience_min_years,
    experience_max_years: out.experience_max_years,
    grade: out.grade,
    pay_min_inr: out.pay_min_inr,
    pay_max_inr: out.pay_max_inr,
    work_mode: out.work_mode,
    work_location: out.work_location,
    company_name: findCompany(state, job.companyId)?.name ?? null,
    company_logo_url: logoPath(state, job.companyId),
    about_company: out.about_company,
    work_life: out.work_life,
    benefits: out.benefits,
    created_at: out.created_at,
  };
});

// ── Applying ────────────────────────────────────────────────────────────────

const APPLICATION_FIELDS = [{ key: "role_interest", label: "Why does this role interest you?", type: "textarea" }];
const ROLE_INTEREST_MIN = 30;

function applyContext(state: DemoState, jobId: string) {
  const candidate = me(state);
  const job = visibleJob(state, jobId);
  const existing = mine(state).find((item) => item.jobId === job.id);
  const form = profileFormOut(state, candidate);
  return {
    job_id: job.id,
    already_applied: Boolean(existing),
    applied_at: existing?.appliedAt ?? null,
    application_id: existing?.id ?? null,
    resume: storedResume(candidate),
    profile_complete: form.complete,
    profile_missing: profileMissingLabels(state, candidate),
    application_fields: APPLICATION_FIELDS,
  };
}

route("GET", "/portal/jobs/:id/apply-context", ({ params }) => applyContext(getState(), params.id));

route("POST", "/portal/jobs/:id/apply", async ({ params, form }) => {
  let validation: Record<string, string> = {};
  try {
    validation = JSON.parse(field(form, undefined, "validation") || "{}") as Record<string, string>;
  } catch {
    throw refuse(422, "The answers to the application questions could not be read.");
  }
  const interest = String(validation.role_interest ?? "").trim();
  if (interest.length < ROLE_INTEREST_MIN) {
    throw refuse(422, `Tell us why this role interests you in at least ${ROLE_INTEREST_MIN} characters.`);
  }
  const reuse = field(form, undefined, "reuse_previous") === "true";
  const uploadId = field(form, undefined, "resume_upload_id");
  if (!reuse && !uploadId) throw refuse(422, "Attach a PDF or DOCX resume, or reuse the one on your profile.");
  const taken = reuse ? null : await readUpload(uploadId);
  const applied = change((draft) => {
    const candidate = me(draft);
    const job = visibleJob(draft, params.id);
    if (job.status !== "Open" || postingWindow(job).status !== "active") throw refuse(409, "Applications for this job have closed.");
    if (mine(draft).some((item) => item.jobId === job.id)) throw refuse(409, "You have already applied for this job.");
    const required = draft.consents.filter((item) => item.required && !item.key.startsWith("assessment:"));
    if (required.some((item) => !item.given)) {
      throw refuse(409, "Accept the required consents under Privacy Consent before you apply. They are needed to apply for jobs and take assessments.");
    }
    if (reuse && !candidate.profile.resume) throw refuse(422, "There is no main resume on your profile yet. Upload one instead.");
    if (taken) takeResume(candidate, taken);
    const missing = profileMissingLabels(draft, candidate);
    if (missing.length) throw refuse(409, `Complete your profile before you apply: ${missing.join(", ")}.`);
    const id = apply(draft, candidate.id, job.id);
    const application = draft.applications.find((item) => item.id === id);
    if (application) Object.assign(application, { validation: { role_interest: interest.replace(/\u2014/g, "-") } });
    return reply(201, { link_id: id, job_id: job.id, profile_id: `profile-${candidate.id}`, resume_reused: reuse });
  });
  if (taken) removeBlob(taken.key);
  return applied;
});

// ── Applied Jobs ────────────────────────────────────────────────────────────

const EDIT_DAYS = 7;

function applicationRow(state: DemoState, application: DemoState["applications"][number]) {
  const job = findJob(state, application.jobId);
  const company = findCompany(state, job?.companyId);
  const window = job ? postingWindow(job) : null;
  const editClosesAt = addDays(application.appliedAt, EDIT_DAYS);
  const daysLeft = Math.max(0, Math.ceil((new Date(editClosesAt).getTime() - Date.now()) / 86_400_000));
  const status = pipelineStatus(state, application);
  const events = timeline(state, application);
  const { assessment } = application;
  return {
    link_id: application.id,
    job_id: application.jobId,
    job_title: job?.title ?? "A closed job",
    company_name: company?.name ?? null,
    company_slug: company ? companySlug(company) : null,
    applied_at: application.appliedAt,
    status,
    stage_label: application.stage,
    status_updated_at: events.at(-1)?.at ?? application.appliedAt,
    timeline: events,
    posting_status: window?.status ?? "closed",
    posting_end_date: window?.end ?? null,
    grace_period_end_date: window?.grace ?? null,
    can_edit: application.stage === "Applied" && window?.status === "active" && daysLeft > 0,
    edit_closes_at: editClosesAt,
    days_until_edit_closes: daysLeft,
    assessment_invited: assessment.status !== "not invited" && (application.stage === "Action needed" || assessment.status === "complete"),
    assessment_completed: assessment.status === "complete",
    conversation_status: assessment.status === "complete" ? "completed" : assessment.status === "in progress" ? "active" : null,
    report_ready: false,
  };
}

route("GET", "/portal/applications", () => {
  const state = getState();
  me(state);
  return { applications: mine(state).sort((a, b) => b.appliedAt.localeCompare(a.appliedAt)).map((item) => applicationRow(state, item)) };
});

route("PATCH", "/portal/applications/:id", async ({ params, form }) => {
  const uploadId = field(form, undefined, "resume_upload_id");
  const refresh = field(form, undefined, "refresh_profile_form") === "true";
  if (!uploadId && !refresh) throw refuse(422, "Attach a new resume or choose to send your latest profile answers.");
  const taken = uploadId ? await readUpload(uploadId) : null;
  const changed = change((draft) => {
    const application = myApplication(draft, params.id);
    if (!applicationRow(draft, application).can_edit) throw refuse(409, "This application can no longer be edited.");
    const candidate = me(draft);
    if (taken) takeResume(candidate, taken);
    application.history.push({ stage: application.stage, at: now(), note: uploadId ? "The candidate sent a new resume." : "The candidate sent their latest profile answers." });
    return { link_id: application.id, job_id: application.jobId, profile_id: `profile-${candidate.id}`, resume_reused: !uploadId };
  });
  if (taken) removeBlob(taken.key);
  return changed;
});

// ── Updates ─────────────────────────────────────────────────────────────────

const PAGE_SIZE = 20;
const EMAILED = /Application received|being read|assessment is ready|decision|closed/i;

function updateOut(state: DemoState, notice: Notice) {
  const linkId = notice.href?.match(/(app-[\w-]+)/)?.[1];
  const application = linkId ? state.applications.find((item) => item.id === linkId) : undefined;
  const job = application ? findJob(state, application.jobId) : undefined;
  return {
    id: notice.id,
    kind: notice.title === "New message" ? "message" : application ? "application_status" : "notice",
    title: notice.title,
    body: notice.body,
    link_path: productPath(notice.href),
    job_title: job?.title ?? null,
    company_name: findCompany(state, job?.companyId)?.name ?? null,
    emailed: EMAILED.test(notice.title),
    read_at: notice.read ? notice.at : null,
    unread: !notice.read,
    created_at: notice.at,
  };
}

const myNotices = (state: DemoState) => {
  const id = me(state).id;
  return state.notices.filter((notice) => notice.to === id).sort((a, b) => b.at.localeCompare(a.at));
};

route("GET", "/portal/updates", ({ query }) => {
  const state = getState();
  const all = myNotices(state);
  const page = Math.max(1, Number(query.get("page") ?? 1) || 1);
  return {
    updates: all.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((notice) => updateOut(state, notice)),
    unread_count: all.filter((notice) => !notice.read).length,
    total: all.length,
    page,
    page_size: PAGE_SIZE,
    has_next: page * PAGE_SIZE < all.length,
  };
});

route("GET", "/portal/updates/summary", () => ({ unread_count: myNotices(getState()).filter((notice) => !notice.read).length }));

route("POST", "/portal/updates/read", () =>
  change((draft) => {
    const id = me(draft).id;
    draft.notices.forEach((notice) => {
      if (notice.to === id) notice.read = true;
    });
    return { unread_count: 0 };
  }),
);

