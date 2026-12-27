// What the Company Workspace's hiring pages do. Every function that takes a
// draft edits it, so call it inside `act` or `update`. One that refuses throws
// an Error whose message is the sentence to show; nothing is then saved.
// The words of an analysis are in `hiring-report.ts`.
import { findCandidate, findCompany, findJob, moveStage, openThread, sendEmail, sendMessage } from "./actions";
import { day } from "./format";
import { JOHN } from "./seed";
import { CHECK_ITEMS, newSetup, type AnalysisSettings, type JobSetup } from "./seed-hiring";
import { newId } from "./store";
import type { Application, Candidate, Company, DemoEmail, DemoState, Grade, Job, JobFamily } from "./types";
import { acceptInvite, addOwner, buyPlan, departmentsOf, findStaff, holds, type StaffMember } from "./workspace";

const now = () => new Date().toISOString();

export const seatOn = (state: DemoState, member: StaffMember, jobId: string) =>
  state.access.assignments.find((item) => item.jobId === jobId && item.staffId === member.id);

/** Whether this job exists for this person: assigned, or company-wide, and inside a department head's department. */
export function reaches(state: DemoState, member: StaffMember, job: Job): boolean {
  if (job.companyId !== member.companyId) return false;
  if (member.role === "functional_head" && member.department && job.department !== member.department) return false;
  return member.role === "client" || holds(member, "view_all_jobs") || Boolean(seatOn(state, member, job.id));
}

/** The jobs this person may see. Every page reads jobs, and so candidates and analyses, through this. */
export const visibleJobs = (state: DemoState, me: StaffMember | undefined): Job[] =>
  me ? state.jobs.filter((job) => reaches(state, me, job)) : [];

/** The same, without the archived ones: for summaries. */
export const currentJobs = (state: DemoState): Job[] => workspace(state).jobs.filter((job) => !setupOf(state, job.id).archivedAt);

/** The person viewing the workspace, their company and the jobs they may see. */
export function workspace(state: DemoState): { me: StaffMember | undefined; company: Company | undefined; jobs: Job[] } {
  const me = findStaff(state, state.session.company);
  const company = findCompany(state, me?.companyId);
  return { me, company, jobs: visibleJobs(state, me) };
}

// The job --------------------------------------------------------------------

const NO_SETUP = newSetup();
export const setupOf = (state: DemoState, jobId: string): JobSetup => state.hiring.setups[jobId] ?? NO_SETUP;

/** What this application is assessed, graded and reported on: its cycle's kept
 *  inputs, or the job as it stands while no run has matched it. The server's
 *  `evaluation_cycles.inputs_for`. */
export function inputsFor(state: DemoState, application: Application): { job: Job | undefined; setup: JobSetup; company: string | undefined } {
  const job = findJob(state, application.jobId);
  const setup = setupOf(state, application.jobId);
  const version = state.hiring.matchedIn?.[application.id];
  const kept = state.hiring.cycles?.[application.jobId]?.find((cycle) => cycle.version === version)?.kept;
  return kept ? { ...kept, setup: { ...setup, ...kept.setup } } : { job, setup, company: job && findCompany(state, job.companyId)?.name };
}

/** Whether every step of the newest request of this kind on the job was approved. */
export function isApproved(state: DemoState, jobId: string, workflow: "requisition" | "framework"): boolean {
  const asked = state.access.approvals.filter((item) => item.jobId === jobId && item.workflow === workflow);
  const newest = asked.map((item) => item.requestedAt).sort().at(-1);
  return asked.length > 0 && asked.every((item) => item.requestedAt !== newest || item.status === "approved");
}

function edit(draft: DemoState, jobId: string): { job: Job; setup: JobSetup } {
  const job = findJob(draft, jobId);
  if (!job) throw new Error("Not found");
  return { job, setup: (draft.hiring.setups[jobId] ??= newSetup()) };
}

export type JobStatus = "Archived" | "Draft" | "Published" | "Closed";
export function jobStatus(setup: JobSetup): JobStatus {
  if (setup.archivedAt) return "Archived";
  if (setup.closedAt) return "Closed";
  return setup.publishedAt ? "Published" : "Draft";
}

/** Candidates see a job only while it is published and not on hold. */
export function syncStatus(job: Job, setup: JobSetup) {
  job.status = jobStatus(setup) === "Published" && !setup.heldAt ? "Open" : setup.publishedAt ? "Closed" : "Draft";
}

/** The first application fixes what every candidate is compared with. */
export function frozenReason(state: DemoState, jobId: string): string | null {
  const first = state.applications.filter((item) => item.jobId === jobId).map((item) => item.appliedAt).sort()[0];
  return first
    ? `The job description and skills were fixed on ${day(first)}, when the first candidate applied, so that everyone is assessed on the same terms.`
    : null;
}

