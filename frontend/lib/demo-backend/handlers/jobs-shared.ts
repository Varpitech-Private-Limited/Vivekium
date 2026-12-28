// What the company hiring routes share: who may reach a job and do what on it
// (the server's `services/job_access.py`), and the job in the product's shape.
import { permissions } from "@/lib/demo-sim/access";
import { findCompany, findJob } from "@/lib/demo-sim/actions";
import { frozenReason, jobStatus, reaches, seatOn, setupOf, visibleJobs } from "@/lib/demo-sim/hiring";
import type { JobSetup } from "@/lib/demo-sim/seed-hiring";
import { getState } from "@/lib/demo-sim/store";
import type { Application, DemoState, Job } from "@/lib/demo-sim/types";
import { CAPABILITIES, holds, kindOf, type StaffMember } from "@/lib/demo-sim/workspace";
import type { Approval } from "@/lib/job-access";
import { refuse } from "../router";
import { sharingOf } from "./candidate-assessment";
import { me, origin } from "./workspace-shared";

export const now = () => new Date().toISOString();
const DAY = 86_400_000;

/** The job role an account role serves in by nature (`NATURAL_JOB_ROLE`). */
const NATURAL: Record<string, string> = {
  recruiter: "recruiter", hiring_manager: "hiring_manager", interview_manager: "interview_manager", coordinator: "coordinator",
  recruitment_manager: "hr_manager", hr_manager: "head_hr", chro: "chro", cxo: "cxo", ceo: "ceo", md: "md", bgv_officer: "bgv_officer",
};

/** Everything this person may do on this job. */
export function permissionsOn(s: DemoState, member: StaffMember, job: Job): string[] {
  const seat = seatOn(s, member, job.id);
  if (!seat || member.role === "client") return CAPABILITIES.filter((code) => holds(member, code));
  const template = new Map(permissions(s, job.companyId, seat.role).map((item) => [item.code, item]));
  return CAPABILITIES.filter((code) => {
    const row = template.get(code);
    if (!row) return holds(member, code);
    if (row.locked_reason) return false;
    if (code in seat.permissions) return seat.permissions[code];
    return holds(member, code) && (NATURAL[member.role] === seat.role || row.allowed);
  });
}

/** Whether this person may do `capability` on the job, or the application's job, with this id. */
export function mayOn(s: DemoState, member: StaffMember, id: string, capability: string): boolean {
  const job = findJob(s, s.applications.find((item) => item.id === id)?.jobId ?? id);
  return job ? permissionsOn(s, member, job).includes(capability) : holds(member, capability);
}

/** Why an open integrity finding holds an application's stage, or null (`services/dashboard.py`, `integrity_hold`).
 *  A withdrawn consent hides the finding and never lifts the lock. */
export function integrityHold(s: DemoState, app: Application): string | null {
  const finding = s.hiring.findings?.[app.id];
  if (!finding || finding.disposition) return null;
  return sharingOf(app).read ? "An HR Manager must record a decision before this stage can change." : "Pending integrity review, HR Manager only";
}

/** Approvals as the server lists them: of the jobs this person may see, with a name only for its approver and whoever may read the profile. */
export const approvalsFor = (s: DemoState, member: StaffMember, items: Approval[]): Approval[] => {
  const seen = new Set(visibleJobs(s, member).map((job) => job.id));
  return items
    .filter((item) => seen.has(item.job_id))
    .map((item) => (item.mine || mayOn(s, member, item.job_id, "view_review_screen") ? item : { ...item, candidate_name: null }));
};

/** The job as this person reaches it, or the 404 the server sends for a job that is not theirs. */
export function reachable(s: DemoState, member: StaffMember, jobId: string): Job {
  const job = findJob(s, jobId);
  if (!job || !reaches(s, member, job)) throw refuse(404, "Not found");
  return job;
}

/** The signed-in person, the job, and a 403 unless they may do `capability` on it. */
export async function onJob(jobId: string, capability?: string, sentence = "Your role on this job does not include this.") {
  const member = me();
  const s = getState();
  const job = reachable(s, member, jobId);
  if (capability && !(await permissionsOn(s, member, job)).includes(capability)) throw refuse(403, sentence);
  return { member, job, s };
}

/** The jobs this person reaches, newest first. */
export const jobsFor = (s: DemoState, member: StaffMember) =>
  visibleJobs(s, member).sort((a, b) => b.postedAt.localeCompare(a.postedAt));

// The job in the product's shape -------------------------------------------------

const MODE_WORDS: Record<Job["mode"], string> = { Office: "Work from office", Remote: "Work from home", Hybrid: "Hybrid" };
export const MODE_OF: Record<string, Job["mode"]> = { "Work from office": "Office", "Work from home": "Remote", Hybrid: "Hybrid" };

const list = (value: string | string[]) => (Array.isArray(value) ? value : value ? [value] : []);

