// What the Provider portal does: customers, the Business Development team, job
// classification and the platform's own costs.
import { customers } from "./bd";
import { blankWorkspace } from "./seed-workspace";
import { newId } from "./store";
import type { DemoState, Job, Persona } from "./types";
import {
  EMAIL,
  balance,
  emailInvite,
  ownerOf,
  record,
  refuse,
  teamOf,
  workspaceFor,
  type BDMember,
  type StaffMember,
  type Workspace,
} from "./workspace";

const now = () => new Date().toISOString();

export const providerName = (s: DemoState) => s.personas.find((p) => p.id === s.session.provider)?.name ?? "Vivekium";

/* Customers */

export interface CustomerRecord {
  id: string;
  name: string;
  industry: string;
  location: string;
  contact: string;
  email: string;
  signedAt: string | null;
  team: StaffMember[];
  workspace: Workspace | undefined;
  reports: number;
  jobs: Job[];
  candidates: number;
}

/** Every workspace: companies in the demo, and the ones Business Development has signed. */
export function customerRecords(s: DemoState): CustomerRecord[] {
  const shared = (id: string) => {
    const workspace = s.workspaces.find((item) => item.companyId === id);
    const jobs = s.jobs.filter((job) => job.companyId === id);
    const people = s.applications.filter((item) => jobs.some((job) => job.id === item.jobId)).map((item) => item.candidateId);
    return { id, workspace, jobs, team: teamOf(s, id), reports: balance(workspace), candidates: new Set(people).size };
  };
  return [
    ...customers(s).map((lead) => ({
      ...shared(lead.id),
      name: lead.company_name,
      industry: lead.industry ?? "Not set",
      location: lead.location ?? "Not set",
      contact: lead.contact_name ?? "No contact name",
      email: lead.contact_email ?? "No email",
      signedAt: lead.agreement_at,
    })),
    ...s.companies.map((company) => {
      const owner = ownerOf(s, company.id);
      return {
        ...shared(company.id),
        name: company.name,
        industry: company.industry || "Not set",
        location: company.location || "Not set",
        contact: owner?.name ?? "No owner yet",
        email: owner?.email ?? "No email",
        signedAt: null,
      };
    }),
  ];
}

export const wordCount = (text: string) => text.split(/\s+/).filter(Boolean).length;

export interface NewCustomer {
  name: string;
  email: string;
  industry: string;
  culture: string;
  about: string;
}

export function newCustomerErrors(values: NewCustomer): Partial<Record<keyof NewCustomer, string>> {
  const errors: Partial<Record<keyof NewCustomer, string>> = {};
  const count = wordCount(values.culture);
  if (!values.name.trim()) errors.name = "Enter the company name.";
  if (!EMAIL.test(values.email.trim())) errors.email = "Enter a valid owner email.";
  if (!values.industry) errors.industry = "Choose an industry.";
  if (count < 100 || count > 500) errors.culture = "Company culture must be between 100 and 500 words.";
  return errors;
}

export function onboardCustomer(draft: DemoState, values: NewCustomer): void {
  const problem = Object.values(newCustomerErrors(values))[0];
  if (problem) refuse(problem);
  const name = values.name.trim();
  const email = values.email.trim().toLowerCase();
  if (customerRecords(draft).some((item) => item.name.toLowerCase() === name.toLowerCase())) refuse("A customer with this name already exists.");
  if (draft.staff.some((member) => member.email.toLowerCase() === email)) refuse("Someone already uses this email address.");
  const companyId = newId("co");
  const by = providerName(draft);
  draft.companies.push({ id: companyId, name, industry: values.industry, location: "", about: values.about.trim(), culture: values.culture.trim(), benefits: "" });
  draft.workspaces.push(blankWorkspace(companyId, now()));
  const owner: StaffMember = {
    id: newId("staff"),
    companyId,
    name: email.split("@")[0],
    email,
    phone: "",
    role: "client",
    department: null,
    reportsTo: null,
    status: "invited",
    joined: false,
    pins: {},
  };
  draft.staff.push(owner);
  emailInvite(draft, owner, by);
  record(draft, { companyId, team: false, actor: by, target: "Customer", summary: "Onboarded, and the Company Owner invited." });
}

export function editCustomer(draft: DemoState, id: string, values: { industry: string; website: string; notes: string }): void {
  const company = draft.companies.find((item) => item.id === id);
  const lead = draft.leads.find((item) => item.id === id);
  if (company) company.industry = values.industry.trim();
  else if (lead) lead.industry = values.industry.trim() || null;
  Object.assign(workspaceFor(draft, id), { website: values.website.trim(), notes: values.notes.trim() });
  record(draft, { companyId: id, team: false, actor: providerName(draft), target: "Customer", summary: "Details changed." });
}

/** Archiving hides a customer from the active list. It deletes nothing. */
export function setArchived(draft: DemoState, id: string, archived: boolean): void {
  workspaceFor(draft, id).archivedAt = archived ? now() : null;
  record(draft, { companyId: id, team: false, actor: providerName(draft), target: "Customer", summary: archived ? "Archived. Nothing was deleted." : "Restored to the active list." });
}

/* Business Development team */