function editUnfrozen(draft: DemoState, jobId: string) {
  const reason = frozenReason(draft, jobId);
  if (reason) throw new Error(reason);
  return edit(draft, jobId);
}

export interface JobDetails {
  title: string;
  department: string;
  location: string;
  mode: Job["mode"];
  grade: string;
  period: string;
  reportingTo: string;
}

const FAMILIES: [RegExp, JobFamily][] = [
  [/data|analyst|analytics|planning/i, "data"],
  [/sales|account manager|business development|partnerships?/i, "sales"],
  [/support|customer|care\b/i, "support"],
  [/finance|audit|controller|tax|accountant/i, "finance"],
  [/\bhr\b|people|talent|recruit/i, "people"],
];
/** Which conversation the assessment uses. */
export const familyFor = (title: string, department: string): JobFamily =>
  (FAMILIES.find(([heard]) => heard.test(title)) ?? FAMILIES.find(([heard]) => heard.test(department)))?.[1] ?? "engineering";

/** Picked from the company's list, never typed in. A job keeps a department removed since. */
function pickDepartment(draft: DemoState, companyId: string, name: string, current?: string): void {
  if (name !== current && !departmentsOf(draft, companyId).includes(name)) {
    throw new Error("Choose one of your company's departments. Your Super Admin adds them on the Hiring Team page.");
  }
}

export function createJob(draft: DemoState, details: JobDetails, jd: Job["jd"]): string {
  const { company } = workspace(draft);
  if (!company) throw new Error("Choose a company workspace first.");
  pickDepartment(draft, company.id, details.department);
  const id = newId("job");
  const { grade, period, reportingTo, ...job } = details;
  draft.jobs.unshift({ ...job, id, companyId: company.id, family: familyFor(job.title, job.department), status: "Draft", postedAt: now(), jd });
  draft.hiring.setups[id] = { ...newSetup(), grade, period, reportingTo, skills: { must: jd.skills.slice(0, 5), nice: [], behavioural: [] } };
  return id;
}

export function duplicateJob(draft: DemoState, jobId: string): string {
  const { job, setup } = edit(draft, jobId);
  const id = newId("job");
  draft.jobs.unshift({ ...structuredClone(job), id, title: `${job.title} (copy)`, status: "Draft", postedAt: now() });
  draft.hiring.setups[id] = {
    ...structuredClone(setup), publishedAt: null, closedAt: null, archivedAt: null, linkAt: null,
    // The copy keeps what the company confirmed and agreed; only the lock is undone.
    analysis: {
      ...structuredClone(setup.analysis), locked: false,
      resultsConfirmed: setup.analysis.resultsConfirmed ?? setup.analysis.locked,
      gradesAgreed: setup.analysis.gradesAgreed ?? setup.analysis.locked,
    },
  };
  return id;
}

export function setArchived(draft: DemoState, jobId: string, archived: boolean): void {
  const { job, setup } = edit(draft, jobId);
  setup.archivedAt = archived ? now() : null;
  syncStatus(job, setup);
}

export function closeJob(draft: DemoState, jobId: string): void {
  const { job, setup } = edit(draft, jobId);
  setup.closedAt = now();
  syncStatus(job, setup);
}

export function saveJd(draft: DemoState, jobId: string, jd: Omit<Job["jd"], "skills">): void {
  const { job } = editUnfrozen(draft, jobId);
  job.jd = { ...jd, skills: job.jd.skills };
}

export function saveDetails(draft: DemoState, jobId: string, details: JobDetails): void {
  const { job, setup } = editUnfrozen(draft, jobId);
  const { grade, period, reportingTo, ...rest } = details;
  pickDepartment(draft, job.companyId, rest.department, job.department);
  Object.assign(job, rest, { family: familyFor(rest.title, rest.department) });
  Object.assign(setup, { grade, period, reportingTo });
}

/** The internal matrix only. The skills a candidate reads are the JD's own (`job.jd.skills`). */
export function saveSkills(draft: DemoState, jobId: string, skills: JobSetup["skills"]): void {
  const { setup } = editUnfrozen(draft, jobId);
  if (skills.must.length === 0) throw new Error("Add at least one must-have skill before saving.");
  setup.skills = skills;
  setup.skillsSaved = true;
}

// Simulated drafting: written from what was typed, with no model behind it. ---

const sentence = (text: string) => (/[.!?]$/.test(text.trim()) ? text.trim() : `${text.trim()}.`);

