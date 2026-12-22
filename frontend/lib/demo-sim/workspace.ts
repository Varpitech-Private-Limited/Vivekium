// What the Company Workspace does behind its management pages: the team and its
// rules (docs/ROLES.md), reports and plans, leadership input, documents and
// support. Every function edits the draft it is given. One that the server
// would refuse throws, and `act` then saves nothing.
import { COMPANY_ROLE_LABELS, LEADERSHIP_ROLES, manageableRoles, requiresDepartment, seatTitle } from "@/lib/staff-roles";
import type { ComplianceDocumentType, ComplianceSlot, StaffRole, SupportMessage, SupportThreadStatus } from "@/lib/types";
import { sendEmail } from "./actions";
import { PLANS, ROLLOVER_MONTHS, TRIAL_DAYS, addMonths, blankWorkspace, gstOn, planExpiry } from "./seed-workspace";
import { newId } from "./store";
import type { DemoState, Job } from "./types";

export type CompanyRole = StaffRole | "client";

export interface StaffMember {
  id: string;
  companyId: string;
  name: string;
  email: string;
  phone: string;
  role: CompanyRole;
  /** The company's own name for the seat: "Founder", "CFO". A name only: it grants nothing. */
  roleTitle?: string;
  /** Department heads only. */
  department: string | null;
  status: "active" | "invited" | "disabled";
  /** True once the invitation was accepted. */
  joined: boolean;
  /** Permissions set for this person alone; everything else follows the role. */
  pins: Record<string, boolean>;
  /** Their own connected mailbox (W-70): only they connect or disconnect it. */
  mailbox?: { email: string; provider: string } | null;
}

export interface AuditEntry {
  id: string;
  companyId: string;
  /** A change to the team. The rest are account changes only the Provider lists. */
  team: boolean;
  at: string;
  actor: string;
  target: string;
  summary: string;
}

/** Reports bought or given together, which expire together. */
export interface Lot {
  id: string;
  name: string;
  left: number;
  at: string;
  expiresAt: string;
}

export interface Purchase {
  id: string;
  planId: string;
  name: string;
  reports: number;
  price: number;
  gst: number;
  at: string;
  invoice: string;
}

export interface Ledger {
  id: string;
  at: string;
  event: "added" | "used" | "adjusted" | "expired";
  delta: number;
  note: string;
  /** On a report used: the role type of the job it was used for. */
  kind?: Kind;
}

export interface Workspace {
  companyId: string;
  website: string;
  phone: string;
  tagline: string;
  colour: string;
  /** Added by the Company Owner, and picked from everywhere else. */
  departments: string[];
  /** The Provider's own notes. */
  notes: string;
  archivedAt: string | null;
  createdAt: string;
  lots: Lot[];
  purchases: Purchase[];
  ledger: Ledger[];
  documents: { type: ComplianceDocumentType; fileName: string; size: number; at: string; by: string }[];
}

export interface LeadershipInput {
  id: string;
  companyId: string;
  authorId: string;
  /** A department has one input, whoever heads it. Null for a company leader, who has their own. */
  department: string | null;
  version: number;
  savedBy: string;
  at: string;
  usedDraft: boolean;
  /** An administrator wrote it while nobody held the role. */
  onBehalf?: boolean;
  goals: string;
  requirements: string;
  ideal: string;
  notUsed: { text: string; reason: keyof typeof NOT_USED }[];
}

export interface SupportCase {
  id: string;
  companyId: string;
  subject: string;
  status: SupportThreadStatus;
  createdAt: string;
  assignedTo: string | null;
  messages: SupportMessage[];
}

export interface BDMember {
  id: string;
  name: string;
  email: string;
  phone: string;
  status: "active" | "invited" | "disabled";
  signedIn: boolean;
  at: string;
}

export type Kind = "STEM" | "NON_STEM";
export interface Classification {
  jobId: string;
  kind: Kind;
  confidence: string;
  signals: string[];
  overridden: boolean;
  at: string;
}

/** The collections these two portals add to `DemoState`. */
export interface WorkspaceState {
  staff: StaffMember[];
  audit: AuditEntry[];
  workspaces: Workspace[];
  leadership: LeadershipInput[];
  supportThreads: SupportCase[];
  bdTeam: BDMember[];
  classifications: Classification[];
}

const now = () => new Date().toISOString();
export const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** What the server would answer instead of making the change. */
export function refuse(message: string): never {
  throw new Error(message);
}

/* Permissions */

const TOP: CompanyRole[] = ["ceo", "md"];
/** The columns of `GRANTS`. */
export const ROLE_COLUMNS: CompanyRole[] = [
  "client", "recruitment_manager", "hr_manager", "recruiter", "hiring_manager", "interview_manager", "ceo", "md", "functional_head", "chro", "cxo", "coordinator", "bgv_officer",
];

