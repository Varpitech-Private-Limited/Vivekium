// Sample staff, plans, purchases and support for the company and provider
// portals. Spread into `createSeed()`, so nothing here may import `store.ts`.
import type { SupportMessage } from "@/lib/types";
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

export const blankWorkspace = (companyId: string, createdAt: string): Workspace => ({
  companyId,
  website: "",
  phone: "",
  tagline: "",
  colour: "Navy",
  departments: [],
  notes: "",
  archivedAt: null,
  createdAt,
  lots: [],
  purchases: [],
  ledger: [],
  documents: [],
  mailbox: null,
});

const northwind = "Northwind Example Pvt Ltd";

/** Two leaders who are staff, so every company role can be tried. */
export const WORKSPACE_PERSONAS: Persona[] = [
  { id: "p-staff-ceo", portal: "company", name: "Gita Sample", role: "CEO", email: "gita.sample@northwind.example", organisation: northwind, about: "Writes what the whole company needs from the people it hires." },
  { id: "p-staff-md", portal: "company", name: "Dev Sample", role: "MD", email: "dev.sample@northwind.example", organisation: northwind, about: "Writes the business view of who the company should hire." },
];

export function createWorkspaceSeed(daysAgo: (days: number, hours?: number) => string): WorkspaceState {
  const member = (
    id: string,
    name: string,
    role: StaffMember["role"],
    reportsTo: string | null,
    extra: Partial<StaffMember> = {},
  ): StaffMember => ({
    id,
    companyId: "co-northwind",
    name,
    email: `${name.toLowerCase().replace(/ /g, ".")}@northwind.example`,
    phone: "+91 90000 00000",
    role,
    department: null,
    reportsTo,
    status: "active",
    joined: true,
    pins: {},
    ...extra,
  });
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
    team: true,
    at: daysAgo(age),
    actor: "Asha Sample",
    target,
    summary,
  });

  return {
    staff: [
      member("p-owner", "Asha Sample", "client", null),
      member("p-admin", "Vikram Sample", "recruitment_manager", "p-owner"),
      member("p-hr", "Meera Sample", "hr_manager", "p-owner"),
      member("p-recruiter", "Arjun Sample", "recruiter", "p-hr"),
      member("p-manager", "Divya Sample", "hiring_manager", "p-hr"),
      member("p-interviewer", "Leela Sample", "interview_manager", "p-manager"),
      member("p-staff-ceo", "Gita Sample", "ceo", "p-owner"),
      member("p-staff-md", "Dev Sample", "md", "p-owner"),
      member("p-functional", "Rahul Sample", "functional_head", "p-owner", { department: "Engineering" }),
      member("staff-nila", "Nila Sample", "recruiter", null, { status: "invited", joined: false }),
      member("staff-omkar", "Omkar Sample", "hiring_manager", "p-hr", { status: "disabled" }),
      member("staff-kiran", "Kiran Sample", "client", null, { ...bluefinch, email: "kiran.sample@bluefinch.example" }),
      member("staff-tanvi", "Tanvi Sample", "hr_manager", "staff-kiran", { ...bluefinch, email: "tanvi.sample@bluefinch.example" }),
      member("staff-farah", "Farah Sample", "client", null, { ...saffron, email: "farah.sample@saffron.example" }),
      member("staff-imran", "Imran Sample", "recruitment_manager", "staff-farah", { ...saffron, email: "imran.sample@saffron.example" }),
    ],
    audit: [
      change("aud-5", 3, "Nila Sample", "Invited as Recruiter."),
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
        ],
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
        departments: ["Finance", "People", "Technology"],
        lots: [growth.lot],
        purchases: [growth.purchase],
        ledger: newestFirst([growth.row, ...used("sf", "NON_STEM", [14, 10, 2]), ...used("sf", "STEM", [7])]),
        documents: [{ type: "pan_card", fileName: "sample-pan.pdf", size: 1_000, at: daysAgo(58), by: "Farah Sample" }],
      },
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
          message("sm-2", "staff", "Priya Sample", "Open Settings, then Company email. Your Company Owner can connect the address there.", 5),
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
          message("sm-4", "customer", "Farah Sample", "Our accounts team needs the invoice for the Growth plan.", 15),
          message("sm-5", "staff", "Priya Sample", "It is on the Billing page, under Purchases and invoices.", 14),
        ],
      },
    ],
    bdTeam: [
      { id: "p-bd", name: "Ishaan Sample", email: "ishaan.sample@example.com", phone: "+91 90000 00000", status: "active", signedIn: true, at: daysAgo(90) },
      { id: "bd-ritu", name: "Ritu Sample", email: "ritu.sample@example.com", phone: "", status: "invited", signedIn: false, at: daysAgo(4) },
    ],
    classifications: [
      { jobId: "job-data", kind: "STEM", confidence: "Tentative", signals: ["SQL", "Numerate degree", "Clear writing"], overridden: false, at: daysAgo(12) },
      { jobId: "job-support", kind: "NON_STEM", confidence: "Tentative", signals: ["Hospital systems", "Coaching"], overridden: false, at: daysAgo(15) },
      { jobId: "job-platform", kind: "STEM", confidence: "Tentative", signals: ["AWS", "Documentation"], overridden: false, at: daysAgo(20) },
    ],
  };
}