export function draftJd(details: Pick<JobDetails, "title" | "department" | "reportingTo">, skills: string[], brief: string, experience: string): Job["jd"] {
  const [first = "the work", second = "the team's standards"] = skills;
  return {
    description: [
      `As ${details.title} you will join the ${details.department} team${details.reportingTo ? ` and report to the ${details.reportingTo}` : ""}.`,
      brief.trim() ? sentence(brief) : "You will own your work from the first conversation to the result, and write down what others need to know.",
    ].join(" "),
    responsibilities: [
      `Take responsibility for work that depends on ${first}`,
      `Use ${second} to improve how the team works`,
      "Agree priorities with the people who rely on this role",
      "Share progress early, including what is not going well",
    ],
    education: "Degree or equivalent experience",
    experience_years: experience || "Open",
    skills,
  };
}

export const draftSkills = (job: Job): JobSetup["skills"] => ({
  must: job.jd.skills.slice(0, 3),
  nice: job.jd.skills.slice(3, 8),
  behavioural: ["Ownership", "Clear writing", "Listening before deciding"],
});

// Publishing ------------------------------------------------------------------

/** Every step still missing before the job may be published, in order. */
export function publishBlockers(job: Job, setup: JobSetup): string[] {
  return [
    ...(job.jd.description.trim() ? [] : ["write the job description"]),
    ...(setup.skillsSaved ? [] : ["save the skills"]),
    // Build document section 3: publish stays inactive until the company confirms the five agreed results (a seeded locked job has).
    ...((setup.analysis.resultsConfirmed ?? setup.analysis.locked)
      ? []
      : ["confirm the 5 agreed results, each with its measure, definition, how it is checked, result type, target and importance"]),
  ];
}

export function publishJob(draft: DemoState, jobId: string): void {
  const { job, setup } = edit(draft, jobId);
  const missing = publishBlockers(job, setup);
  if (missing.length) throw new Error(`Before this job can be published, ${missing.join("; ")}.`);
  if (setup.archivedAt) throw new Error("Restore this job before publishing it.");
  if (draft.access.policies[job.companyId]?.requisition_approval_required && !isApproved(draft, jobId, "requisition")) {
    throw new Error("Your company approves a requisition before the job is published. Ask for approval under Team.");
  }
  setup.publishedAt = now();
  job.postedAt = setup.publishedAt;
  syncStatus(job, setup);
}

export const applyPath = (jobId: string) => `/apply/${jobId}`;

export function createApplyLink(draft: DemoState, jobId: string): void {
  const { setup } = edit(draft, jobId);
  if (jobStatus(setup) !== "Published") throw new Error("Publish this job before sharing it.");
  setup.linkAt = now();
}

// The pipeline ----------------------------------------------------------------

/** How many of the must-have skills the profile names, as a word. A skill that
 *  only a project shows counts in part; no project changes nothing. */
export function aiMatch(setup: JobSetup, candidate: Candidate | undefined, lifted: string[] = []): { grade: Grade; shown: string[] } {
  const profile = candidate?.profile;
  const text = JSON.stringify([profile?.skills, profile?.experience, profile?.summary]).toLowerCase();
  const { must } = setup.skills;
  const shown = must.filter((skill) => text.includes(skill.toLowerCase()));
  const partly = must.filter((skill) => lifted.includes(skill) && !shown.includes(skill));
  const part = must.length ? (shown.length + partly.length / 2) / must.length : 0;
  return { grade: part >= 1 ? "Very High" : part >= 0.6 ? "High" : part > 0 ? "Medium" : "Low", shown };
}

export const canInvite = (application: Application) => application.stage === "Applied" || application.stage === "In process";

export function writeToCandidate(draft: DemoState, application: Application, body: string): void {
  const thread = openThread(draft, application.candidateId, application.jobId);
  const { me } = workspace(draft);
  if (thread && me) sendMessage(draft, thread, "company", me.name, body);
}

// The analysis settings and decision ------------------------------------------

export function missingForLock({ grade, outcomes, payMin, payMax, joinStay }: AnalysisSettings): string[] {
  const complete =
    joinStay.stay_horizon_years && joinStay.needed_by_date && joinStay.max_notice_days && joinStay.notice_buyout_allowed !== undefined &&
    joinStay.decision_days_after_final_round && Object.keys(joinStay.role_offer ?? {}).length === 6;
  return [
    grade ? "" : "the job level",
    outcomes.every((text) => text.trim()) ? "" : "all five performance outcomes",
    payMin && payMax ? "" : "the pay range",
    complete ? "" : "every required Join and Stay answer",
  ].filter(Boolean);
}

export function saveAnalysis(draft: DemoState, jobId: string, settings: AnalysisSettings, lock: boolean): void {
  if (settings.payMin && settings.payMax && Number(settings.payMin) > Number(settings.payMax)) {
    throw new Error("The lowest pay is above the highest pay.");
  }
  const missing = lock ? missingForLock(settings) : [];
  if (missing.length) throw new Error(`Before locking, fill in ${missing.join(", ")}.`);
  const { setup } = edit(draft, jobId);
  if (setup.analysis.locked) throw new Error("These settings are locked.");
  setup.analysis = { ...settings, locked: lock };
}

