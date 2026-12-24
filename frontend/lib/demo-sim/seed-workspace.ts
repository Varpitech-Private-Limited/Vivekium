// Sample staff, plans, purchases and support for the company
// workspace. Spread into `createSeed()`, so nothing here may import `store.ts`.
import type { SupportMessage } from "@/lib/types";
import type { AccessState, DemoApproval } from "./access";
import type { Persona } from "./types";
import type { AuditEntry, Kind, Ledger, Lot, Purchase, StaffMember, Workspace, WorkspaceState } from "./workspace";

export const GST_PERCENT = 18;
/** Unused reports roll over for this long after they are bought. */
export const ROLLOVER_MONTHS = 3;
/** The Trial's reports last 30 days, not three months. */
export const TRIAL_DAYS = 30;

export interface Plan {
  id: string;
  name: string;
  reports: number;
  /** Whole rupees before GST. */
  price: number;
  oneTime?: boolean;
}

export const PLANS: Plan[] = [
  { id: "trial", name: "Trial", reports: 20, price: 9_999, oneTime: true },
  { id: "starter", name: "Starter", reports: 48, price: 24_000 },
  { id: "growth", name: "Growth", reports: 110, price: 52_800 },
  { id: "scale", name: "Scale", reports: 260, price: 119_600 },
  { id: "pro", name: "Pro", reports: 550, price: 242_000 },
];

export const gstOn = (price: number) => Math.round((price * GST_PERCENT) / 100);

/** Calendar months, so 30 November plus three is 28 February. */
export function addMonths(iso: string, months: number): string {
  const date = new Date(iso);
  const dayOfMonth = date.getUTCDate();
  date.setUTCDate(1);
  date.setUTCMonth(date.getUTCMonth() + months);
  const last = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)).getUTCDate();
  date.setUTCDate(Math.min(dayOfMonth, last));
  return date.toISOString();
}

/** When a plan's reports stop being spendable. */
export const planExpiry = (plan: Plan, at: string): string =>
  plan.oneTime ? new Date(Date.parse(at) + TRIAL_DAYS * 86_400_000).toISOString() : addMonths(at, ROLLOVER_MONTHS);

/** What the Company Workspace pages keep beside a workspace: profile facts and
 * the invoice's bill-to block. Optional, so a demo saved earlier still reads. */
export interface WorkspaceExtras {
  branches?: string;
  employeeBand?: string;
  /** The uploaded logo, by its place in the browser's files. */
  logo?: { key: string; type: string };
  billingDetails?: { legal_name: string; address: string; gstin: string; state_code: string };
}

export const blankWorkspace = (companyId: string, createdAt: string): Workspace => ({
  companyId,
  website: "",
  phone: "",
  tagline: "",
  colour: "Navy",
  departments: [],
  createdAt,
  lots: [],
  purchases: [],
  ledger: [],
  documents: [],
});

const northwind = "Northwind Example Pvt Ltd";

/** The workspace of each company that only posts jobs: id, website, departments, days since it joined. */
const MORE_COMPANIES: [string, string, string[], number][] = [
  ["co-kaveri", "kaveri-motors.example", ["Finance", "Maintenance", "Operations", "Safety"], 75],
  ["co-indus", "indus-bank.example", ["Compliance", "Credit", "Retail Banking"], 95],
  ["co-ganga", "ganga-pharma.example", ["Quality", "Regulatory", "Sales"], 50],
  ["co-coral", "coral-retail.example", ["Merchandising", "Stores"], 40],
  ["co-deccan", "deccan-infra.example", ["Projects"], 65],
  ["co-lotus", "lotus-hotels.example", ["Front Office", "Kitchen"], 35],
  ["co-banyan", "banyan-schools.example", ["Academics", "School Leadership"], 55],
];