/**
 * Who holds each permission: a copy of `_MATRIX` in the server's
 * `services/capabilities.py`. A capital letter is on by default, a small one can
 * be granted, and "-" or "!" can never be given to that role.
 * A test reads docs/ROLES.md and fails when the two differ.
 */
export const GRANTS: Record<string, string> = {
  manage_staff: "A A A - - - - - - - - - -",
  assign_roles: "A A A - - - - - - - - - -",
  transfer_ownership: "A - - - - - - - - - - - -",
  view_staff: "A A A A o o A A o A o o o",
  view_staff_audit: "A A A o o o o o o o o o o",
  manage_departments: "A o o o o o o o o o o o o",
  edit_company_profile: "A A A A A o o o o o o o o",
  manage_compliance_documents: "A A A A A o o o o o o o o",
  view_compliance_documents: "A A A A A o A A o o o o o",
  manage_billing: "A A A A A o o o o o o o o",
  view_billing: "A A A A A o A A o o o o o",
  open_support_threads: "A A A A A A o o o A A A A",
  connect_own_mailbox: "A A A A A A A A A A A A A",
  author_leadership_intelligence: "o o o o o o A A A o o o o",
  complete_evaluation_inputs: "A A o o o o o o o o o o o",
  view_leadership_intelligence: "A o o o o o A A o o o o o",
  create_job: "A A A A C - - - - A o - -",
  view_company_jobs: "A A A A A A A A A A A A A",
  view_all_jobs: "A A A o o - o o A A o o o",
  edit_job_description: "A A A D S - - - - A s - -",
  add_compensation: "A A A A A o o o o A o o o",
  delete_job: "A S A S - - - - - A - - -",
  assign_recruiter: "A A A - - - - - - A - - -",
  assign_hiring_manager: "A A A S - - - - - A - - -",
  manage_job_team: "A A A s s - - - - A - - -",
  approve_requisition: "A A A - S - S S - A S - -",
  publish_job: "X A A S - - - - - A - - -",
  close_job: "A A A S s - - - - A - - -",
  reject_jd: "A A A - ! - - - - A - - -",
  view_databank: "A A A A A o o o o A o o o",
  trigger_matching: "A A A A A o o o o o o o o",
  upload_resumes: "A A S S S - - - - s - - -",
  view_review_screen: "A A A S S S s s A A s S S",
  delete_profile: "A S A S - - - - - A - - -",
  decide_profile: "A A S S S - - - - s s - -",
  update_pipeline_status: "A A S S s - - - - s - s -",
  download_profiles: "A A s S s - - - - s - - -",
  share_profiles: "A s s s s - - - - s - - -",
  view_candidate_communication: "A A S S S - - - - s - S -",
  use_conversations: "A A - S S - - - - - - S -",
  send_outreach: "A A - S S - - - - - - s -",
  view_candidate_reports: "A A A S S S s s A A s s s",
  view_candidate_ratings: "A A A S S S s s A A s s s",
  view_detailed_analysis: "A S A S S S s s A A s - -",
  download_reports: "A s s S s - - - - A - - -",
  share_reports: "A s s s s - - - - s - - -",
  add_team_review_remark: "A S S X X S - - - s S - -",
  submit_hiring_recommendation: "A A A S S - - - - A S - -",
  edit_must_have_skills: "A S A ! S - - - - A - - -",
  edit_nice_to_have_skills: "A S A ! S - - - - A - - -",
  edit_behavioural_competencies: "A S A ! S - - - - A - - -",
  edit_job_philosophy: "A S A ! S - - - - A - - -",
  edit_evaluation_rubrics: "A S A ! S - - - - A - - -",
  finalize_role_definition: "A S A ! S - - - - A - - -",
  approve_framework: "A A A - S - - - - A S - -",
  approve_decision: "A A A - S - S S - A S - -",
  integrity_disposition: "X A A - - - - - - - - - -",
  retrieve_disputed_assessment: "A o o o o o o o o o o o o",
  give_ai_feedback: "A A A A A A o o o A o o o",
  schedule_interviews: "A A S S S - - - - - - S -",
  manage_bgv: "A A A S - - - - - A - - S",
  view_bgv: "A A A S S - - - - A - - S",
  view_bgv_findings: "A s s - - - - - - A - - S",
  download_bgv_documents: "A s s - - - - - - s - - S",
  view_dashboard: "A A A A A A A A A A A A A",
  view_intelligence_dashboards: "A A A A A o A A o A A o o",
  export_records: "A o A o - - o o - A o - -",
  manage_intelligence_configuration: "A A A - - - - - - o - - -",
};

export const CAPABILITIES = Object.keys(GRANTS);