export function draftOutcomes(job: Job): string[] {
  const usual = ["Problems are raised early and end with a lasting fix", "Colleagues can rely on what was agreed", "New work is written down for the next person", "The team learns from each project", "Progress is easy to see"];
  return [...new Set([...job.jd.responsibilities, ...usual])].slice(0, 5);
}

/** The suggested next step for each overall grade, in the product's words. */
export const NEXT_STEP: Record<Grade, { words: string; why: string }> = {
  "Very High": { words: "Proceed", why: "Arrange the next conversation while the candidate is still available." },
  High: { words: "Proceed with focus areas", why: "Arrange the next conversation and spend it on the focus areas." },
  Medium: { words: "Hold", why: "Ask the suggested questions before deciding, because parts of the picture are still open." },
  Low: { words: "Do not proceed", why: "The answers do not support this role. Speak to the candidate if you know something the assessment did not hear." },
};

// Background verification -----------------------------------------------------

/** The candidate's last two employers that have not been asked yet. */
export function employersToAsk(state: DemoState, candidate: Candidate) {
  const asked = new Set(state.hiring.checks.filter((check) => check.candidateId === candidate.id).map((check) => check.employer));
  return candidate.profile.experience.slice(0, 2).filter((job) => job.company.trim() && !asked.has(job.company));
}

export function sendCheck(draft: DemoState, candidateId: string, employer: string): void {
  const candidate = findCandidate(draft, candidateId);
  const job = candidate?.profile.experience.find((item) => item.company === employer);
  const { company } = workspace(draft);
  if (!candidate || !job || !company) throw new Error("That employer is no longer on the candidate's profile.");
  // The consents in the demo belong to its one signed-in candidate.
  if (candidateId === JOHN && !draft.consents.find((consent) => consent.key === "hr_contact_dpdp")?.given) {
    throw new Error(`${candidate.profile.name} has not agreed to their previous employers being contacted.`);
  }
  const token = newId("check");
  const slug = employer.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const hrEmail = `hr@${slug || "employer"}.example`;
  draft.hiring.checks.push({ id: token, token, candidateId, employer, title: job.title, from: job.from, to: job.to, hrEmail, sentAt: now(), answeredAt: null, answers: {} });
  sendEmail(draft, {
    to: hrEmail, toName: `${employer} HR`, from: company.name, template: "employment_check",
    data: { company: company.name, candidate: candidate.profile.name, candidateId, employer, link: `/verify-employment/${token}` },
  });
}

export const CHECK_DONE = "This verification has already been completed. Thank you; nothing further is needed.";

export function answerCheck(draft: DemoState, token: string, answers: Record<string, boolean>): void {
  const check = draft.hiring.checks.find((item) => item.token === token);
  if (!check) throw new Error("This link is not valid.");
  if (check.answeredAt) throw new Error(CHECK_DONE);
  if (CHECK_ITEMS.some((item) => item.required && !(item.key in answers))) throw new Error("Answer every required statement.");
  check.answers = answers;
  check.answeredAt = now();
}

// Joining a workspace ---------------------------------------------------------

export function registerCompany(draft: DemoState, given: { name: string; email: string; company: string; industry: string }): void {
  if (draft.companies.some((item) => item.name.toLowerCase() === given.company.toLowerCase())) {
    throw new Error(`${given.company} is already registered. Choose another name.`);
  }
  const companyId = newId("co");
  draft.companies.push({ id: companyId, name: given.company, industry: given.industry, location: "", about: "", culture: "", benefits: "" });
  const owner = addOwner(draft, companyId, given.name, given.email);
  acceptInvite(draft, owner.id);
  buyPlan(draft, owner.id, "trial");
  draft.session.company = owner.id;
}

/** The invitation behind a staff email, while the person it names still has an account. */
export function staffInvitation(state: DemoState, emailId: string | null): { email: DemoEmail; member: StaffMember } | null {
  const email = state.emails.find((item) => item.id === emailId && item.template === "staff_invite");
  const member = state.staff.find((item) => item.email === email?.to && item.status !== "disabled");
  return email && member ? { email, member } : null;
}

/** Join, or come back to a workspace already joined, as the person the email was sent to. */
export function acceptInvitation(draft: DemoState, emailId: string, name: string): void {
  const found = staffInvitation(draft, emailId);
  if (!found) throw new Error("This invitation is no longer valid. Ask for a new one.");
  if (found.member.status === "invited") acceptInvite(draft, found.member.id, name);
  draft.session.company = found.member.id;
}
