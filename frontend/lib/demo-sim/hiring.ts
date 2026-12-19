// What the Company Workspace's hiring pages do. Every function that takes a
// draft edits it, so call it inside `act` or `update`. One that refuses throws
// an Error whose message is the sentence to show; nothing is then saved.
// The words of an analysis are in `hiring-report.ts`.
import { advance, findCandidate, findCompany, findJob, finishAssessment, moveStage, openThread, sendEmail, sendMessage } from "./actions";
import { nextTurn } from "./assessment";
import { day } from "./format";
import {
  answerProblems, applyEdits, cleanAnswers, consolidate, LEADER_TYPES, missingForConfirm, TOPIC_LABELS,
  type Answers, type LeaderInvite, type LeaderType, type Topic,
} from "./leader-brief";
import { JOHN } from "./seed";
import { CHECK_ITEMS, newSetup, type AnalysisSettings, type JobSetup, type SwotKey } from "./seed-hiring";
import { newId } from "./store";
import type { Application, Candidate, Company, DemoEmail, DemoState, Grade, Job, JobFamily } from "./types";
import { acceptInvite, addOwner, buyPlan, findStaff, holds, type StaffMember } from "./workspace";

const now = () => new Date().toISOString();
const inDays = (days: number) => new Date(Date.now() + days * 86_400_000).toISOString();

/**
 * The jobs this person may see: their company's, and for a Functional Head
 * their own department's only (docs/ROLES.md). Every page reads jobs, and so
 * candidates and analyses, through this.
 */
export const visibleJobs = (state: DemoState, me: StaffMember | undefined): Job[] =>
  state.jobs.filter((job) => job.companyId === me?.companyId && (me.role !== "functional_head" || job.department === me.department));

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

function edit(draft: DemoState, jobId: string): { job: Job; setup: JobSetup } {
  const job = findJob(draft, jobId);
  if (!job) throw new Error("This job is no longer in the demo.");
  return { job, setup: (draft.hiring.setups[jobId] ??= newSetup()) };
}

export type JobStatus = "Archived" | "Draft" | "Published" | "Closed";
export function jobStatus(setup: JobSetup): JobStatus {
  if (setup.archivedAt) return "Archived";
  if (setup.closedAt) return "Closed";
  return setup.publishedAt ? "Published" : "Draft";
}

