// Job teams, role limits and approvals in the demo. It answers the interfaces
// of `lib/job-access.ts` from the browser's own data, so the demo draws the
// product's own screens (`components/access/`).
import type {
  AccessPolicy, Approval, ApprovalsClient, CompanyAccessClient, JobApprovalsClient, JobPermission, JobTeamClient, JobTeamMember, WorkflowType,
} from "@/lib/job-access";
import { COMPANY_ROLE_LABELS, manageableRoles } from "@/lib/staff-roles";
import { findCandidate, findJob } from "./actions";
import { act, getState, newId } from "./store";
import type { DemoState } from "./types";
import { ROLE_COLUMNS, byRole, canEverHold, findStaff, holds, refuse, teamOf, titleOf, type CompanyRole, type StaffMember } from "./workspace";

export interface Assignment {
  id: string;
  jobId: string;
  staffId: string;
  role: string;
  permissions: Record<string, boolean>;
  at: string;
  by: string;
}

export interface DemoApproval {
  id: string;
  jobId: string;
  applicationId: string | null;
  workflow: WorkflowType;
  sequence: number;
  approverId: string;
  requestedBy: string;
  requestedAt: string;
  status: Approval["status"];
  reason: string | null;
}

/** Everything here, by company id where the company decides it. */
export interface AccessState {
  assignments: Assignment[];
  approvals: DemoApproval[];
  policies: Record<string, AccessPolicy>;
  /** Refused permissions, by company and then role. */
  limits: Record<string, Record<string, string[]>>;
}

const NO_POLICY: AccessPolicy = {
  requisition_approval_required: false, framework_approval_required: false, decision_approval_required: false, requester_may_approve: false,
};

const JOB = "Job", PEOPLE = "Candidates", REPORTS = "V-HINT Analysis and evaluation", CONTACT = "Interviews and communication", CHECKS = "Background verification";
/** What one person can be given on one job, in the server's words and order (`JOB_PERMISSIONS`). */
const CATALOGUE: [code: string, label: string, group: string][] = [
  ["view_company_jobs", "View the job", JOB],
  ["edit_job_description", "Edit job details", JOB],
  ["add_compensation", "Edit compensation", JOB],
  ["manage_job_team", "Add and remove team members", JOB],
  ["assign_recruiter", "Assign the Recruiter", JOB],
  ["assign_hiring_manager", "Assign the Hiring Manager", JOB],
  ["approve_requisition", "Approve the requisition", JOB],
  ["publish_job", "Publish the job", JOB],
  ["close_job", "Close, hold or reopen the job", JOB],
  ["delete_job", "Archive or restore the job", JOB],
  ["upload_resumes", "Add candidate profiles", PEOPLE],
  ["trigger_matching", "Run AI Matching", PEOPLE],
  ["view_review_screen", "View candidate profiles", PEOPLE],
  ["decide_profile", "Shortlist or reject candidates", PEOPLE],
  ["update_pipeline_status", "Move candidates between stages", PEOPLE],
  ["delete_profile", "Archive or restore candidates", PEOPLE],
  ["download_profiles", "Download candidate profiles", PEOPLE],
  ["share_profiles", "Share candidate profiles", PEOPLE],
  ["view_candidate_reports", "View the V-HINT Analysis", REPORTS],
  ["view_candidate_ratings", "View candidate grades", REPORTS],
  ["view_detailed_analysis", "View detailed analysis and answers", REPORTS],
  ["download_reports", "Download the V-HINT Analysis", REPORTS],
  ["share_reports", "Share the V-HINT Analysis", REPORTS],
  ["add_team_review_remark", "Submit evaluation feedback", REPORTS],
  ["submit_hiring_recommendation", "Submit a hiring recommendation", REPORTS],
  ["edit_must_have_skills", "Edit Must-have skills", REPORTS],
  ["edit_nice_to_have_skills", "Edit Nice-to-have skills", REPORTS],
  ["edit_behavioural_competencies", "Edit Behavioural skills", REPORTS],
  ["edit_job_philosophy", "Edit V-HINT settings", REPORTS],
  ["edit_evaluation_rubrics", "Edit evaluation rubrics", REPORTS],
  ["finalize_role_definition", "Save the skills and outcomes", REPORTS],
  ["approve_framework", "Approve the skills and outcomes", REPORTS],
  ["approve_decision", "Approve the final hiring decision", REPORTS],
  ["integrity_disposition", "Decide integrity findings", REPORTS],
  ["schedule_interviews", "Schedule interviews and assign interviewers", CONTACT],
  ["send_outreach", "Contact and invite candidates", CONTACT],
  ["view_candidate_communication", "View candidate communication", CONTACT],
  ["use_conversations", "Write to candidates", CONTACT],
  ["view_bgv", "View verification status", CHECKS],
  ["manage_bgv", "Start and manage verification", CHECKS],
  ["view_bgv_findings", "View verification findings", CHECKS],
  ["download_bgv_documents", "Download verification documents", CHECKS],
];

