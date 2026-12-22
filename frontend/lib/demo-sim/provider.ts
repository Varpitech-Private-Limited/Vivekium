// What the Provider portal does: customers, the Business Development team, job
// classification and the platform's own costs.
import { customers } from "./bd";
import { blankWorkspace } from "./seed-workspace";
import { newId } from "./store";
import type { DemoState, Job, Persona } from "./types";
import {
  EMAIL,
  addOwner,
  balance,
  emailInvite,
  ownerOf,
  record,
  refuse,
  reportsUsed,
  teamOf,
  workspaceFor,
  type AuditEntry,
  type BDMember,
  type Classification,
  type SupportCase,
  type Kind,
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
    ...customers(s).filter((lead) => !s.companies.some((company) => company.id === lead.id)).map((lead) => ({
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
        signedAt: s.leads.find((lead) => lead.id === company.id)?.agreement_at ?? null,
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
  if (customerRecords(draft).some((item) => item.name.toLowerCase() === name.toLowerCase())) refuse("A customer with this name already exists. Open it in the list to invite its Company Owner.");
  const companyId = newId("co");
  const by = providerName(draft);
  draft.companies.push({ id: companyId, name, industry: values.industry, location: "", about: values.about.trim(), culture: values.culture.trim(), benefits: "" });
  draft.workspaces.push(blankWorkspace(companyId, now()));
  const owner = addOwner(draft, companyId, email.split("@")[0], email);
  emailInvite(draft, owner, by);
  record(draft, { companyId, team: false, actor: by, target: "Customer", summary: "Onboarded, and the Company Owner invited." });
}

/** Invite the first owner of a customer that has none, or send a waiting invitation again. */
export function inviteOwner(draft: DemoState, id: string, given: { name: string; email: string }): void {
  const customer = customerRecords(draft).find((item) => item.id === id) ?? refuse("This customer no longer exists.");
  const by = providerName(draft);
  let owner = ownerOf(draft, id);
  if (owner && owner.status !== "invited") refuse("This company already has a Company Owner.");
  if (!owner) {
    if (!given.name.trim() || !EMAIL.test(given.email.trim())) refuse("Enter the owner's name and a valid email address.");
    // A signed lead becomes a company of its own once somebody can enter it.
    if (!draft.companies.some((company) => company.id === id)) {
      const lead = draft.leads.find((item) => item.id === id);
      draft.companies.push({ id, name: customer.name, industry: lead?.industry ?? "", location: lead?.location ?? "", about: "", culture: "", benefits: "" });
    }
    workspaceFor(draft, id);
    owner = addOwner(draft, id, given.name, given.email);
  }
  emailInvite(draft, owner, by);
  record(draft, { companyId: id, team: true, actor: by, target: owner.name, summary: "Invited as Company Owner." });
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

/** Once someone has finished the assessment, a job keeps its classification. */
export const isLocked = (s: DemoState, jobId: string) => s.applications.some((item) => item.jobId === jobId && item.assessment.status === "complete");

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
export const COST_FLAG = 40;

export interface CostRow {
  name: string;
  assessments: number;
  total: number;
}

/** Sample cost of every report used, from the same statements Billing shows. */
export function costSummary(s: DemoState): { total: CostRow; byCustomer: CostRow[]; byKind: CostRow[] } {
  const kinds = ["STEM", "NON_STEM"] as const;
  const row = (name: string, workspaces: Workspace[], of: readonly Kind[] = kinds): CostRow => {
    const used = of.map((kind) => ({ kind, count: workspaces.reduce((sum, workspace) => sum + reportsUsed(workspace, kind), 0) }));
    return {
      name,
      assessments: used.reduce((sum, item) => sum + item.count, 0),
      total: used.reduce((sum, item) => sum + item.count * UNIT[item.kind], 0),
    };
  };
  return {
    total: row("All", s.workspaces),
    byCustomer: s.companies.map((company) => row(company.name, s.workspaces.filter((item) => item.companyId === company.id))),
    byKind: kinds.map((kind) => row(`${KIND_LABEL[kind]} roles`, s.workspaces, [kind])),
  };
}

/* More sample data for the Provider Portal: a fuller Business Development
   team, more jobs to classify, more support conversations and account history. */

/** Adds what is not there yet. Safe to run twice. */
export function addProviderSamples(draft: DemoState, now: Date = new Date()): void {
  const daysAgo = (days: number, hours = 0) => new Date(now.getTime() - days * 86_400_000 - hours * 3_600_000).toISOString();
  const missing = <T extends { id: string }>(list: T[], item: T) => {
    if (!list.some((row) => row.id === item.id)) list.push(item);
  };

  const team: BDMember[] = [
    { id: "bd-meher", name: "Meher Sample", email: "meher.sample@example.com", phone: "+91 90000 00001", status: "active", signedIn: true, at: daysAgo(60) },
    { id: "bd-manav", name: "Manav Sample", email: "manav.sample@example.com", phone: "", status: "disabled", signedIn: true, at: daysAgo(120) },
  ];
  for (const member of team) missing(draft.bdTeam, member);
  const meher = draft.bdTeam.find((item) => item.id === "bd-meher");
  if (meher && !draft.personas.some((item) => item.id === meher.id)) draft.personas.push(bdPersona(meher));

  const classified: Classification[] = [
    { jobId: "job-sales", kind: "NON_STEM", confidence: "Medium", signals: ["Enterprise accounts", "Negotiation"], overridden: false, at: daysAgo(9) },
    { jobId: "job-finance", kind: "NON_STEM", confidence: "Low", signals: ["Financial models", "Statistics", "Audit"], overridden: false, at: daysAgo(7) },
    { jobId: "job-fleet", kind: "STEM", confidence: "Medium", signals: ["Device data", "Team leadership"], overridden: false, at: daysAgo(2) },
    { jobId: "job-backend", kind: "STEM", confidence: "Medium", signals: ["Python", "Payments"], overridden: false, at: daysAgo(25) },
  ];
  for (const item of classified) {
    if (draft.jobs.some((job) => job.id === item.jobId) && !draft.classifications.some((row) => row.jobId === item.jobId)) draft.classifications.push(item);
  }

  const message = (id: string, author_side: "customer" | "staff", author_name: string, body: string, age: number, hours = 0) => ({
    id,
    author_side,
    author_name,
    body,
    created_at: daysAgo(age, hours),
  });
  const threads: SupportCase[] = [
    {
      id: "sup-4",
      companyId: "co-northwind",
      subject: "Adding a second hiring team",
      status: "open",
      createdAt: daysAgo(0, 5),
      assignedTo: null,
      messages: [message("sm-6", "customer", "Asha Sample", "We are opening a Chennai office. Can its recruiters see only their own jobs?", 0, 5)],
    },
    {
      id: "sup-5",
      companyId: "co-saffron",
      subject: "Report balance looks lower than expected",
      status: "awaiting_customer",
      createdAt: daysAgo(4),
      assignedTo: "Priya Sample",
      messages: [
        message("sm-7", "customer", "Imran Sample", "Our balance dropped by one report yesterday but nobody finished an assessment.", 4),
        message("sm-8", "staff", "Priya Sample", "One candidate finished late in the evening, so it shows under yesterday. Could you check the statement on your Billing page and tell us if the name is not one of yours?", 3),
      ],
    },
    {
      id: "sup-6",
      companyId: "co-bluefinch",
      subject: "A candidate cannot open the assessment link",
      status: "resolved",
      createdAt: daysAgo(20),
      assignedTo: "Priya Sample",
      messages: [
        message("sm-9", "customer", "Kiran Sample", "One candidate says the link opens a blank page on her office laptop.", 20),
        message("sm-10", "staff", "Priya Sample", "Her office network blocks the camera. A personal laptop or phone on mobile data will work.", 19),
        message("sm-11", "customer", "Kiran Sample", "That worked. Thank you.", 18),
      ],
    },
    {
      id: "sup-7",
      companyId: "co-northwind",
      subject: "Invoice in our registered company name",
      status: "open",
      createdAt: daysAgo(2),
      assignedTo: null,
      messages: [
        message("sm-12", "customer", "Vikram Sample", "Our invoices show the short name. Accounts needs the registered name.", 2),
        message("sm-13", "customer", "Vikram Sample", "The registered name is Northwind Example Pvt Ltd, as on our GST certificate.", 1),
      ],
    },
  ];
  for (const thread of threads) missing(draft.supportThreads, thread);

  const history: AuditEntry[] = [
    { id: "aud-p-1", companyId: "co-bluefinch", team: false, at: daysAgo(108), actor: "Priya Sample", target: "Customer", summary: "Onboarded, and the Company Owner invited." },
    { id: "aud-p-2", companyId: "co-bluefinch", team: true, at: daysAgo(105), actor: "Kiran Sample", target: "Tanvi Sample", summary: "Invited as HR Head." },
    { id: "aud-p-3", companyId: "co-saffron", team: false, at: daysAgo(59), actor: "Priya Sample", target: "Customer", summary: "Onboarded, and the Company Owner invited." },
    { id: "aud-p-4", companyId: "co-saffron", team: false, at: daysAgo(21), actor: "Priya Sample", target: "Reports", summary: "Added 5. Goodwill for a candidate whose session dropped." },
    { id: "aud-p-5", companyId: "co-northwind", team: false, at: daysAgo(88), actor: "Priya Sample", target: "Customer", summary: "Onboarded, and the Company Owner invited." },
    { id: "aud-p-6", companyId: "co-northwind", team: false, at: daysAgo(30), actor: "Priya Sample", target: "Customer", summary: "Details changed." },
  ];
  for (const entry of history) missing(draft.audit, entry);

  const bluefinch = draft.workspaces.find((item) => item.companyId === "co-bluefinch");
  if (bluefinch && !bluefinch.documents.some((item) => item.type === "gstin_certificate")) {
    bluefinch.documents.push({ type: "gstin_certificate", fileName: "sample-gstin.pdf", size: 1_000, at: daysAgo(100), by: "Kiran Sample" });
  }
}