export function capabilityLabel(name: string): string {
  const words = name.replaceAll("_", " ").replace(/\bjd\b/, "JD").replace("bgv", "background verification").replace(/\bai\b/, "AI");
  return words[0].toUpperCase() + words.slice(1);
}

const cell = (role: CompanyRole, capability: string) => GRANTS[capability]?.split(" ")[ROLE_COLUMNS.indexOf(role)] ?? "-";
export const byRole = (role: CompanyRole, capability: string) => /[A-Z]/.test(cell(role, capability));
export const canEverHold = (role: CompanyRole, capability: string) => /[a-z]/i.test(cell(role, capability));

export function holds(member: StaffMember | undefined, capability: string): boolean {
  if (!member || member.status !== "active" || !canEverHold(member.role, capability)) return false;
  return member.pins[capability] ?? byRole(member.role, capability);
}

/* Team */

export const findStaff = (s: DemoState, id: string | null) => s.staff.find((member) => member.id === id);
export const teamOf = (s: DemoState, companyId: string) => s.staff.filter((member) => member.companyId === companyId);
export const ownerOf = (s: DemoState, companyId: string) => s.staff.find((member) => member.companyId === companyId && member.role === "client");
export const companyName = (s: DemoState, id: string) =>
  s.companies.find((company) => company.id === id)?.name ?? s.leads.find((lead) => lead.id === id)?.company_name ?? "A former customer";

export const departmentsOf = (s: DemoState, companyId: string): string[] =>
  s.workspaces.find((item) => item.companyId === companyId)?.departments ?? [];

export function record(draft: DemoState, entry: Omit<AuditEntry, "id" | "at">): void {
  draft.audit.unshift({ ...entry, id: newId("aud"), at: now() });
}

/** What somebody's seat is called: the company's name for it, or the role's. */
export const titleOf = (member: Pick<StaffMember, "role" | "roleTitle">) => seatTitle({ role: member.role, role_title: member.roleTitle });

/** The title as it is stored. It may not borrow the name of a role its holder does not have. */
function cleanTitle(role: CompanyRole, title = ""): string | undefined {
  const shown = title.trim().replace(/\s+/g, " ");
  const same = (label: string) => label.toLowerCase() === shown.toLowerCase();
  if (!shown || same(COMPANY_ROLE_LABELS[role])) return undefined;
  if (shown.length > 60) refuse("A role name is at most 60 characters.");
  if (Object.values(COMPANY_ROLE_LABELS).some(same)) refuse(`${shown} is already a role here. Choose it from the list instead.`);
  return shown;
}

const ABOUT: Record<CompanyRole, string> = {
  client: "Owns the workspace, the plan and every permission in it.",
  recruitment_manager: "Runs the workspace day to day and manages the team below.",
  hr_manager: "Owns hiring across departments and manages the team below.",
  recruiter: "Publishes jobs, keeps candidates informed and records decisions.",
  hiring_manager: "Writes the JD and reads each analysis.",
  interview_manager: "Reads the analysis and probing questions before an interview.",
  ceo: "Writes what the whole company needs from the people it hires.",
  md: "Writes the business view of who the company should hire.",
  functional_head: "Writes what the department needs from the people it hires.",
  chro: "Leads HR, and approves what the company sends them.",
  cxo: "Takes part in leadership hiring, and approves what is sent to them.",
  coordinator: "Arranges interviews and keeps candidates informed.",
  bgv_officer: "Handles background verification on the jobs they are added to.",
};

/** Keep the persona switcher showing the same person the team list shows. */
export function syncPersona(draft: DemoState, member: StaffMember): void {
  const persona = draft.personas.find((item) => item.id === member.id && item.portal === "company");
  if (!persona) return;
  const role = titleOf(member);
  if (persona.role !== role) persona.about = ABOUT[member.role];
  Object.assign(persona, { name: member.name, email: member.email, role });
}

export const WHO_MANAGES = "Only the Company Owner, a Company Admin and the HR Head manage the team.";
const LEADERS: CompanyRole[] = [...LEADERSHIP_ROLES];

/** Where somebody lands: a leader on the one page they write, everybody else on the overview. */
export const companyHome = (s: DemoState, id: string) =>
  holds(findStaff(s, id), "author_leadership_intelligence") ? "/org/leadership" : "/org";

/** Whether `actor` may change `target`: strictly below, and a leader only by the Company Owner. */
export const manages = (actor: StaffMember, target: StaffMember) =>
  actor.companyId === target.companyId && holds(actor, "manage_staff") && (manageableRoles(actor.role) as CompanyRole[]).includes(target.role);

/** The person acting and the person acted on, in one company. */
function pair(draft: DemoState, actorId: string, targetId: string): { actor: StaffMember; target: StaffMember } {
  const actor = findStaff(draft, actorId);
  const target = findStaff(draft, targetId);
  if (!actor || !target || target.companyId !== actor.companyId) return refuse("This person is not in your company.");
  return { actor, target };
}