/** The rest of the Northwind team, so every company role can be tried. */
export const WORKSPACE_PERSONAS: Persona[] = [
  { id: "p-staff-ceo", portal: "company", name: "Gita Sample", role: "CEO", email: "gita.sample@northwind.example", organisation: northwind, about: "Writes what the whole company needs from the people it hires." },
  { id: "p-staff-md", portal: "company", name: "Dev Sample", role: "MD", email: "dev.sample@northwind.example", organisation: northwind, about: "Writes the business view of who the company should hire." },
  { id: "p-chro", portal: "company", name: "Kavya Sample", role: "CHRO", email: "kavya.sample@northwind.example", organisation: northwind, about: "Leads HR, and approves what the company sends them." },
  { id: "p-cxo", portal: "company", name: "Rohan Sample", role: "Chief Technology Officer", email: "rohan.sample@northwind.example", organisation: northwind, about: "Takes part in leadership hiring, and approves what is sent to them." },
  { id: "p-finance-head", portal: "company", name: "Neha Sample", role: "Functional Head", email: "neha.sample@northwind.example", organisation: northwind, about: "Writes what the department needs from the people it hires." },
  { id: "p-recruiter-2", portal: "company", name: "Karthik Sample", role: "Talent Partner", email: "karthik.sample@northwind.example", organisation: northwind, about: "Publishes jobs, keeps candidates informed and records decisions." },
  { id: "p-coordinator", portal: "company", name: "Shreya Sample", role: "HR / TA Coordinator", email: "shreya.sample@northwind.example", organisation: northwind, about: "Arranges interviews and keeps candidates informed." },
  { id: "p-bgv", portal: "company", name: "Tara Sample", role: "BGV / Compliance", email: "tara.sample@northwind.example", organisation: northwind, about: "Handles background verification on the jobs they are added to." },
  // The same person in a second company, so the workspace switcher has somewhere to go.
  { id: "p-owner-bluefinch", portal: "company", name: "Asha Sample", role: "Company Admin", email: "asha.sample@northwind.example", organisation: "Bluefinch Sample Health Ltd", about: "Runs the workspace day to day and manages the team below." },
];

const FRAMEWORKS_APPROVED = [
  "job-backend", "job-data", "job-trainee", "job-head-eng", "job-cfo", "job-qa", "job-ops", "job-devops", "job-accounts", "job-talent",
  "job-finance", "job-accounts-assistant", "job-payroll-executive", "job-recruiter", "job-onboarding",
];

