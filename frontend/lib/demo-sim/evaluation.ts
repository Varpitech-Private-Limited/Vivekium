// What AI Matching needs on a job, and the cycles its runs froze: the server's
// `services/evaluation_readiness.py` and `services/evaluation_cycles.py` over
// the demo's own data. A function that takes a draft edits it.
import type { EvaluationReadiness, ReadinessItem } from "@/lib/types";
import { findCompany } from "./actions";
import { mayOn } from "@/lib/demo-backend/handlers/jobs-shared";
import { cycleNow, evaluationInputs } from "./evaluation-inputs";
import { isApproved, missingForLock, setupOf } from "./hiring";
import type { EvaluationCycle } from "./seed-hiring";
import type { WorkspaceExtras } from "./seed-workspace";
import type { Application, DemoState, Job } from "./types";
import { findStaff, headsOf, holds, leaderInput, leadersOf, teamOf, type LeadershipInput, type Workspace } from "./workspace";

const ADMINISTRATOR = "Company administrator";
const HIRING_MANAGER = "Hiring Manager";
const COMPANY_LEADER = "Company leader";
const NOBODY = "Nobody holds this role. A company administrator can complete it on their behalf.";

/** `hiring_approvals.FRAMEWORK_REQUIRED`. */
const FRAMEWORK_REQUIRED =
  "Your company asks for the skills and outcomes to be approved before they are saved. Ask for that approval, or ask again if the skills changed since it was given.";

const CHANGED: Record<string, string> = {
  company: "Company profile",
  job: "Job description and details",
  skills: "Skills",
  leadership: "Leadership input",
  settings: "Job level, outcomes, joining and stay inputs",
};

const listed = (words: string[]) =>
  words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;

const workspaceIn = (s: DemoState, companyId: string) =>
  s.workspaces.find((item) => item.companyId === companyId) as (Workspace & WorkspaceExtras) | undefined;

/** The job's Hiring Managers who are active. */
export const managersOf = (s: DemoState, jobId: string) =>
  s.access.assignments
    .filter((item) => item.jobId === jobId && item.role === "hiring_manager")
    .flatMap((item) => findStaff(s, item.staffId) ?? [])
    .filter((member) => member.status === "active");

/** The company-wide input in force: each leader's own, or the one written for the empty role. */
export function companyInput(s: DemoState, companyId: string): LeadershipInput[] {
  const own = leadersOf(s, companyId).company.flatMap((leader) => leaderInput(s, leader) ?? []);
  if (own.length > 0) return own;
  const standIn = s.leadership.find((item) => item.companyId === companyId && !item.department && item.onBehalf);
  return standIn ? [standIn] : [];
}

const departmentInput = (s: DemoState, job: Job) =>
  s.leadership.filter((item) => item.companyId === job.companyId && item.department === job.department);

const cycleOf = (s: DemoState, jobId: string): EvaluationCycle | undefined => s.hiring.cycles?.[jobId]?.at(-1);

function changedSince(s: DemoState, jobId: string, cycle: EvaluationCycle | undefined): string[] {
  if (!cycle) return [];
  const now = evaluationInputs(s, jobId);
  return Object.keys(CHANGED).filter((key) => cycle.inputs[key] !== now[key]).map((key) => CHANGED[key]);
}

function leadership(s: DemoState, job: Job): ReadinessItem[] {
  const leaders = leadersOf(s, job.companyId);
  const given = companyInput(s, job.companyId)[0];
  const owing = leaders.company.filter((leader) => !leaderInput(s, leader)).map((leader) => leader.name);
  const line = (key: string, label: string, role: string, seat: string, holder: string | undefined, input: LeadershipInput | undefined): ReadinessItem => ({
    key, label, complete: Boolean(input),
    detail: input ? null : holder ? "Not submitted yet. A draft does not count." : NOBODY,
    owner: input ? null : (holder ?? null), owner_role: role,
    href: input || holder ? "/org/leadership" : `/org/leadership?for=${encodeURIComponent(seat)}`,
    completed_by: input?.savedBy ?? null, on_behalf_of: input?.onBehalf ? role : null,
  });
  const items = [line("company_leadership", "Company leadership input", COMPANY_LEADER, "company", owing[0], given)];
  if (given && owing.length > 0) items[0].detail = `${listed(owing)} can still add theirs.`;
  const [head] = headsOf(s, job.companyId, job.department);
  const [input] = departmentInput(s, job);
  // A department taken off the company's list has no role anybody could fill.
  if (input || head || workspaceIn(s, job.companyId)?.departments.includes(job.department)) {
    items.push(line("department_leadership", `${job.department} leadership input`, `Head of ${job.department}`, job.department, head?.name, input));
  }
  return items;
}