function managed(draft: DemoState, actorId: string, targetId: string): { actor: StaffMember; target: StaffMember } {
  const people = pair(draft, actorId, targetId);
  if (!holds(people.actor, "manage_staff")) refuse(WHO_MANAGES);
  if (people.actor === people.target) refuse(people.actor.role === "client" ? "You cannot change your own role or account. Transfer ownership first." : "You cannot change your own role or account.");
  if (!manages(people.actor, people.target)) refuse(LEADERS.includes(people.target.role) ? "Only the Company Owner manages company leaders and department heads." : "You can only manage people below your own level.");
  return people;
}

const logTeam = (draft: DemoState, actor: string, target: StaffMember, summary: string) =>
  record(draft, { companyId: target.companyId, team: true, actor, target: target.name, summary });

export interface StaffValues {
  name: string;
  email: string;
  phone: string;
  role: StaffRole;
  roleTitle?: string;
  department: string | null;
}

export function emailInvite(draft: DemoState, member: StaffMember, inviter: string): void {
  const company = companyName(draft, member.companyId);
  sendEmail(draft, {
    to: member.email,
    toName: member.name,
    from: company,
    template: "staff_invite",
    data: { company, inviter, staffRole: titleOf(member) },
  });
}

/** A new company's one owner, invited. Give the company its name first. */
export function addOwner(draft: DemoState, companyId: string, name: string, email: string): StaffMember {
  const address = email.trim().toLowerCase();
  if (draft.staff.some((member) => member.email.toLowerCase() === address)) refuse("Someone already uses this email address.");
  const owner: StaffMember = {
    id: newId("staff"), companyId, name: name.trim(), email: address, phone: "", role: "client", department: null, status: "invited", joined: false, pins: {},
  };
  draft.staff.push(owner);
  return owner;
}

export function inviteStaff(draft: DemoState, actorId: string, values: StaffValues): string {
  const actor = findStaff(draft, actorId);
  if (!actor || !holds(actor, "manage_staff")) return refuse(WHO_MANAGES);
  if (!manageableRoles(actor.role).includes(values.role)) refuse("You can only invite people into a role you manage, below your own level.");
  const email = values.email.trim().toLowerCase();
  if (!values.name.trim() || !EMAIL.test(email)) refuse("Enter a name and a valid email address.");
  if (draft.staff.some((member) => member.email.toLowerCase() === email)) refuse("Someone already uses this email address.");
  if (requiresDepartment(values.role) && !values.department) refuse("Choose the department they lead.");
  const member: StaffMember = {
    id: newId("staff"),
    companyId: actor.companyId,
    name: values.name.trim(),
    email,
    phone: values.phone.trim(),
    role: values.role,
    roleTitle: cleanTitle(values.role, values.roleTitle),
    department: requiresDepartment(values.role) ? values.department : null,
    status: "invited",
    joined: false,
    pins: {},
  };
  draft.staff.push(member);
  emailInvite(draft, member, actor.name);
  logTeam(draft, actor.name, member, `Invited as ${titleOf(member)}.`);
  return member.id;
}

export function resendInvite(draft: DemoState, actorId: string, id: string): void {
  const { actor, target } = managed(draft, actorId, id);
  if (target.status !== "invited") refuse("This invitation was already accepted.");
  emailInvite(draft, target, actor.name);
  logTeam(draft, actor.name, target, "Invitation sent again.");
}

/** The invited person signs in, and can then be chosen in the persona switcher. */
export function acceptInvite(draft: DemoState, id: string, name?: string): void {
  const member = findStaff(draft, id);
  if (!member || member.status !== "invited") return refuse("This invitation is no longer open.");
  if (name?.trim()) member.name = name.trim();
  member.status = "active";
  member.joined = true;
  draft.personas.push({
    id,
    portal: "company",
    name: member.name,
    role: titleOf(member),
    email: member.email,
    organisation: companyName(draft, member.companyId),
    about: ABOUT[member.role],
  });
  logTeam(draft, member.name, member, "Accepted the invitation.");
}

export function editStaff(
  draft: DemoState,
  actorId: string,
  id: string,
  values: Omit<StaffValues, "email">,
): void {
  const { actor, target } = managed(draft, actorId, id);
  const name = values.name.trim();
  const phone = values.phone.trim();
  if (!name) refuse("Enter a name.");
  if (!manageableRoles(actor.role).includes(values.role)) refuse("You can only give a role you manage, below your own level.");
  if (requiresDepartment(values.role) && !values.department) refuse("Choose the department they lead.");
  const before = { ...target };
  const department = requiresDepartment(values.role) ? values.department : null;
  Object.assign(target, { name, phone, role: values.role, roleTitle: cleanTitle(values.role, values.roleTitle), department });
  syncPersona(draft, target);

  if (before.name !== name || before.phone !== phone) logTeam(draft, actor.name, target, "Contact details changed.");
  if (titleOf(before) !== titleOf(target) || before.role !== target.role) logTeam(draft, actor.name, target, `Role changed from ${titleOf(before)} to ${titleOf(target)}.`);
  else if (before.department !== department) logTeam(draft, actor.name, target, `Department changed to ${department}.`);
}