/** Northwind asks for approval of its final decisions; the other companies ask for none. */
export function accessSeed(daysAgo: (days: number) => string): AccessState {
  const seat = (staffId: string, role: string, permissions: Record<string, boolean> = {}, jobId = "job-backend") => ({
    id: jobId === "job-backend" ? `seat-${staffId}` : `seat-${staffId}-${jobId}`, jobId, staffId, role, permissions, at: daysAgo(5), by: "Asha Sample",
  });
  const ask = (
    id: string, jobId: string, applicationId: string | null, workflow: DemoApproval["workflow"], sequence: number,
    approverId: string, requestedBy: string, requestedAt: string, status: DemoApproval["status"], reason: string | null = null,
  ): DemoApproval => ({ id, jobId, applicationId, workflow, sequence, approverId, requestedBy, requestedAt, status, reason });
  return {
    assignments: [
      seat("p-recruiter", "recruiter"),
      seat("p-manager", "hiring_manager", { download_reports: true }),
      // They asked for these jobs' approvals, which only somebody on the job may do.
      seat("p-manager", "hiring_manager", {}, "job-data"),
      seat("p-manager", "hiring_manager", {}, "job-payroll"),
      seat("p-recruiter", "recruiter", {}, "job-frontend"),
      seat("p-staff-ceo", "ceo"),
      // Asked to approve this requisition, which only somebody on the job may do.
      seat("p-staff-ceo", "ceo", {}, "job-frontend"),
      seat("p-coordinator", "coordinator"),
      seat("p-bgv", "bgv_officer"),
      { ...seat("p-manager", "hiring_manager"), id: "seat-onboarding-manager", jobId: "job-onboarding" },
    ],
    approvals: [
      {
        id: "ask-jane", jobId: "job-backend", applicationId: "app-jane-backend", workflow: "hiring_decision", sequence: 1, approverId: "p-owner",
        requestedBy: "Arjun Sample", requestedAt: daysAgo(1), status: "pending", reason: null,
      },
      // Two steps asked together: the HR Head approved, the Company Owner is next.
      ask("ask-data-req-1", "job-data", null, "requisition", 1, "p-hr", "Divya Sample", daysAgo(3), "approved"),
      ask("ask-data-req-2", "job-data", null, "requisition", 2, "p-owner", "Divya Sample", daysAgo(3), "pending"),
      // The Payroll Specialist's skills are not saved yet: they wait for this answer.
      ask("ask-payroll-frame", "job-payroll", null, "framework", 1, "p-hr", "Divya Sample", daysAgo(2), "pending"),
      // Every job already matched, and Onboarding Specialist, had its skills approved first.
      ...FRAMEWORKS_APPROVED.map((id) => ask(`ask-frame-${id}`, id, null, "framework", 1, "p-hr", "Divya Sample", daysAgo(30), "approved")),
      ask("ask-front-req", "job-frontend", null, "requisition", 1, "p-staff-ceo", "Arjun Sample", daysAgo(16), "approved"),
      ask("ask-front-frame", "job-frontend", null, "framework", 1, "p-owner", "Arjun Sample", daysAgo(9), "approved"),
      ask("ask-sam", "job-backend", "app-sam-backend", "hiring_decision", 1, "p-owner", "Arjun Sample", daysAgo(6), "returned",
        "Please add the notes from the second interview before I decide."),
    ],
    policies: {
      "co-northwind": {
        requisition_approval_required: false, framework_approval_required: true, decision_approval_required: true, requester_may_approve: false,
      },
    },
    limits: {
      "co-northwind": {
        recruiter: ["view_bgv_findings"],
        interview_manager: ["view_detailed_analysis"],
        bgv_officer: ["download_bgv_documents"],
      },
    },
  };
}