/** The JD as the one markdown document the product edits. */
export function markdownOf(jd: Job["jd"]): string {
  const section = (title: string, body: string) => (body.trim() ? `## ${title}\n\n${body.trim()}` : "");
  return [
    section("About the role", jd.description),
    section("Responsibilities", list(jd.responsibilities).map((item) => `- ${item}`).join("\n")),
    section("Education", jd.education),
    section("Experience", jd.experience_years),
    section("Skills", jd.skills.map((item) => `- ${item}`).join("\n")),
  ].filter(Boolean).join("\n\n");
}

/** The sections back out of a document, as the server derives them. */
export function sectionsOf(markdown: string): Partial<Job["jd"]> {
  const parts = new Map<string, string>();
  let heading = "about";
  for (const line of markdown.split(/\r?\n/)) {
    const found = /^#{1,6}\s+(.+)$/.exec(line.trim());
    if (found) heading = found[1].toLowerCase();
    else parts.set(heading, `${parts.get(heading) ?? ""}${line}\n`);
  }
  const pick = (heard: RegExp) => [...parts].find(([name]) => heard.test(name))?.[1].trim() ?? "";
  const bullets = (text: string) => text.split("\n").map((line) => line.replace(/^\s*[-*]\s*/, "").trim()).filter(Boolean);
  const description = pick(/about|role|summary|overview/) || [...parts.values()][0]?.trim() || "";
  return {
    description,
    responsibilities: bullets(pick(/responsib/)),
    education: pick(/education|qualif/),
    experience_years: pick(/experience/),
    skills: bullets(pick(/skill/)),
  };
}

/** "5+ years" or "2 to 5 years" as a band, when the setup has none. */
export function experienceOf(job: Job, setup: JobSetup): [number | null, number | null] {
  if (setup.experience) return setup.experience;
  const text = job.jd.experience_years;
  const range = /(\d+)\s*(?:to|-)\s*(\d+)/.exec(text);
  if (range) return [Number(range[1]), Number(range[2])];
  const plus = /(\d+)\s*\+/.exec(text);
  return plus ? [Number(plus[1]), Number(plus[1]) + 4] : [null, null];
}

/** The fixed 30-day posting window and its 5-day grace period (`services/job_posting.py`). */
export function postingOf(setup: JobSetup) {
  const start = setup.renewedAt ?? setup.publishedAt;
  if (!start) {
    return { posting_start_date: null, posting_end_date: null, grace_period_end_date: null, posting_status: null, days_until_posting_ends: null, days_until_grace_ends: null, posting_summary: null };
  }
  const end = Date.parse(start) + 30 * DAY;
  const grace = end + 5 * DAY;
  const at = Date.now();
  const days = (until: number) => Math.max(0, Math.ceil((until - at) / DAY));
  const status = setup.closedAt ? "closed" : at < end ? "active" : at < grace ? "grace_period" : "expired";
  const plural = (n: number) => `${n} more ${n === 1 ? "day" : "days"}`;
  const summary = {
    closed: "Closed. The requirement was met, so no new applications are accepted. Your team keeps every candidate already in the pipeline.",
    active: `Live for ${plural(days(end))}. Applicants can edit for 5 days after that.`,
    grace_period: `Posting closed, no new applications. Existing applicants can edit for ${plural(days(grace))}.`,
    expired: "Expired. Visible to your team only; candidates can no longer see it.",
  }[status];
  return {
    posting_start_date: start,
    posting_end_date: new Date(end).toISOString(),
    grace_period_end_date: new Date(grace).toISOString(),
    posting_status: status,
    days_until_posting_ends: days(end),
    days_until_grace_ends: days(grace),
    posting_summary: summary,
  };
}

/** Whether a job activated from an earlier one states exactly what it did, so their reports can be compared. */
function sameAsEarlier(s: DemoState, job: Job): boolean {
  const setup = setupOf(s, job.id);
  const earlier = s.jobs.find((item) => item.id === setup.previousJobId);
  if (!earlier) return false;
  const before = setupOf(s, earlier.id);
  return earlier.title === job.title && before.grade === setup.grade && JSON.stringify(before.skills) === JSON.stringify(setup.skills) && JSON.stringify(earlier.jd) === JSON.stringify(job.jd);
}

/** Where a job is in its 30 days and the server's days-left line (`job_posting.validity`). Closing or holding never stops the days. */
export function validityOf(setup: JobSetup, at = Date.now()): { state: "draft" | "active" | "on_hold" | "closed" | "over"; left: number; sentence: string | null } {
  const start = setup.renewedAt ?? setup.publishedAt;
  if (!start) return { state: "draft", left: 0, sentence: null };
  const end = Date.parse(start) + 30 * DAY;
  if (at > end) return { state: "over", left: 0, sentence: "30 days are over for this job" };
  const left = Math.max(1, Math.ceil((end - at) / DAY));
  const sentence = `${left} ${left === 1 ? "day" : "days"} left for this job`;
  return { state: setup.closedAt ? "closed" : setup.heldAt ? "on_hold" : "active", left, sentence };
}