const bdPersona = (member: BDMember): Persona => ({
  id: member.id,
  portal: "bd",
  name: member.name,
  role: "Business Development",
  email: member.email,
  organisation: "Vivekium (sample)",
  about: "Finds companies that are hiring and turns them into customers.",
});

/** Adds a person when `id` is null, and otherwise changes them. */
export function saveBDMember(draft: DemoState, id: string | null, values: { name: string; email: string; phone: string }): void {
  const email = values.email.trim().toLowerCase();
  if (!EMAIL.test(email)) refuse("Enter a valid work email address.");
  if (draft.bdTeam.some((item) => item.email === email && item.id !== id)) refuse("Someone already uses this email address.");
  const fields = { name: values.name.trim() || "Name not set", email, phone: values.phone.trim() };
  const member = draft.bdTeam.find((item) => item.id === id);
  if (!member) {
    draft.bdTeam.push({ ...fields, id: newId("bd"), status: "invited", signedIn: false, at: now() });
    return;
  }
  // A new address is a new sign-in, so the account is invited again.
  if (member.email !== email) {
    member.signedIn = false;
    if (member.status === "active") member.status = "invited";
  }
  Object.assign(member, fields);
  const persona = draft.personas.find((item) => item.id === id);
  if (persona) Object.assign(persona, bdPersona(member));
  for (const lead of draft.leads) if (lead.owner_user_id === id) lead.owner_name = member.name;
}

/** Demo control: the invited person signs in, and joins the persona switcher. */
export function signInBDMember(draft: DemoState, id: string): void {
  const member = draft.bdTeam.find((item) => item.id === id);
  if (member?.status !== "invited") return;
  Object.assign(member, { status: "active", signedIn: true });
  if (!draft.personas.some((item) => item.id === id)) draft.personas.push(bdPersona(member));
}

export function setBDActive(draft: DemoState, id: string, active: boolean): void {
  const member = draft.bdTeam.find((item) => item.id === id);
  if (member) member.status = active ? (member.signedIn ? "active" : "invited") : "disabled";
}

/** Removes the account. Their leads stay on the board without an owner. */
export function deleteBDMember(draft: DemoState, id: string): void {
  draft.bdTeam = draft.bdTeam.filter((item) => item.id !== id);
  draft.personas = draft.personas.filter((item) => item.id !== id);
  for (const lead of draft.leads) if (lead.owner_user_id === id) Object.assign(lead, { owner_user_id: null, owner_name: null });
  if (draft.session.bd === id) draft.session.bd = draft.personas.find((item) => item.portal === "bd")?.id ?? id;
}

/* Classification */

export const KIND_LABEL = { STEM: "STEM", NON_STEM: "Non-STEM" } as const;
export type Kind = keyof typeof KIND_LABEL;

export const kindOf = (s: DemoState, job: Job): Kind =>
  s.classifications.find((item) => item.jobId === job.id)?.kind ?? (["engineering", "data"].includes(job.family) ? "STEM" : "NON_STEM");

export const finishedAssessments = (s: DemoState, jobId: string) =>
  s.applications.filter((item) => item.jobId === jobId && item.assessment.status === "complete").length;

/** Once someone has finished the assessment, a job keeps its classification. */
export const isLocked = (s: DemoState, jobId: string) => finishedAssessments(s, jobId) > 0;

export function reclassify(draft: DemoState, jobId: string, reason: string): void {
  const item = draft.classifications.find((row) => row.jobId === jobId);
  const job = draft.jobs.find((row) => row.id === jobId);
  if (!item || !job) return refuse("This job is not in the review queue.");
  if (!reason.trim()) refuse("Enter a reason. It is kept in the activity log.");
  if (isLocked(draft, jobId)) refuse("Assessments have finished for this job, so its classification is locked. Use a reports adjustment instead.");
  item.kind = item.kind === "STEM" ? "NON_STEM" : "STEM";
  item.overridden = true;
  record(draft, { companyId: job.companyId, team: false, actor: providerName(draft), target: job.title, summary: `Reclassified as ${KIND_LABEL[item.kind]}. ${reason.trim()}` });
}

/* Cost */

/** Invented unit costs in rupees. No real price is in the demo. */
const UNIT: Record<Kind, number> = { STEM: 46, NON_STEM: 38 };
/** The average above which the page shows a flag. */
export const COST_FLAG = 45;

export interface CostRow {
  name: string;
  assessments: number;
  total: number;
}

/** Sample cost of the finished assessments in this demo, by customer and by role type. */
export function costSummary(s: DemoState): { total: CostRow; byCustomer: CostRow[]; byKind: CostRow[] } {
  const jobs = s.jobs.map((job) => ({ companyId: job.companyId, kind: kindOf(s, job), count: finishedAssessments(s, job.id) }));
  const row = (name: string, part: typeof jobs): CostRow => ({
    name,
    assessments: part.reduce((sum, item) => sum + item.count, 0),
    total: part.reduce((sum, item) => sum + item.count * UNIT[item.kind], 0),
  });
  return {
    total: row("All", jobs),
    byCustomer: s.companies.map((company) => row(company.name, jobs.filter((job) => job.companyId === company.id))),
    byKind: (["STEM", "NON_STEM"] as const).map((kind) => row(`${KIND_LABEL[kind]} roles`, jobs.filter((job) => job.kind === kind))),
  };
}