const COMPANY = "Company", INSIGHT = "Dashboards and reports";
/** Everything a company can switch off for a role, in the server's words and order (`PERMISSION_CATALOGUE`). */
const COMPANY_CATALOGUE: typeof CATALOGUE = [
  ["create_job", "Create jobs", JOB],
  ["view_all_jobs", "View every job in the company", JOB],
  ...CATALOGUE,
  ["reject_jd", "Reject a job description", JOB],
  ["view_databank", "View the databank", PEOPLE],
  ["retrieve_disputed_assessment", "Reopen records for a dispute", REPORTS],
  ["give_ai_feedback", "Give feedback on the V-HINT Analysis", REPORTS],
  ["view_dashboard", "View the dashboard", INSIGHT],
  ["view_intelligence_dashboards", "View the Intelligence Dashboard", INSIGHT],
  ["manage_intelligence_configuration", "Manage HR configuration", INSIGHT],
  ["export_records", "Export records in bulk", INSIGHT],
  ["author_leadership_intelligence", "Write leadership input", INSIGHT],
  ["complete_evaluation_inputs", "Complete inputs for an empty role", INSIGHT],
  ["view_leadership_intelligence", "View leadership input", INSIGHT],
  ["manage_staff", "Manage staff", COMPANY],
  ["assign_roles", "Assign roles and access rules", COMPANY],
  ["transfer_ownership", "Transfer ownership", COMPANY],
  ["view_staff", "View staff", COMPANY],
  ["view_staff_audit", "View the staff change log", COMPANY],
  ["manage_departments", "Manage departments", COMPANY],
  ["edit_company_profile", "Edit the company profile", COMPANY],
  ["manage_compliance_documents", "Manage compliance documents", COMPANY],
  ["view_compliance_documents", "View compliance documents", COMPANY],
  ["manage_billing", "Manage billing", COMPANY],
  ["view_billing", "View billing", COMPANY],
  ["open_support_threads", "Contact support", COMPANY],
  ["connect_own_mailbox", "Connect their own mailbox", COMPANY],
];

/** Each role on a job, and the account role whose permissions it starts from. */
const ROLES: Record<string, { label: string; like: CompanyRole }> = {
  recruiter: { label: "Recruiter", like: "recruiter" },
  hiring_manager: { label: "Hiring Manager", like: "hiring_manager" },
  interview_manager: { label: "Interviewer", like: "interview_manager" },
  coordinator: { label: "HR / TA Coordinator", like: "coordinator" },
  hr_manager: { label: "HR Manager", like: "recruitment_manager" },
  head_hr: { label: "Head HR", like: "hr_manager" },
  chro: { label: "CHRO", like: "chro" },
  cxo: { label: "CXO", like: "cxo" },
  ceo: { label: "CEO", like: "ceo" },
  md: { label: "MD", like: "md" },
  bgv_officer: { label: "BGV / Compliance", like: "bgv_officer" },
};

const meOf = (s: DemoState) => findStaff(s, s.session.company) ?? refuse("Choose somebody to view the workspace as.");
const refusedFor = (s: DemoState, companyId: string, role: string) => s.access.limits[companyId]?.[role] ?? [];

export function permissions(s: DemoState, companyId: string, role: string, own: Record<string, boolean> = {}): JobPermission[] {
  const { label: roleLabel, like } = ROLES[role] ?? refuse("Choose a role on this job.");
  return CATALOGUE.map(([code, label, group]) => {
    const locked = !canEverHold(like, code)
      ? `Never part of the ${roleLabel} role.`
      : refusedFor(s, companyId, like).includes(code) ? `Your company does not give this to the ${roleLabel} role.` : null;
    return { code, label, group, allowed: !locked && (own[code] ?? byRole(like, code)), source: locked ? "ceiling" : code in own ? "job" : "template", locked_reason: locked, can_grant: !locked && holds(meOf(s), code) };
  });
}

function jobOf(s: DemoState, jobId: string) {
  const job = findJob(s, jobId);
  return job && job.companyId === meOf(s).companyId ? job : refuse("This job is not in your company.");
}
/** The people who may change a job's team. */
const manager = (s: DemoState) => holds(meOf(s), "assign_roles");
const mustManage = (s: DemoState) => manager(s) || refuse("Only the Company Owner, a Company Admin and the HR Head can change a job's team here.");