// What may not begin on a held, closed or expired job (`job_posting.py`,
// `assessment_invitations.py`, `assessment_conversation/turns.py`), verbatim.
export const START_CLOSED_DETAIL = "This job has closed, so this interview can no longer be started.";
export const START_ON_HOLD_DETAIL = "This job is on hold, so this assessment cannot be started now. You can start it once the hiring team takes the job off hold.";
export const START_OVER_DETAIL = "The 30 days for this job are over, so this assessment can no longer be started.";
export const INVITE_CLOSED_DETAIL =
  "This job is closed, so nobody new can be invited to its assessment. Its assessment records are no longer available to the team, and a report written now could not be read.";
export const INVITE_ON_HOLD_DETAIL = "This job is on hold, so nobody can be sent the assessment until the hold is removed.";
export const INVITE_OVER_DETAIL = "30 days are over for this job, so no new assessment can be sent. Activate it as a new job to send more.";

/** Why a candidate who has not started may not start, or null. One already started may finish. */
export function startRefusal(setup: JobSetup): string | null {
  if (setup.closedAt || setup.archivedAt) return START_CLOSED_DETAIL;
  const { state } = validityOf(setup);
  return state === "on_hold" ? START_ON_HOLD_DETAIL : state === "over" ? START_OVER_DETAIL : null;
}

/** Why no new assessment may be sent for this job, or null. */
export function invitationRefusal(setup: JobSetup): string | null {
  if (setup.closedAt) return INVITE_CLOSED_DETAIL;
  const { state } = validityOf(setup);
  return state === "on_hold" ? INVITE_ON_HOLD_DETAIL : state === "over" ? INVITE_OVER_DETAIL : null;
}

export const isPublished = (setup: JobSetup) => jobStatus(setup) === "Published";
export const applyUrl = (jobId: string) => `${origin()}/apply/${jobId}`;

/** The company sections the job shows: its own, or the company profile's. */
export function narrativeOf(s: DemoState, job: Job, setup: JobSetup) {
  const company = findCompany(s, job.companyId);
  const own = setup.sections ?? {};
  return {
    about_company: own.about_company ?? company?.about ?? null,
    work_life: own.work_life ?? company?.culture ?? null,
    benefits: own.benefits ?? company?.benefits ?? null,
    overridden_sections: Object.keys(own),
  };
}

/** `JobDetailOut`: the job as `GET /jobs/{id}` returns it. */
export function jobOut(s: DemoState, job: Job) {
  const setup = setupOf(s, job.id);
  const [min, max] = experienceOf(job, setup);
  const published = Boolean(setup.publishedAt);
  // `live_job_url`: no link once the public page answers 404.
  const live = isPublished(setup) && postingOf(setup).posting_status === "active";
  const [payMin, payMax] = setup.pay ?? [setup.analysis.payMin ? Number(setup.analysis.payMin) : null, setup.analysis.payMax ? Number(setup.analysis.payMax) : null];
  const jd = {
    description: job.jd.description,
    reporting_to: setup.reportingTo,
    reportees: "",
    role: job.title,
    responsibilities: list(job.jd.responsibilities),
    accountabilities: [],
    education: job.jd.education,
    skills: [...job.jd.skills],
    experience_years: job.jd.experience_years,
  };
  return {
    id: job.id,
    title: job.title,
    department: job.department,
    department_id: job.department,
    status: published ? "ratified" : "draft",
    requirement_period: setup.period,
    created_by: null,
    ratified_at: setup.publishedAt,
    archived_at: setup.archivedAt,
    assessment_status: "ready_for_candidates",
    assessment_grade: null,
    experience_min_years: min,
    experience_max_years: max,
    created_at: job.postedAt,
    grade: setup.grade || null,
    public_url: live ? applyUrl(job.id) : null,
    public_application_url: live ? applyUrl(job.id) : null,
    jd_markdown: setup.jdMarkdown ?? markdownOf(job.jd),
    ...postingOf(setup),
    closed_at: setup.closedAt,
    closed_reason: setup.closedReason ?? null,
    held_at: setup.heldAt ?? null,
    validity_state: validityOf(setup).state,
    validity_sentence: validityOf(setup).sentence,
    previous_job_id: setup.previousJobId ?? null,
    same_details_as_earlier: setup.previousJobId ? sameAsEarlier(s, job) : null,
    requisition: null,
    role_classification: kindOf(job),
    credit_cost_per_report: 1,
    jd_json: jd,
    jd,
    compensation_json: null,
    compensation: null,
    hiring_team: setup.hiringTeam ?? [],
    pay_min_inr: payMin,
    pay_max_inr: payMax,
    work_mode: setup.workMode ?? MODE_WORDS[job.mode],
    work_location: setup.location ?? job.location,
    ...narrativeOf(s, job, setup),
  };
}

/** The first application's date fixes the JD and the skills; the server's sentence says so. */
export function frozenOf(s: DemoState, jobId: string) {
  const reason = frozenReason(s, jobId);
  const first = s.applications.filter((item) => item.jobId === jobId).map((item) => item.appliedAt).sort()[0] ?? null;
  return { frozen: Boolean(reason), frozen_at: first, frozen_reason: reason };
}