export function setActive(draft: DemoState, actorId: string, id: string, active: boolean): void {
  const { actor, target } = managed(draft, actorId, id);
  target.status = active ? (target.joined ? "active" : "invited") : "disabled";
  logTeam(draft, actor.name, target, active ? "Account reactivated." : "Account deactivated.");
}

export function setPins(draft: DemoState, actorId: string, id: string, pins: Record<string, boolean>): void {
  const { actor, target } = managed(draft, actorId, id);
  const changed = CAPABILITIES.filter((name) => pins[name] !== target.pins[name]);
  if (!changed.length) return;
  for (const name of changed.filter((item) => pins[item])) {
    if (!canEverHold(target.role, name)) refuse(`${COMPANY_ROLE_LABELS[target.role]} can never hold "${capabilityLabel(name)}".`);
    if (!holds(actor, name)) refuse("You can only grant permissions you hold yourself.");
  }
  target.pins = { ...pins };
  const words = changed.map((name) => `${capabilityLabel(name)}: ${pins[name] === undefined ? "follows role" : pins[name] ? "granted" : "revoked"}`);
  logTeam(draft, actor.name, target, `Permissions changed. ${words.join("; ")}.`);
}

/** One step, so there is never a moment with two owners or none. */
function passOwnership(draft: DemoState, target: StaffMember, by: string): void {
  const owner = ownerOf(draft, target.companyId);
  if (target === owner) refuse("This person is already the Company Owner.");
  if (target.status !== "active") refuse("Choose a colleague whose account is active.");
  if (owner) {
    Object.assign(owner, { role: "recruitment_manager", roleTitle: undefined, pins: {} });
  }
  Object.assign(target, { role: "client", roleTitle: undefined, pins: {}, department: null });
  if (owner) syncPersona(draft, owner);
  syncPersona(draft, target);
  logTeam(draft, by, target, owner ? `Became the Company Owner. ${owner.name} is now a Company Admin.` : "Became the Company Owner.");
}

export function transferOwnership(draft: DemoState, actorId: string, id: string): void {
  const { actor, target } = pair(draft, actorId, id);
  if (!holds(actor, "transfer_ownership")) refuse("Only the Company Owner can transfer ownership.");
  passOwnership(draft, target, actor.name);
}

export function transferOwnershipAsProvider(draft: DemoState, id: string, by: string): void {
  passOwnership(draft, findStaff(draft, id) ?? refuse("This person is not in the company."), by);
}

/* Departments */

/** The company's list, for the one person who may change it. */
function ownDepartments(draft: DemoState, actorId: string): Workspace {
  const actor = findStaff(draft, actorId);
  if (!actor || !holds(actor, "manage_departments")) return refuse("Only the Company Owner adds, renames and removes departments.");
  return workspaceFor(draft, actor.companyId);
}

/** A name nobody in the list has yet, apart from the department being renamed. */
function freeName(workspace: Workspace, name: string, current?: string): string {
  const shown = name.trim().replace(/\s+/g, " ");
  if (!shown) refuse("Enter a department name.");
  const taken = workspace.departments.find((item) => item !== current && item.toLowerCase() === shown.toLowerCase());
  if (taken) refuse(`You already have a department called ${taken}.`);
  return shown;
}

export function addDepartment(draft: DemoState, actorId: string, name: string): void {
  const workspace = ownDepartments(draft, actorId);
  workspace.departments = [...workspace.departments, freeName(workspace, name)].sort();
}

/** The new name follows to the jobs, the department head and what they wrote. */
export function renameDepartment(draft: DemoState, actorId: string, from: string, to: string): void {
  const workspace = ownDepartments(draft, actorId);
  const name = freeName(workspace, to, from);
  workspace.departments = workspace.departments.map((item) => (item === from ? name : item)).sort();
  for (const row of [...draft.jobs, ...draft.staff, ...draft.leadership]) {
    if (row.companyId === workspace.companyId && row.department === from) row.department = name;
  }
}

export const headsOf = (s: DemoState, companyId: string, department: string) =>
  leadersOf(s, companyId).departments.filter((member) => member.department === department);