function members(s: DemoState, jobId: string): JobTeamMember[] {
  const { companyId } = jobOf(s, jobId);
  return s.access.assignments.filter((item) => item.jobId === jobId).flatMap((item) => {
    const person = findStaff(s, item.staffId);
    if (!person || person.status !== "active") return [];
    return [{
      assignment_id: item.id, user_id: person.id, name: person.name, email: person.email, title: titleOf(person),
      job_role: item.role, job_role_label: ROLES[item.role].label, permissions: permissions(s, companyId, item.role, item.permissions),
      assigned_at: item.at, assigned_by_name: item.by, can_edit: manager(s),
    }];
  });
}
const team = async (jobId: string) => {
  const s = getState();
  return { members: members(s, jobId), can_manage: manager(s), job_roles: Object.entries(ROLES).map(([key, { label }]) => ({ key, label })) };
};

const seat = (s: DemoState, id: string) => s.access.assignments.find((item) => item.id === id) ?? refuse("This person is no longer on the job's team.");

/** Who a new job's team starts with (`job_team.assign_creator`, `sync_named`): the person who
 *  creates it, in their own role, and the colleagues the form names for a seat this person may fill. */
export function openTeam(draft: DemoState, jobId: string, named: { role: string; email: string }[]): void {
  const me = meOf(draft);
  const open = (person: StaffMember, role: string) =>
    draft.access.assignments.push({ id: newId("seat"), jobId, staffId: person.id, role, permissions: {}, at: new Date().toISOString(), by: me.name });
  const own = Object.keys(ROLES).find((key) => ROLES[key].like === me.role);
  if (own) open(me, own);
  seatNamed(draft, jobId, named);
}

/** The colleagues a job's form names, each into an empty seat this person may fill; anybody else stays a name. */
export function seatNamed(draft: DemoState, jobId: string, named: { role: string; email: string }[]): void {
  const me = meOf(draft);
  const { department } = jobOf(draft, jobId);
  const open = (person: StaffMember, role: string) =>
    draft.access.assignments.push({ id: newId("seat"), jobId, staffId: person.id, role, permissions: {}, at: new Date().toISOString(), by: me.name });
  if (!manager(draft)) return;
  for (const { role: shown, email } of named) {
    const role = shown === "hr_head" ? "head_hr" : shown;
    const taken = members(draft, jobId);
    const person = teamOf(draft, me.companyId).find((item) => item.status === "active" && item.email.toLowerCase() === email.toLowerCase());
    if (!ROLES[role] || !person || person === me || taken.some((item) => item.job_role === role || item.user_id === person.id)) continue;
    if (person.role === "functional_head" && person.department && person.department !== department) continue;
    open(person, role);
  }
}

export const demoTeam = (jobId: string): JobTeamClient => ({
  team: () => team(jobId),
  candidates: async (query) => {
    const s = getState();
    const { companyId } = jobOf(s, jobId);
    const taken = new Set(members(s, jobId).map((item) => item.user_id));
    return teamOf(s, companyId)
      .filter((person) => person.status === "active" && !taken.has(person.id) && `${person.name} ${person.email}`.toLowerCase().includes(query.toLowerCase()))
      .map((person) => ({ user_id: person.id, name: person.name, email: person.email, title: titleOf(person), suggested_job_role: Object.keys(ROLES).find((key) => ROLES[key].like === person.role) ?? null }));
  },
  template: async (role) => permissions(getState(), jobOf(getState(), jobId).companyId, role),
  add: ({ user_id, job_role, permissions: own }) =>
    act((draft) => {
      mustManage(draft);
      if (members(draft, jobId).some((item) => item.user_id === user_id)) refuse("This person is already on the job's team.");
      draft.access.assignments.push({ id: newId("seat"), jobId, staffId: user_id, role: job_role, permissions: own, at: new Date().toISOString(), by: meOf(draft).name });
    }),
  update: (id, { job_role, permissions: own }) =>
    act((draft) => {
      mustManage(draft);
      const held = seat(draft, id);
      Object.assign(held, { role: job_role, permissions: held.role === job_role ? { ...held.permissions, ...own } : own });
    }),
  remove: (id) =>
    act((draft) => {
      mustManage(draft);
      const gone = seat(draft, id);
      draft.access.assignments = draft.access.assignments.filter((item) => item !== gone);
    }),
});

const policyOf = (s: DemoState) => s.access.policies[meOf(s).companyId] ?? NO_POLICY;