/** Candidates see a job only while it is published. */
function syncStatus(job: Job, setup: JobSetup) {
  job.status = jobStatus(setup) === "Published" ? "Open" : setup.publishedAt ? "Closed" : "Draft";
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

export function createJob(draft: DemoState, details: JobDetails, jd: Job["jd"]): string {
  const { company } = workspace(draft);
  if (!company) throw new Error("Choose a company workspace first.");
  const id = newId("job");
  const { grade, period, reportingTo, ...job } = details;
  draft.jobs.unshift({ ...job, id, companyId: company.id, family: familyFor(job.title, job.department), status: "Draft", postedAt: now(), jd });
  draft.hiring.setups[id] = { ...newSetup(), grade, period, reportingTo, skills: { must: jd.skills.slice(0, 5), nice: [], behavioural: [] } };
  return id;
}

export function duplicateJob(draft: DemoState, jobId: string): string {
  const { job, setup } = edit(draft, jobId);
  const id = newId("job");
  const fresh = newSetup();
  draft.jobs.unshift({ ...structuredClone(job), id, title: `${job.title} (copy)`, status: "Draft", postedAt: now() });
  // The leaders answered for the other job, so the copy starts without them.
  draft.hiring.setups[id] = {
    ...structuredClone(setup), publishedAt: null, closedAt: null, archivedAt: null, linkAt: null, invites: fresh.invites, brief: fresh.brief,
    analysis: { ...structuredClone(setup.analysis), locked: false },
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
  Object.assign(job, rest, { family: familyFor(rest.title, rest.department) });
  Object.assign(setup, { grade, period, reportingTo });
}

export function saveSkills(draft: DemoState, jobId: string, skills: JobSetup["skills"]): void {
  const { job, setup } = editUnfrozen(draft, jobId);
  if (skills.must.length === 0) throw new Error("Add at least one must-have skill before saving.");
  setup.skills = skills;
  setup.skillsSaved = true;
  job.jd.skills = [...skills.must, ...skills.nice];
}

export function saveSwot(draft: DemoState, jobId: string, swot: JobSetup["swot"]): void {
  edit(draft, jobId).setup.swot = swot;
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

export function draftSwot(job: Job, setup: JobSetup): Record<SwotKey, string> {
  const [first = "the main skill"] = setup.skills.must;
  return {
    strengths: `The ${job.title} role has clear ownership inside ${job.department}.\n${job.mode === "Office" ? "The whole team works in one place." : `${job.mode} working widens the places people can apply from.`}`,
    weaknesses: `The brief asks for ${first} together with the stated experience, which narrows the field.`,
    opportunities: `People who used ${first} in a neighbouring industry could move across quickly.\nCurrent employees may know someone who fits.`,
    threats: "Good candidates often hold more than one offer.\nA slow decision would lose them.",
  };
}

// Hear the leaders ------------------------------------------------------------

export const ROLE_CLOSED = "The role is confirmed, so its leader input is closed to changes.";

function openRole(draft: DemoState, jobId: string) {
  const found = edit(draft, jobId);
  if (found.setup.brief.confirmedAt) throw new Error(ROLE_CLOSED);
  return found;
}

function seat(draft: DemoState, jobId: string, inviteId: string) {
  const { job, setup } = openRole(draft, jobId);
  const invite = setup.invites.find((item) => item.id === inviteId);
  if (!invite) throw new Error("That invitation is not on this job.");
  if (invite.revokedAt) throw new Error("This invitation was withdrawn. Invite the leader again.");
  return { job, setup, invite };
}

const jobLink = (job: Job) => `/demo-sim/company/jobs/${job.id}?tab=leaders`;

function mailLeader(draft: DemoState, job: Job, invite: LeaderInvite, template: "leader_invite" | "leader_reminder" | "role_confirmed", extra: Record<string, string> = {}) {
  const company = findCompany(draft, job.companyId)?.name ?? "";
  const inviter = draft.personas.find((persona) => persona.id === invite.invitedBy)?.name ?? company;
  sendEmail(draft, {
    to: invite.email, toName: invite.name, from: company, template,
    data: { company, role: job.title, inviter, leaderRole: LEADER_TYPES[invite.type], due: `by ${day(invite.dueAt)}`, link: `/demo-sim/leader/${invite.token}`, ...extra },
  });
}

export function inviteLeader(draft: DemoState, jobId: string, who: { type: LeaderType; name: string; email: string; dueAt?: string }): void {
  const { job, setup } = openRole(draft, jobId);
  const email = who.email.trim();
  if (setup.invites.some((item) => !item.revokedAt && item.email.toLowerCase() === email.toLowerCase())) {
    throw new Error(`${email} is already invited to this job. Resend the link instead.`);
  }
  const dueAt = who.dueAt ?? inDays(7);
  if (Date.parse(dueAt) <= Date.now()) throw new Error("Choose a due date in the future.");
  const invite: LeaderInvite = {
    id: newId("invite"), token: newId("leader"), replaced: [], type: who.type, name: who.name.trim(), email, invitedBy: draft.session.company, dueAt,
    openedAt: null, submittedAt: null, remindedAt: null, revokedAt: null, draft: null, answers: null,
  };
  setup.invites.push(invite);
  mailLeader(draft, job, invite, "leader_invite");
}

/** A new link by email. The earlier one stops working; the answers stay. */
export function resendLeader(draft: DemoState, jobId: string, inviteId: string): void {
  const { job, invite } = seat(draft, jobId, inviteId);
  invite.replaced.push(invite.token);
  invite.token = newId("leader");
  if (Date.parse(invite.dueAt) <= Date.now()) invite.dueAt = inDays(7);
  mailLeader(draft, job, invite, "leader_invite");
}

export function setDueDate(draft: DemoState, jobId: string, inviteId: string, dueAt: string): void {
  const { invite } = seat(draft, jobId, inviteId);
  if (Date.parse(dueAt) <= Date.now()) throw new Error("Choose a due date in the future.");
  invite.dueAt = dueAt;
}

/** Withdraw a seat. What that leader said leaves the brief with them. */
export function revokeLeader(draft: DemoState, jobId: string, inviteId: string): void {
  const { setup, invite } = seat(draft, jobId, inviteId);
  invite.revokedAt = now();
  if (invite.answers) setup.brief = consolidate(setup.invites, setup.brief);
}

/** Demo control: the reminder the product sends by itself each night. */
export function remindLeader(draft: DemoState, jobId: string, inviteId: string): void {
  const { job, invite } = seat(draft, jobId, inviteId);
  invite.remindedAt = now();
  mailLeader(draft, job, invite, "leader_reminder");
}

/** Demo control: let the due date pass. */
export function passDueDate(draft: DemoState, jobId: string, inviteId: string): void {
  seat(draft, jobId, inviteId).invite.dueAt = inDays(-1);
}

export type LeaderLink = { invite: LeaderInvite; job: Job; company: Company; confirmed: boolean } | { closed: string };

/** What a leader's link opens, or the sentence its holder reads. */
export function leaderLink(state: DemoState, token: string): LeaderLink {
  for (const [jobId, setup] of Object.entries(state.hiring.setups)) {
    const invite = setup.invites.find((item) => item.token === token || item.replaced.includes(token));
    const job = findJob(state, jobId);
    const company = findCompany(state, job?.companyId);
    if (!invite || !job || !company) continue;
    if (invite.revokedAt) return { closed: "This invitation was withdrawn. Contact the person who invited you." };
    if (invite.token !== token) return { closed: "This link was replaced by a newer one. Open the latest email you received." };
    return { invite, job, company, confirmed: Boolean(setup.brief.confirmedAt) };
  }
  return { closed: "This link is not valid. Check that you opened the whole link from your email." };
}

function openLink(draft: DemoState, token: string) {
  const link = leaderLink(draft, token);
  if ("closed" in link) throw new Error(link.closed);
  if (link.confirmed) throw new Error(ROLE_CLOSED);
  return { ...link, setup: draft.hiring.setups[link.job.id] };
}

export function openedByLeader(draft: DemoState, token: string): void {
  const link = leaderLink(draft, token);
  if ("invite" in link) link.invite.openedAt ??= now();
}

export function saveLeaderDraft(draft: DemoState, token: string, answers: Answers): void {
  openLink(draft, token).invite.draft = answers;
}

/** Send the answers: the brief is rebuilt and the person who asked is told. */
export function submitLeader(draft: DemoState, token: string, answers: Answers): void {
  const { invite, job, company, setup } = openLink(draft, token);
  const problems = Object.entries(answerProblems(invite.type, answers));
  if (problems.length) throw new Error(problems.map(([topic, text]) => `${TOPIC_LABELS[topic as Topic]}: ${text}`).join(" "));
  invite.answers = cleanAnswers(answers);
  invite.draft = null;
  invite.openedAt ??= now();
  invite.submittedAt = now();
  setup.brief = consolidate(setup.invites, setup.brief);

  const staff = draft.personas.find((persona) => persona.id === invite.invitedBy);
  if (!staff) return;
  const base = { to: staff.email, toName: staff.name, from: company.name };
  const data = { company: company.name, role: job.title, link: jobLink(job) };
  sendEmail(draft, { ...base, template: "leader_submitted", data: { ...data, leader: invite.name, leaderRole: LEADER_TYPES[invite.type] } });
  const [conflict] = setup.brief.conflicts;
  if (conflict) {
    const [first, second] = conflict.statements.map((said) => `${said.name}, ${LEADER_TYPES[said.type]}, on ${TOPIC_LABELS[conflict.topic].toLowerCase()}: ${said.text}`);
    sendEmail(draft, { ...base, template: "leader_conflict", data: { ...data, first, second } });
  }
}

function currentBrief(draft: DemoState, jobId: string, version: number) {
  const found = openRole(draft, jobId);
  if (found.setup.brief.version !== version) {
    throw new Error("The brief changed while you were reading it. Review the latest answers first.");
  }
  return found;
}

export function editBrief(draft: DemoState, jobId: string, version: number, edits: Partial<Record<Topic, string>>): void {
  const { setup } = currentBrief(draft, jobId, version);
  setup.brief = applyEdits(setup.brief, edits);
}

const results = (setup: JobSetup) => setup.brief.topics.expected_results.text.split("\n").filter(Boolean).map((line) => line.split(": ")[0]);

export function confirmRole(draft: DemoState, jobId: string, version: number): void {
  const { job, setup } = currentBrief(draft, jobId, version);
  const missing = missingForConfirm(setup.brief);
  if (missing.length) throw new Error(`Before the role can be confirmed, ${missing.join("; ")}.`);
  const { me, company } = workspace(draft);
  const confirmer = me?.name ?? "";
  setup.brief.confirmedAt = now();
  setup.brief.confirmedBy = confirmer;
  // The results the leaders expect become the outcomes the analysis reads.
  if (!setup.analysis.locked && setup.analysis.outcomes.every((text) => !text)) {
    const expected = results(setup);
    setup.analysis.outcomes = setup.analysis.outcomes.map((_, index) => expected[index] ?? "");
  }
  const invited = setup.invites.filter((invite) => !invite.revokedAt);
  invited.forEach((invite) => mailLeader(draft, job, invite, "role_confirmed", { confirmer }));
  new Set(invited.map((invite) => invite.invitedBy)).forEach((id) => {
    const staff = draft.personas.find((persona) => persona.id === id);
    if (!staff || !company || invited.some((invite) => invite.email === staff.email)) return;
    sendEmail(draft, { to: staff.email, toName: staff.name, from: company.name, template: "role_confirmed", data: { confirmer, company: company.name, role: job.title, link: jobLink(job) } });
  });
}

// Publishing ------------------------------------------------------------------

/** Every step still missing before the job may be published, in order. */
export function publishBlockers(job: Job, setup: JobSetup): string[] {
  return [
    ...(job.jd.description.trim() ? [] : ["write the job description"]),
    ...(setup.skillsSaved ? [] : ["save the skills"]),
    ...(setup.brief.confirmedAt ? [] : [...missingForConfirm(setup.brief), "confirm the role on the Leaders tab"]),
  ];
}

export function publishJob(draft: DemoState, jobId: string): void {
  const { job, setup } = edit(draft, jobId);
  const missing = publishBlockers(job, setup);
  if (missing.length) throw new Error(`Before this job can be published, ${missing.join("; ")}.`);
  if (setup.archivedAt) throw new Error("Restore this job before publishing it.");
  setup.publishedAt = now();
  job.postedAt = setup.publishedAt;
  syncStatus(job, setup);
}

export const applyPath = (jobId: string) => `/demo-sim/candidate/jobs/${jobId}`;

export function createApplyLink(draft: DemoState, jobId: string): void {
  const { setup } = edit(draft, jobId);
  if (jobStatus(setup) !== "Published") throw new Error("Publish this job before sharing it.");
  setup.linkAt = now();
}

// The pipeline ----------------------------------------------------------------

/** How many of the must-have skills the profile names, as a word. */
export function aiMatch(setup: JobSetup, candidate: Candidate | undefined): { grade: Grade; shown: string[] } {
  const profile = candidate?.profile;
  const text = JSON.stringify([profile?.skills, profile?.experience, profile?.summary]).toLowerCase();
  const { must } = setup.skills;
  const shown = must.filter((skill) => text.includes(skill.toLowerCase()));
  const part = must.length ? shown.length / must.length : 0;
  return { grade: part >= 1 ? "Very High" : part >= 0.6 ? "High" : part > 0 ? "Medium" : "Low", shown };
}

export const canInvite = (application: Application) => application.stage === "Applied" || application.stage === "In process";

/** Invite everyone chosen. `moveStage` refuses while the company has no reports. */
export function inviteToAssessment(draft: DemoState, applicationIds: string[]): void {
  const chosen = draft.applications.filter((application) => applicationIds.includes(application.id));
  chosen.forEach((application) => moveStage(draft, application.id, "Action needed"));
}

/** One for each topic of the conversation, whatever the job. */
const SAMPLE_ANSWERS = [
  "I led this with two colleagues. I wrote the plan, did the hardest part myself and checked the result with the people who used it. It has been running since without a manual step.",
  "I told the people affected first, then put back what worked before. Afterwards I wrote down the cause and changed the step that had let it through.",
  "I ask who would be hurt if I am wrong and check with them before going ahead. For smaller things a colleague's review is enough for me.",
  "We each wrote down what we expected to happen, tried it for a week and looked together. I had been wrong about one part, and said so.",
  "By then I would want to own one piece of work fully and to know who depends on it. My manager should be able to see that from the results.",
];

/** Demo control: one stage forward, taking the assessment for the candidate when that is the step. */
export function advanceForCompany(draft: DemoState, applicationId: string): void {
  const application = draft.applications.find((item) => item.id === applicationId);
  const job = application && findJob(draft, application.jobId);
  if (!application || !job) return;
  if (application.stage !== "Action needed") return advance(draft, applicationId);
  const { assessment } = application;
  assessment.consentedAt ??= now();
  assessment.joinStay ??= {};
  if (assessment.turns.at(-1)?.answer === null) assessment.turns.pop();
  for (let turn = nextTurn(job, assessment.turns); turn; turn = nextTurn(job, assessment.turns)) {
    assessment.turns.push({ ...turn, answer: SAMPLE_ANSWERS[turn.topic] });
  }
  finishAssessment(draft, applicationId);
}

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
    grade ? "" : "the job grade",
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

export function draftOutcomes(job: Job, setup: JobSetup): string[] {
  const usual = ["Problems are raised early and end with a lasting fix", "Colleagues can rely on what was agreed", "New work is written down for the next person", "The team learns from each project", "Progress is easy to see"];
  return [...new Set([...results(setup), ...job.jd.responsibilities, ...usual])].slice(0, 5);
}

/** The suggested next step for each overall grade, in the product's words. */
export const NEXT_STEP: Record<Grade, { words: string; choice: string; why: string }> = {
  "Very High": { words: "Proceed", choice: "Proceed to next round", why: "Arrange the next conversation while the candidate is still available." },
  High: { words: "Proceed with focus areas", choice: "Proceed to next round", why: "Arrange the next conversation and spend it on the focus areas." },
  Medium: { words: "Hold", choice: "Hold", why: "Ask the suggested questions before deciding, because some answers stayed general." },
  Low: { words: "Do not proceed", choice: "Do not proceed", why: "There is little evidence to go on. Speak to the candidate if you know something the assessment did not hear." },
};

export function recordDecision(draft: DemoState, applicationId: string, choice: string, reason: string): void {
  const { me } = workspace(draft);
  if (!holds(me, "decide_profile")) throw new Error("Your role reads the analysis but does not record the decision.");
  const report = draft.applications.find((item) => item.id === applicationId)?.assessment.report;
  if (!report) throw new Error("There is no analysis to decide on yet.");
  if (choice !== NEXT_STEP[report.overall].choice && !reason.trim()) {
    throw new Error("Give a short reason, because this differs from the recommendation.");
  }
  draft.hiring.decisions[applicationId] = { choice, reason: reason.trim(), by: me?.name ?? "", at: now() };
}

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
    data: { company: company.name, candidate: candidate.profile.name, candidateId, employer, link: `/demo-sim/verify-employment/${token}` },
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