export function createWorkspaceSeed(daysAgo: (days: number, hours?: number) => string): WorkspaceState {
  const member = (
    id: string,
    name: string,
    role: StaffMember["role"],
    extra: Partial<StaffMember> = {},
  ): StaffMember => ({
    id,
    companyId: "co-northwind",
    name,
    email: `${name.toLowerCase().replace(/ /g, ".")}@northwind.example`,
    phone: "+91 90000 00000",
    role,
    department: null,
    status: "active",
    joined: true,
    pins: {},
    ...extra,
  });
  const northwindExtras: WorkspaceExtras = {
    branches: "Bengaluru, Chennai and Pune",
    employeeBand: "201 to 500",
    billingDetails: {
      legal_name: "Northwind Example Pvt Ltd",
      address: "12 Sample Road, Indiranagar, Bengaluru 560038",
      gstin: "29ABCDE1234F1Z5",
      state_code: "29",
    },
  };
  const bluefinch = { companyId: "co-bluefinch" };
  const saffron = { companyId: "co-saffron" };

  const bought = (planId: string, invoice: string, age: number, used: number): { lot: Lot; purchase: Purchase; row: Ledger } => {
    const plan = PLANS.find((item) => item.id === planId) as Plan;
    const at = daysAgo(age);
    return {
      lot: { id: `lot-${invoice}`, name: `${plan.name} plan`, left: plan.reports - used, at, expiresAt: planExpiry(plan, at) },
      purchase: { id: `buy-${invoice}`, planId, name: plan.name, reports: plan.reports, price: plan.price, gst: gstOn(plan.price), at, invoice },
      row: { id: `led-${invoice}`, at, event: "added", delta: plan.reports, note: `${plan.name} plan` },
    };
  };
  const used = (company: string, kind: Kind, days: number[]): Ledger[] =>
    days.map((age) => ({ id: `led-${company}-${age}`, at: daysAgo(age), event: "used", delta: -1, note: "", kind }));
  const newestFirst = (rows: Ledger[]) => rows.sort((a, b) => b.at.localeCompare(a.at));

  const trial = bought("trial", "DEMO-0001", 25, 16);
  const starter = bought("starter", "DEMO-0002", 40, 0);
  const oldTrial = bought("trial", "DEMO-0003", 100, 20);
  const growth = bought("growth", "DEMO-0004", 20, 4);
  const beforeItLapsed = [96, 92, 87, 81, 76, 70, 64, 57, 49, 41, 33, 25, 16];

  const message = (id: string, author_side: SupportMessage["author_side"], author_name: string, body: string, age: number): SupportMessage => ({
    id,
    author_side,
    author_name,
    body,
    created_at: daysAgo(age),
  });
  const change = (id: string, age: number, target: string, summary: string): AuditEntry => ({
    id,
    companyId: "co-northwind",
    at: daysAgo(age),
    actor: "Asha Sample",
    target,
    summary,
  });

  return {
    staff: [
      member("p-owner", "Asha Sample", "client"),
      member("p-admin", "Vikram Sample", "recruitment_manager"),
      member("p-hr", "Meera Sample", "hr_manager", { mailbox: { email: "meera.sample@northwind.example", provider: "microsoft" } }),
      member("p-recruiter", "Arjun Sample", "recruiter", { mailbox: { email: "arjun.sample@northwind.example", provider: "google" } }),
      member("p-manager", "Divya Sample", "hiring_manager"),
      member("p-interviewer", "Leela Sample", "interview_manager"),
      member("p-staff-ceo", "Gita Sample", "ceo"),
      member("p-staff-md", "Dev Sample", "md"),
      member("p-functional", "Rahul Sample", "functional_head", { department: "Engineering" }),
      member("p-finance-head", "Neha Sample", "functional_head", { department: "Finance" }),
      member("p-chro", "Kavya Sample", "chro"),
      member("p-cxo", "Rohan Sample", "cxo", { roleTitle: "Chief Technology Officer" }),
      member("p-recruiter-2", "Karthik Sample", "recruiter", { roleTitle: "Talent Partner" }),
      member("p-coordinator", "Shreya Sample", "coordinator", { pins: { view_staff: true } }),
      member("p-bgv", "Tara Sample", "bgv_officer"),
      member("staff-nila", "Nila Sample", "recruiter", { status: "invited", joined: false }),
      member("staff-nandita", "Nandita Sample", "interview_manager", { status: "invited", joined: false }),
      member("staff-omkar", "Omkar Sample", "hiring_manager", { status: "disabled" }),
      member("p-owner-bluefinch", "Asha Sample", "recruitment_manager", { ...bluefinch, email: "asha.sample@northwind.example" }),
      member("staff-kiran", "Kiran Sample", "client", { ...bluefinch, email: "kiran.sample@bluefinch.example" }),
      member("staff-tanvi", "Tanvi Sample", "hr_manager", { ...bluefinch, email: "tanvi.sample@bluefinch.example" }),
      member("staff-kavita", "Kavita Sample", "client", { ...saffron, email: "kavita.sample@saffron.example" }),
      member("staff-rajesh", "Rajesh Sample", "recruitment_manager", { ...saffron, email: "rajesh.sample@saffron.example" }),
    ],
    audit: [
      change("aud-nw-6", 1, "Nandita Sample", "Invited as Interviewer."),
      change("aud-nw-5", 2, "Shreya Sample", "Permissions changed. View staff: granted."),
      change("aud-5", 3, "Nila Sample", "Invited as Recruiter."),
      change("aud-nw-4", 9, "Karthik Sample", "Role changed from Recruiter to Talent Partner."),
      change("aud-nw-3", 18, "Neha Sample", "Accepted the invitation."),
      change("aud-nw-2", 19, "Neha Sample", "Invited as Functional Head."),
      change("aud-nw-1", 30, "Rohan Sample", "Invited as Chief Technology Officer."),
      change("aud-4", 12, "Omkar Sample", "Account deactivated."),
      change("aud-3", 14, "Leela Sample", "Now reports to Divya Sample."),
      change("aud-2", 15, "Leela Sample", "Invited as Interviewer."),
      change("aud-1", 40, "Vikram Sample", "Role changed from Recruiter to Company Admin."),
    ],
    workspaces: [
      {
        ...blankWorkspace("co-northwind", daysAgo(90)),
        website: "northwind.example",
        phone: "+91 90000 00000",
        tagline: "Software for people who move things",
        colour: "Teal",
        departments: ["Engineering", "Finance", "People", "Planning"],
        lots: [trial.lot, starter.lot],
        purchases: [starter.purchase, trial.purchase],
        ledger: newestFirst([trial.row, starter.row, ...used("nw", "STEM", [70, 66, 61, 58, 54, 50, 47, 43, 39, 35, 30, 24, 18, 11, 6, 3])]),
        documents: [
          { type: "gstin_certificate", fileName: "sample-gstin.pdf", size: 1_000, at: daysAgo(80), by: "Asha Sample" },
          { type: "signed_agreement", fileName: "sample-agreement.pdf", size: 1_000, at: daysAgo(79), by: "Vikram Sample" },
          { type: "pan_card", fileName: "sample-pan.pdf", size: 1_000, at: daysAgo(78), by: "Meera Sample" },
        ],
        ...northwindExtras,
      },
      {
        ...blankWorkspace("co-bluefinch", daysAgo(110)),
        website: "bluefinch.example",
        departments: ["Customer care", "Sales"],
        lots: [oldTrial.lot],
        purchases: [oldTrial.purchase],
        ledger: newestFirst([
          oldTrial.row,
          ...used("bf", "NON_STEM", beforeItLapsed),
          { id: "led-bf-expired", at: planExpiry(PLANS[0], daysAgo(100)), event: "expired", delta: -7, note: "Trial plan, unused after 30 days" },
        ]),
      },
      {
        ...blankWorkspace("co-saffron", daysAgo(60)),
        website: "saffron.example",
        departments: ["Finance", "People", "Production", "Quality", "Supply Chain", "Technology"],
        lots: [growth.lot],
        purchases: [growth.purchase],
        ledger: newestFirst([growth.row, ...used("sf", "NON_STEM", [14, 10, 2]), ...used("sf", "STEM", [7])]),
        documents: [{ type: "pan_card", fileName: "sample-pan.pdf", size: 1_000, at: daysAgo(58), by: "Kavita Sample" }],
      },
      // The companies of the other industries: jobs on the board, no team to sign in as.
      ...MORE_COMPANIES.map(([companyId, website, departments, age]) => ({ ...blankWorkspace(companyId, daysAgo(age)), website, departments: [...departments] })),
    ],
    leadership: [
      {
        id: "lead-in-ceo",
        companyId: "co-northwind",
        authorId: "p-staff-ceo",
        department: null,
        version: 2,
        savedBy: "Gita Sample",
        at: daysAgo(20),
        usedDraft: false,
        goals: "Every customer sees where a delivery is without calling us.\nGrow into new regions without growing the number of mistakes.",
        requirements: "Explain a decision in writing so someone in another city can act on it.\nShow work that was finished, not only started.",
        ideal: "Take a customer's problem from the first report to a fix that stays fixed.",
        notUsed: [],
      },
      {
        id: "lead-in-eng",
        companyId: "co-northwind",
        authorId: "p-functional",
        department: "Engineering",
        version: 1,
        savedBy: "Rahul Sample",
        at: daysAgo(12),
        usedDraft: true,
        goals: "Payments settle correctly every day as more customers join.",
        requirements: "Review a design with the team before building it.\nMust be a good culture fit.",
        ideal: "Run a payments service on call within the first three months.",
        notUsed: [{ text: "Must be a good culture fit.", reason: "culture_fit" }],
      },
      {
        id: "lead-in-finance",
        companyId: "co-northwind",
        authorId: "p-finance-head",
        department: "Finance",
        version: 1,
        savedBy: "Neha Sample",
        at: daysAgo(28),
        usedDraft: false,
        goals: "Close the books on the same day every month.\nGive every team lead a cost they can act on.",
        requirements: "Explain a number to somebody outside finance.\nRaise a problem before the month ends, not after.",
        ideal: "Take over one monthly process and make it run without reminders.",
        notUsed: [],
      },
      // Nobody heads Planning, so the owner wrote this one on the role's behalf.
      {
        id: "lead-in-planning",
        companyId: "co-northwind",
        authorId: "p-owner",
        department: "Planning",
        version: 2,
        savedBy: "Asha Sample",
        at: daysAgo(0, 3),
        usedDraft: false,
        onBehalf: true,
        goals: "Every depot has the next day's plan before the evening shift.\nForecasts are checked against what happened, every week.",
        requirements: "Explain a plan to the people who run it.\nSay when the data is not good enough to decide on.",
        ideal: "Own the plan for one region within three months.",
        notUsed: [],
      },
    ],
    supportThreads: [
      {
        id: "sup-1",
        companyId: "co-northwind",
        subject: "Changing our hiring mailbox",
        status: "awaiting_customer",
        createdAt: daysAgo(6),
        assignedTo: "Priya Sample",
        messages: [
          message("sm-1", "customer", "Vikram Sample", "Where do we change the address candidates see?", 6),
          message("sm-2", "staff", "Priya Sample", "Open Settings, then Your mailbox. Each person connects their own there.", 5),
        ],
      },
      {
        id: "sup-nw-1",
        companyId: "co-northwind",
        subject: "Adding a second Hiring Manager to one job",
        status: "open",
        createdAt: daysAgo(1, 3),
        assignedTo: null,
        messages: [
          message("sm-nw-1", "customer", "Meera Sample", "Can two Hiring Managers read the same analysis on the Data Analyst job, or only one?", 1),
        ],
      },
      {
        id: "sup-nw-2",
        companyId: "co-northwind",
        subject: "GSTIN on our invoices",
        status: "resolved",
        createdAt: daysAgo(35),
        assignedTo: "Priya Sample",
        messages: [
          message("sm-nw-2", "customer", "Asha Sample", "Our first invoice was issued without our GSTIN. Can it be added?", 35),
          message("sm-nw-3", "staff", "Priya Sample", "Add it under Billing, then Billing details. Every invoice after that carries it, and we reissued the first one for you.", 34),
          message("sm-nw-4", "customer", "Asha Sample", "Done, thank you. The new copy is correct.", 33),
        ],
      },
      {
        id: "sup-2",
        companyId: "co-bluefinch",
        subject: "Invitations have stopped",
        status: "open",
        createdAt: daysAgo(1),
        assignedTo: null,
        messages: [message("sm-3", "customer", "Tanvi Sample", "We cannot invite anyone to an assessment since last week. What do we need to do?", 1)],
      },
      {
        id: "sup-3",
        companyId: "co-saffron",
        subject: "Where are our invoices?",
        status: "resolved",
        createdAt: daysAgo(15),
        assignedTo: "Priya Sample",
        messages: [
          message("sm-4", "customer", "Kavita Sample", "Our accounts team needs the invoice for the Growth plan.", 15),
          message("sm-5", "staff", "Priya Sample", "It is on the Billing page, under Purchases and invoices.", 14),
        ],
      },
    ],
  };
}