export const demoCompanyAccess: CompanyAccessClient = {
  limits: async () => {
    const s = getState();
    const { companyId } = meOf(s);
    const me = meOf(s);
    return ROLE_COLUMNS.filter((role) => role !== "client").map((role) => ({
      role,
      label: COMPANY_ROLE_LABELS[role],
      can_edit: (manageableRoles(me.role) as CompanyRole[]).includes(role),
      capabilities: COMPANY_CATALOGUE.map(([code, name, group]) => ({
        code, label: name, group, allowed_by_product: canEverHold(role, code), denied: refusedFor(s, companyId, role).includes(code),
      })),
    }));
  },
  saveLimits: (role, denied) =>
    act((draft) => {
      mustManage(draft);
      const unknown = denied.filter((code) => !COMPANY_CATALOGUE.some(([known]) => known === code)).sort();
      if (unknown.length) refuse(`Unknown permission: ${unknown.join(", ")}`);
      const beyond = refusedFor(draft, meOf(draft).companyId, role).filter((code) => !denied.includes(code) && !holds(meOf(draft), code)).sort();
      if (beyond.length) refuse(`You can only give back permissions you hold yourself: ${beyond.join(", ")}`);
      (draft.access.limits[meOf(draft).companyId] ??= {})[role] = denied;
    }),
  policy: async () => policyOf(getState()),
  savePolicy: async (policy) => {
    await act((draft) => {
      mustManage(draft);
      draft.access.policies[meOf(draft).companyId] = policy;
    });
    return policy;
  },
};

/** What each approval takes, as `holds` names it. */
const APPROVES: Record<WorkflowType, string> = {
  requisition: "approve_requisition", framework: "approve_framework", hiring_decision: "approve_decision", offer: "approve_decision",
};

/** The steps asked for together, in the order they are taken. */
const round = (s: DemoState, item: DemoApproval) =>
  s.access.approvals.filter((other) => other.jobId === item.jobId && other.applicationId === item.applicationId && other.workflow === item.workflow && other.requestedAt === item.requestedAt);
const isOpen = (s: DemoState, item: DemoApproval) =>
  item.status === "pending" && round(s, item).every((other) => other.sequence >= item.sequence || other.status === "approved");

function shown(s: DemoState, item: DemoApproval): Approval {
  const application = s.applications.find((other) => other.id === item.applicationId);
  return {
    id: item.id, workflow_type: item.workflow, link_id: item.applicationId, mine: item.approverId === s.session.company, job_id: item.jobId, job_title: findJob(s, item.jobId)?.title ?? "",
    candidate_name: findCandidate(s, application?.candidateId ?? null)?.profile.name ?? null, requested_by_name: item.requestedBy, requested_at: item.requestedAt, due_at: null,
    status: item.status, sequence: item.sequence, can_decide: item.approverId === s.session.company && isOpen(s, item),
    approver_name: findStaff(s, item.approverId)?.name ?? null, reason: item.reason,
  };
}

export const demoApprovals: ApprovalsClient = {
  mine: async () => {
    const s = getState();
    const { name } = meOf(s);
    return s.access.approvals.filter((item) => item.approverId === s.session.company || item.requestedBy === name).map((item) => shown(s, item));
  },
  decide: (id, decision, reason) =>
    act((draft) => {
      const item = draft.access.approvals.find((other) => other.id === id);
      if (!item || item.approverId !== draft.session.company) return refuse("This approval is not yours to give.");
      if (!isOpen(draft, item)) refuse("This was already decided, or an earlier approval has to come first.");
      Object.assign(item, { status: decision, reason: reason ?? null });
      if (decision === "returned") for (const other of round(draft, item)) if (other.status === "pending") other.status = "cancelled";
    }),
};

export const demoJobApprovals = (jobId: string, applicationId: string | null = null): JobApprovalsClient => ({
  policy: async () => policyOf(getState()),
  requests: async () => {
    const s = getState();
    return s.access.approvals.filter((item) => item.jobId === jobId && item.applicationId === applicationId).map((item) => shown(s, item));
  },
  approvers: async (workflow) => {
    const s = getState();
    const me = meOf(s);
    return teamOf(s, me.companyId)
      .filter((person) => holds(person, APPROVES[workflow]) && (person !== me || policyOf(s).requester_may_approve))
      .map((person) => ({ user_id: person.id, name: person.name, title: titleOf(person) }));
  },
  request: (workflow, approverIds) =>
    act((draft) => {
      const requestedAt = new Date().toISOString();
      approverIds.forEach((approverId, index) =>
        draft.access.approvals.unshift({
          id: newId("ask"), jobId: jobOf(draft, jobId).id, applicationId, workflow, sequence: index + 1, approverId,
          requestedBy: meOf(draft).name, requestedAt, status: "pending", reason: null,
        }),
      );
    }),
});