/** Everything AI Matching needs on this job, read now. */
export function readinessOf(s: DemoState, job: Job): EvaluationReadiness {
  const setup = setupOf(s, job.id);
  const settings = setup.analysis;
  const company = findCompany(s, job.companyId);
  const holders = managersOf(s, job.id);
  const able = holders.filter((member) => mayOn(s, member, job.id, "edit_job_philosophy"));
  const manager = (able[0] ?? holders[0])?.name ?? null;
  const administrator = teamOf(s, job.companyId).find((member) => member.status === "active" && holds(member, "complete_evaluation_inputs"))?.name ?? null;
  const here = `/org/jobs/${job.id}`;
  const item = (key: string, label: string, complete: boolean, detail: string | null, rest: Partial<ReadinessItem> = {}): ReadinessItem => ({
    key, label, complete, detail: complete ? null : detail, owner: manager, owner_role: HIRING_MANAGER, href: null, completed_by: null, on_behalf_of: null, ...rest,
  });
  const facts = [
    ...(company?.industry ? [] : ["industry"]),
    ...(company?.location ? [] : ["headquarters"]),
    ...(workspaceIn(s, job.companyId)?.employeeBand ? [] : ["number of employees"]),
  ];
  const profile = { owner: administrator, owner_role: ADMINISTRATOR, href: "/org/profile" };
  const locked = {
    href: `${here}/vhint`,
    completed_by: settings.locked ? (settings.lockedBy ?? null) : null,
    on_behalf_of: settings.locked && settings.onBehalf ? HIRING_MANAGER : null,
  };
  const stoodIn = locked.on_behalf_of !== null && holders.length === 0;
  const unapproved = s.access.policies[job.companyId]?.framework_approval_required && !isApproved(s, job.id, "framework");
  const lacking = [
    ...(settings.grade ? [] : ["the job level"]),
    ...(settings.outcomes.filter((text) => text.trim()).length === 5 ? [] : ["all five performance outcomes"]),
  ];
  const stay = missingForLock({ ...settings, grade: "set", outcomes: ["1", "2", "3", "4", "5"] });
  const { must, nice, behavioural } = setup.skills;
  const groups: [EvaluationReadiness["groups"][number]["key"], string, ReadinessItem[]][] = [
    ["company", "Company", [
      item("company_facts", "Company facts", facts.length === 0, `Still missing: ${listed(facts)}.`, profile),
      item("company_about", "About the company", Boolean(company?.about.trim()), null, profile),
    ]],
    ["people", "People and roles", [
      item("hiring_manager", "Hiring Manager who may set the evaluation", able.length > 0 || settings.locked,
        holders.length > 0
          ? `${holders[0].name} is the Hiring Manager but may not edit the V-HINT settings. Allow it on the job's team.`
          : "Nobody is the Hiring Manager on this job. Add one, or a company administrator can lock the V-HINT settings on their behalf.",
        { href: `${here}#job-people`, ...(stoodIn ? { completed_by: locked.completed_by, on_behalf_of: HIRING_MANAGER } : {}) }),
    ]],
    ["leadership", "Leadership", leadership(s, job)],
    ["hiring_team", "Hiring team", [
      item("outcomes", "Job level and performance outcomes", lacking.length === 0, `Still missing: ${listed(lacking)}.`, locked),
      item("joining_and_stay", "Joining and stay inputs", stay.length === 0, `Still missing: ${listed(stay)}.`, locked),
    ]],
    ["job", "Job", [
      item("job_description", "Job description", Boolean(job.jd.description.trim()), "Write the job description.", { href: `${here}#job-description` }),
      item("published", "Job published", Boolean(setup.publishedAt), "AI Matching runs once the job is published.", { owner: null, owner_role: null, href: `${here}#job-publish` }),
    ]],
    ["skills", "Skills", [
      item("skills_saved", "Skills saved", setup.skillsSaved && [...must, ...nice, ...behavioural].length > 0, "Save the skills on this job.", { href: `${here}#job-skills` }),
      ...(unapproved ? [item("skills_approved", "Skills and outcomes approved", false, FRAMEWORK_REQUIRED, { href: `${here}#job-skills` })] : []),
    ]],
    ["report", "V-HINT Analysis", [
      item("settings_locked", "V-HINT settings confirmed and locked", settings.locked, "Everybody this run matches gets a V-HINT Analysis written from the locked settings.", locked),
    ]],
  ];
  const cycle = cycleOf(s, job.id);
  const changed = changedSince(s, job.id, cycle);
  const built = groups.map(([key, label, items]) => ({ key, label, complete: items.every((one) => one.complete), items }));
  return {
    ready: built.every((group) => group.complete),
    checked_at: new Date().toISOString(),
    groups: built,
    cycle: cycle ? { version: cycle.version, created_at: cycle.at } : null,
    inputs_changed: changed.length > 0,
    changed,
    waiting: waitingCandidates(s, job.id),
  };
}

/** Invited, and in no cycle: their questions are written only once a run has taken them in. */
function waitingCandidates(s: DemoState, jobId: string): string | null {
  const count = s.applications.filter((app) => app.jobId === jobId && app.assessment.status === "invited" && !isMatched(s, app)).length;
  if (count === 0) return null;
  return `${count === 1 ? "1 invited candidate is" : `${count} invited candidates are`} waiting for AI Matching. Run it, so that the assessment questions can be written.`;
}

export function refusalOf(readiness: EvaluationReadiness): string {
  const missing = readiness.groups.flatMap((group) => group.items).filter((item) => !item.complete);
  return `AI Matching cannot start yet. Still needed: ${listed(missing.map((item) => item.label))}.`;
}

/** Whether a run has taken this application into a cycle. */
export const isMatched = (s: DemoState, app: Application) => s.hiring.matchedIn?.[app.id] !== undefined;

/** One run. It freezes the inputs when the job has no cycle, or when they changed
 *  and a new one was asked for or nobody was matched in the last. Then everybody
 *  who is in no cycle yet joins the one in force; the others keep their own. */
export function runMatching(draft: DemoState, jobId: string, at: string, newCycle: boolean): void {
  const { hiring } = draft;
  const matchedIn = (hiring.matchedIn ??= {});
  const applications = draft.applications.filter((app) => app.jobId === jobId);
  let cycle = cycleOf(draft, jobId);
  const inUse = applications.some((app) => matchedIn[app.id] === cycle?.version);
  if (!cycle || ((newCycle || !inUse) && changedSince(draft, jobId, cycle).length > 0)) {
    cycle = cycleNow(draft, jobId, (cycle?.version ?? 0) + 1, at);
    ((hiring.cycles ??= {})[jobId] ??= []).push(cycle);
  }
  for (const app of applications) matchedIn[app.id] ??= cycle.version;
  (hiring.matchRuns ??= {})[jobId] = at;
}