/** Off the lists people choose from. Jobs already in it keep it. */
export function removeDepartment(draft: DemoState, actorId: string, name: string): void {
  const workspace = ownDepartments(draft, actorId);
  const [head] = headsOf(draft, workspace.companyId, name);
  if (head) refuse(`${head.name} heads ${name}. Move them to another department or deactivate them first.`);
  workspace.departments = workspace.departments.filter((item) => item !== name);
}

/* Reports and plans */

export const inr = (amount: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(amount);

export function workspaceFor(draft: DemoState, companyId: string): Workspace {
  let workspace = draft.workspaces.find((item) => item.companyId === companyId);
  if (!workspace) {
    workspace = blankWorkspace(companyId, now());
    draft.workspaces.push(workspace);
  }
  return workspace;
}

const move = (workspace: Workspace, event: Ledger["event"], delta: number, note: string, at = now(), kind?: Kind) =>
  workspace.ledger.unshift({ id: newId("led"), at, event, delta, note, kind });

/** Reports available, never below zero: `spendReport` refuses when there are none. */
export const balance = (workspace: Workspace | undefined, at = now()) =>
  (workspace?.ledger ?? []).reduce((sum, row) => sum + row.delta, 0) -
  (workspace?.lots ?? []).filter((lot) => lot.expiresAt <= at).reduce((sum, lot) => sum + lot.left, 0);

/** Refuse, in the same words for the company and the candidate, when an assessment could not be paid for. */
export function needReports(s: DemoState, companyId: string | undefined): void {
  if (companyId && balance(s.workspaces.find((item) => item.companyId === companyId)) <= 0) {
    refuse(`${companyName(s, companyId)} has no reports left, so assessments are paused until it buys a plan on its Billing page or the Provider adds reports.`);
  }
}

/** Reports used by finished assessments, of one role type or of both. Billing, classification and cost all read this. */
export const reportsUsed = (workspace: Workspace | undefined, kind?: Kind) =>
  (workspace?.ledger ?? []).filter((row) => row.event === "used" && (!kind || row.kind === kind)).length;

/** Take what is past its term (three months, or 30 days for the Trial) off the balance, with a line in the statement for each. */
export function expireReports(workspace: Workspace, at = now()): void {
  for (const lot of workspace.lots) {
    if (lot.left === 0 || lot.expiresAt > at) continue;
    const term = Date.parse(lot.expiresAt) - Date.parse(lot.at) < 60 * 86_400_000 ? `${TRIAL_DAYS} days` : "three months";
    move(workspace, "expired", -lot.left, `${lot.name}, unused after ${term}`, lot.expiresAt);
    lot.left = 0;
  }
  workspace.ledger.sort((a, b) => b.at.localeCompare(a.at));
}

/** Use the reports that expire first. */
function draw(workspace: Workspace, count: number): void {
  for (const lot of [...workspace.lots].sort((a, b) => a.expiresAt.localeCompare(b.expiresAt))) {
    const taken = Math.min(lot.left, count);
    lot.left -= taken;
    count -= taken;
  }
}

function addLot(workspace: Workspace, name: string, reports: number, at: string, expiresAt = addMonths(at, ROLLOVER_MONTHS)): void {
  workspace.lots.push({ id: newId("lot"), name, left: reports, at, expiresAt });
}

export const alreadyBought = (workspace: Workspace | undefined, planId: string) =>
  Boolean(PLANS.find((plan) => plan.id === planId)?.oneTime && workspace?.purchases.some((row) => row.planId === planId));

/** A simulated purchase. Nothing is charged and no payment detail is asked for. */
export function buyPlan(draft: DemoState, actorId: string, planId: string): void {
  const actor = findStaff(draft, actorId);
  const plan = PLANS.find((item) => item.id === planId) ?? refuse("This plan is not on sale.");
  if (!actor || !holds(actor, "manage_billing")) return refuse("Your role can read billing but not buy a plan.");
  const workspace = workspaceFor(draft, actor.companyId);
  if (alreadyBought(workspace, planId)) refuse("The Trial can be bought once for each company. Choose another plan.");
  const at = now();
  expireReports(workspace, at);
  addLot(workspace, `${plan.name} plan`, plan.reports, at, planExpiry(plan, at));
  const count = draft.workspaces.reduce((sum, item) => sum + item.purchases.length, 0);
  workspace.purchases.unshift({
    id: newId("buy"),
    planId,
    name: plan.name,
    reports: plan.reports,
    price: plan.price,
    gst: gstOn(plan.price),
    at,
    invoice: `DEMO-${String(count + 1).padStart(4, "0")}`,
  });
  move(workspace, "added", plan.reports, `${plan.name} plan`, at);
  record(draft, { companyId: actor.companyId, team: false, actor: actor.name, target: `${plan.name} plan`, summary: `Bought, ${plan.reports} reports added. Simulated, nothing charged.` });
}

/** The role type a job was classified as; the statement keeps it with each report used. */
export const kindOf = (s: DemoState, job: Job): Kind =>
  s.classifications.find((item) => item.jobId === job.id)?.kind ?? (["engineering", "data"].includes(job.family) ? "STEM" : "NON_STEM");

/** A finished assessment uses one report. */
export function spendReport(draft: DemoState, job: Job | undefined): void {
  if (!job) return;
  needReports(draft, job.companyId);
  const workspace = workspaceFor(draft, job.companyId);
  expireReports(workspace);
  draw(workspace, 1);
  move(workspace, "used", -1, "", now(), kindOf(draft, job));
}

/** The Provider adds or takes away reports, with a reason the customer can read. */
export function adjustReports(draft: DemoState, companyId: string, change: number, reason: string, by: string): void {
  if (!Number.isInteger(change) || change === 0 || Math.abs(change) > 1_000) refuse("Enter a whole number of reports, such as 5 or -5, up to 1,000.");
  if (!reason.trim()) refuse("Enter a reason. The customer sees it in their statement.");
  const workspace = workspaceFor(draft, companyId);
  const at = now();
  expireReports(workspace, at);
  if (change < 0 && balance(workspace, at) + change < 0) refuse("This would take away more reports than the customer has.");
  if (change > 0) addLot(workspace, "Adjustment", change, at);
  else draw(workspace, -change);
  move(workspace, "adjusted", change, reason.trim(), at);
  record(draft, { companyId, team: false, actor: by, target: "Reports", summary: `${change > 0 ? "Added" : "Took away"} ${Math.abs(change)}. ${reason.trim()}` });
}

/** Demo control: everything bought and used so far becomes one month older. */
export function passMonth(draft: DemoState, companyId: string): void {
  const workspace = workspaceFor(draft, companyId);
  for (const row of [...workspace.lots, ...workspace.purchases, ...workspace.ledger]) row.at = addMonths(row.at, -1);
  for (const lot of workspace.lots) lot.expiresAt = addMonths(lot.expiresAt, -1);
  expireReports(workspace);
}

/* Leadership Intelligence */

/** Why a saved line is kept out of ranking and assessment. */
export const NOT_USED = {
  protected_attribute: "It names a personal characteristic, which can never be a hiring criterion.",
  culture_fit: "It names culture fit, which an assessment cannot judge.",
  not_observable: "It describes a quality rather than something a person could be seen doing.",
  too_long: "It is longer than one line may be. Split it into shorter sentences.",
} as const;

// shortcut: a word list stands in for the server's check; extend it if a demo line slips past.
const LINE_RULES: [keyof typeof NOT_USED, RegExp][] = [
  ["protected_attribute", /\b(age|aged|young|old|male|female|men|women|gender|married|unmarried|single|religion|religious|caste|pregnan\w*|disab\w*)\b/i],
  ["culture_fit", /\bcultur\w* fit\b/i],
  ["not_observable", /\b(passionate|hard[- ]?working|smart|rockstar|dynamic|go-getter|positive attitude)\b/i],
  ["too_long", /^.{241,}$/],
];

export const linesNotUsed = (text: string): LeadershipInput["notUsed"] =>
  text
    .split(/\n+/)
    .map((line) => line.trim())
    .flatMap((line) => {
      const rule = LINE_RULES.find(([, pattern]) => pattern.test(line));
      return rule ? [{ text: line, reason: rule[0] }] : [];
    });

/** A leader's latest input: their department's, or their own for the whole company. */
export const leaderInput = (s: DemoState, leader: StaffMember) =>
  s.leadership.find((item) => item.companyId === leader.companyId && item.department === leader.department && (leader.department || item.authorId === leader.id));

/** Everybody who writes, in the two groups the overview shows. */
export function leadersOf(s: DemoState, companyId: string): { company: StaffMember[]; departments: StaffMember[] } {
  const team = teamOf(s, companyId).filter((member) => member.status !== "disabled");
  return { company: team.filter((member) => TOP.includes(member.role)), departments: team.filter((member) => member.role === "functional_head") };
}

export function saveLeadership(
  draft: DemoState,
  actorId: string,
  values: Omit<LeadershipWords, "onBehalf">,
): void {
  const actor = findStaff(draft, actorId);
  if (!actor || !holds(actor, "author_leadership_intelligence")) return refuse("Only your company's leaders and department heads write this.");
  write(draft, actor, actor.department, leaderInput(draft, actor), values);
}

type LeadershipWords = Pick<LeadershipInput, "goals" | "requirements" | "ideal" | "usedDraft" | "onBehalf">;

function write(draft: DemoState, actor: StaffMember, department: string | null, before: LeadershipInput | undefined, values: LeadershipWords): void {
  const words = [values.goals, values.requirements, values.ideal].join("\n");
  if (!words.trim()) refuse("Write at least one of the three sections before saving.");
  const next: LeadershipInput = {
    ...values,
    id: before?.id ?? newId("lead-in"),
    companyId: actor.companyId,
    authorId: actor.id,
    department,
    version: (before?.version ?? 0) + 1,
    savedBy: actor.name,
    at: now(),
    notUsed: linesNotUsed(words),
  };
  draft.leadership = [...draft.leadership.filter((item) => item !== before), next];
}

/** The leadership roles nobody holds, null being the company's own. */
export const emptySeats = (s: DemoState, companyId: string): (string | null)[] => [
  ...(leadersOf(s, companyId).company.length ? [] : [null]),
  ...(s.workspaces.find((item) => item.companyId === companyId)?.departments ?? []).filter((name) => !headsOf(s, companyId, name).length),
];

/** What was last written for one of them. */
export const seatInput = (s: DemoState, companyId: string, department: string | null) =>
  s.leadership.find((item) => item.companyId === companyId && item.department === department && (department !== null || item.onBehalf));

/** An administrator writes for a role nobody holds; the record keeps their name. */
export function saveOnBehalf(draft: DemoState, actorId: string, department: string | null, values: Omit<LeadershipWords, "onBehalf">): void {
  const actor = findStaff(draft, actorId);
  if (!actor || !holds(actor, "complete_evaluation_inputs")) return refuse("Only a company administrator writes this for an empty role.");
  if (!emptySeats(draft, actor.companyId).includes(department)) refuse("Somebody holds this role, so they write their own input.");
  write(draft, actor, department, seatInput(draft, actor.companyId, department), { ...values, onBehalf: true });
}

/* Compliance documents */

const DOCUMENTS: [ComplianceDocumentType, string, ComplianceSlot["group"]][] = [
  ["gstin_certificate", "GSTIN Certificate", "tax"],
  ["pan_card", "PAN Card", "tax"],
  ["tan_number", "TAN (Tax Deduction Account Number)", "tax"],
  ["signed_agreement", "Signed Agreement / Schedule of Terms", "commercial"],
  ["purchase_order", "Purchase Order (PO)", "commercial"],
  ["msme_certificate", "MSME Certificate", "commercial"],
];

/** Every filed document opens this one page, whatever was chosen. */
export const SAMPLE_DOCUMENT = "/demo/sample-document.pdf";

export const documentSlots = (workspace: Workspace | undefined): ComplianceSlot[] =>
  DOCUMENTS.map(([document_type, label, group]) => {
    const file = workspace?.documents.find((item) => item.type === document_type);
    return {
      document_type,
      label,
      group,
      document: file
        ? { id: document_type, document_type, label, group, file_name: file.fileName, size_bytes: file.size, uploaded_at: file.at, uploaded_by_name: file.by }
        : null,
    };
  });

export function removeDocument(draft: DemoState, companyId: string, type: ComplianceDocumentType): void {
  const workspace = workspaceFor(draft, companyId);
  workspace.documents = workspace.documents.filter((item) => item.type !== type);
}

/** Files the sample document. The chosen file is never opened; only its slot is filled. */
export function fileDocument(draft: DemoState, companyId: string, type: ComplianceDocumentType, by: string): void {
  removeDocument(draft, companyId, type);
  workspaceFor(draft, companyId).documents.push({ type, fileName: `sample-${type.replaceAll("_", "-")}.pdf`, size: 1_000, at: now(), by });
}

/* Support */

const says = (author_side: SupportMessage["author_side"], author_name: string, body: string): SupportMessage => ({
  id: newId("sm"),
  author_side,
  author_name,
  body: body.trim(),
  created_at: now(),
});

export function openSupport(draft: DemoState, actorId: string, subject: string, body: string): string {
  const actor = findStaff(draft, actorId);
  if (!actor || !holds(actor, "open_support_threads")) return refuse("Your role cannot write to support.");
  const id = newId("sup");
  draft.supportThreads.unshift({
    id,
    companyId: actor.companyId,
    subject: subject.trim(),
    status: "open",
    createdAt: now(),
    assignedTo: null,
    messages: [says("customer", actor.name, body)],
  });
  return id;
}

/** A reply passes the turn to the other side, and reopens a resolved conversation. */
export function replySupport(draft: DemoState, id: string, side: "customer" | "staff", name: string, body: string): void {
  const thread = draft.supportThreads.find((item) => item.id === id);
  if (!thread) return refuse("This conversation no longer exists.");
  thread.messages.push(says(side, name, body));
  thread.status = side === "customer" ? "open" : "awaiting_customer";
  if (side === "staff") thread.assignedTo ??= name;
}

export function setSupportStatus(draft: DemoState, id: string, status: SupportThreadStatus): void {
  const thread = draft.supportThreads.find((item) => item.id === id);
  if (thread) thread.status = status;
}
