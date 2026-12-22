// What the Intelligence Dashboard starts with: HR's configuration, recorded
// expenses and the requisition behind each sample job, plus the invented
// hiring history the measures are counted from. Data only: `intelligence.ts`
// does the counting, and the store loads after this seed.
import type { ConfigurationItem, Expense } from "@/lib/intelligence-forms";
import type { DemoState } from "./types";

export const DAY = 86_400_000;
export const HOUR = 3_600_000;
/** A calendar day in the reporting timezone (Asia/Kolkata, UTC+5:30). */
export const dayOf = (ms: number): string => new Date(ms + 5.5 * HOUR).toISOString().slice(0, 10);

/** An HR Configuration entry, with the values it was stated with. */
export interface StoredItem extends ConfigurationItem {
  company_id: string;
  scope_key: string;
  values: Record<string, unknown>;
}

/** A recruitment expense, as the listing returns it. */
export interface StoredExpense extends Expense {
  company_id: string;
  category: string;
  amount: number;
  currency: string;
  job_id: string | null;
  link_id: string | null;
  channel: string | null;
  allocation_method: string | null;
  created_at: string;
}

/** The requisition facts HR stated for a job, and what approval recorded. */
export interface StoredRequisition {
  facts: Record<string, unknown>;
  approved_at: string | null;
  approval_source: "approval_workflow" | "hr_entered" | "publication" | null;
  approval_required: boolean;
  /** Approved before Vivekium recorded approvals: HR types the date in. */
  legacy: boolean;
  original_positions: number | null;
  /** When sourcing began: publication or the first application. */
  sourcing_at: string | null;
}

export interface StoredChange {
  field: string;
  field_label: string;
  change_type: "material" | "wording" | "other";
  from: string | null;
  to: string | null;
  reason: string | null;
  changed_by_name: string | null;
  changed_at: string;
}

export interface StoredOffer {
  sent_at: string | null;
  accepted_on: string | null;
  declined_on: string | null;
  withdrawn_on: string | null;
  joined_on: string | null;
  reason: string | null;
}

export interface IntelligenceStore {
  items: StoredItem[];
  expenses: StoredExpense[];
  /** The moment the sample history is counted back from. */
  anchor: string;
  requisitions: Record<string, StoredRequisition>;
  changes: Record<string, StoredChange[]>;
  /** A position HR cancelled or closed, by slot id. */
  slotEnds: Record<string, { status: "cancelled" | "closed"; reason: string; at: string }>;
  offers: Record<string, StoredOffer>;
  outcomes: Record<string, { exited_on: string | null; observed_on: string; source: string }>;
}

/* The invented history behind each sample job ------------------------------ */

export interface HistoryProfile {
  applications: number;
  /** The share of reviewed applications that are shortlisted. */
  shortlist: number;
  /** Applications, by position in the list, that go all the way to joining. */
  joiners: number[];
  /** A joiner whose acceptance date was never recorded. */
  noAcceptance?: number;
  /** A joiner who left within 90 days. */
  exits?: number;
  channels: string[];
  recruiter: string;
  manager: string;
  interviewer: string;
  approver: string;
}

export const PROFILES: Record<string, HistoryProfile> = {
  "job-backend": {
    applications: 46, shortlist: 0.42, joiners: [1, 4, 9], noAcceptance: 9, exits: 1,
    channels: ["careers_board", "careers_board", "apply_link", "referral", "agency", "databank"],
    recruiter: "Arjun Sample", manager: "Divya Sample", interviewer: "Leela Sample", approver: "Meera Sample",
  },
  "job-frontend": {
    applications: 34, shortlist: 0.38, joiners: [2],
    channels: ["careers_board", "databank", "recruiter_sourced", "apply_link"],
    recruiter: "Kabir Sample", manager: "Divya Sample", interviewer: "Leela Sample", approver: "Gita Sample",
  },
  "job-data": {
    applications: 27, shortlist: 0.45, joiners: [3],
    channels: ["careers_board", "apply_link", "referral"],
    recruiter: "Arjun Sample", manager: "Rahul Sample", interviewer: "Leela Sample", approver: "Asha Sample",
  },
  "job-qa": {
    applications: 14, shortlist: 0.4, joiners: [],
    channels: ["careers_board", "apply_link", "databank"],
    recruiter: "Kabir Sample", manager: "Divya Sample", interviewer: "Leela Sample", approver: "Meera Sample",
  },
  "job-ops": {
    applications: 21, shortlist: 0.45, joiners: [],
    channels: ["careers_board", "referral", "recruiter_sourced"],
    recruiter: "Arjun Sample", manager: "Rahul Sample", interviewer: "Rahul Sample", approver: "Meera Sample",
  },
  "job-devops": {
    applications: 31, shortlist: 0.4, joiners: [1],
    channels: ["careers_board", "databank", "agency", "referral"],
    recruiter: "Kabir Sample", manager: "Rohan Sample", interviewer: "Leela Sample", approver: "Gita Sample",
  },
  "job-accounts": {
    applications: 17, shortlist: 0.5, joiners: [2],
    channels: ["careers_board", "apply_link"],
    recruiter: "Arjun Sample", manager: "Neha Sample", interviewer: "Neha Sample", approver: "Meera Sample",
  },
  "job-talent": {
    applications: 24, shortlist: 0.45, joiners: [1],
    channels: ["careers_board", "referral", "recruiter_sourced"],
    recruiter: "Kabir Sample", manager: "Meera Sample", interviewer: "Kavya Sample", approver: "Asha Sample",
  },
  "job-sales": {
    applications: 22, shortlist: 0.4, joiners: [2],
    channels: ["careers_board", "agency", "referral"],
    recruiter: "Asha Sample", manager: "Asha Sample", interviewer: "Asha Sample", approver: "Asha Sample",
  },
  "job-support": {
    applications: 18, shortlist: 0.5, joiners: [],
    channels: ["careers_board", "apply_link"],
    recruiter: "Asha Sample", manager: "Asha Sample", interviewer: "Asha Sample", approver: "Asha Sample",
  },
  "job-finance": {
    applications: 15, shortlist: 0.35, joiners: [1],
    channels: ["careers_board", "agency"],
    recruiter: "Farah Sample", manager: "Farah Sample", interviewer: "Farah Sample", approver: "Farah Sample",
  },
  "job-people": {
    applications: 12, shortlist: 0.45, joiners: [],
    channels: ["careers_board", "referral"],
    recruiter: "Farah Sample", manager: "Farah Sample", interviewer: "Farah Sample", approver: "Farah Sample",
  },
  "job-platform": {
    applications: 20, shortlist: 0.4, joiners: [2],
    channels: ["careers_board", "databank"],
    recruiter: "Farah Sample", manager: "Farah Sample", interviewer: "Farah Sample", approver: "Farah Sample",
  },
};

const FIRST = [
  "Aarav", "Anika", "Bhavna", "Chetan", "Deepa", "Eshan", "Farida", "Gaurav", "Hema", "Imran", "Jaya", "Karan",
  "Lata", "Manish", "Nandini", "Omkar", "Pallavi", "Qasim", "Ritu", "Suresh", "Tanvi", "Uday", "Vani", "Waseem",
  "Yamini", "Zubin", "Alok", "Bina", "Chirag", "Diya", "Ekta", "Firoz", "Gauri", "Harish", "Ira", "Jatin",
  "Kiran", "Lakshmi", "Mohan", "Nisha", "Om", "Pooja", "Ravi", "Sneha", "Tarun", "Usha", "Varun", "Zara",
];
const LAST = ["Example", "Sample", "Placeholder"];

const OVERALL = ["Highly Matching", "Matching", "Matching", "Partly Matching", "Partly Matching", "Not Matching"];
const WORDS = ["Very High", "High", "High", "Medium", "Medium", "Low"];
const PARAMETERS = ["Job-based requirements", "Functional alignment", "Business match", "Performance outcomes"];

export interface SampleApp {
  id: string;
  name: string;
  channel: string;
  created: number;
  firstReview: number | null;
  shortlisted: number | null;
  interviewed: number | null;
  lastInterviewed: number | null;
  decision: number | null;
  selected: number | null;
  offerRequested: number | null;
  offerApproved: number | null;
  sent: number | null;
  accepted: string | null;
  declined: string | null;
  joined: string | null;
  exited: string | null;
  rejected: number | null;
  phrase: string | null;
  params: [string, string][];
  joinWord: string | null;
  stayWord: string | null;
}

/** A small seeded generator, so the same job always has the same history. */
function generator(text: string): () => number {
  let seed = [...text].reduce((hash, char) => Math.imul(hash ^ char.charCodeAt(0), 16777619) >>> 0, 2166136261);
  return () => {
    seed = (seed + 0x6d2b79f5) >>> 0;
    let t = seed;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The earlier applications of one sample job, oldest first. Nothing happens after `anchor`. */
export function sampleHistory(jobId: string, approvedAt: number, anchor: number): SampleApp[] {
  const profile = PROFILES[jobId];
  if (!profile) return [];
  const rand = generator(jobId);
  const pick = <T,>(list: T[]) => list[Math.floor(rand() * list.length)];
  const span = Math.max(anchor - approvedAt - 6 * DAY, DAY);
  const apps: SampleApp[] = [];
  for (let index = 0; index < profile.applications; index += 1) {
    const forced = profile.joiners.includes(index);
    // The joiners applied early, so their whole path fits before today.
    const created = approvedAt + 2 * DAY + (forced ? 0.08 * span * (index / Math.max(...profile.joiners, 1)) : span * (index / profile.applications)) + rand() * 0.6 * DAY;
    const by = (start: number | null, chance: boolean, gap: number): number | null => (start !== null && chance && start + gap <= anchor ? start + gap : null);
    const firstReview = by(created, forced || rand() < 0.9, (3 + rand() * 50) * HOUR);
    const shortlisted = by(firstReview, forced || rand() < profile.shortlist, (0.5 + rand() * 4) * DAY);
    const interviewed = by(shortlisted, forced || rand() < 0.72, (2 + rand() * 6) * DAY);
    const lastInterviewed = interviewed === null ? null : by(interviewed, true, rand() < 0.5 ? (1 + rand() * 3) * DAY : 0);
    const decision = by(lastInterviewed, forced || rand() < 0.85, (5 + rand() * 60) * HOUR);
    const selected = by(decision, forced || rand() < 0.45, 0);
    const offerRequested = by(selected, forced || rand() < 0.85, (2 + rand() * 18) * HOUR);
    const offerApproved = by(offerRequested, true, (3 + rand() * 40) * HOUR);
    const sent = by(offerApproved, true, (2 + rand() * 26) * HOUR);
    const acceptedAt = by(sent, forced || rand() < 0.78, (1 + rand() * 4) * DAY);
    const declinedAt = sent !== null && acceptedAt === null ? by(sent, true, (2 + rand() * 4) * DAY) : null;
    const joinedAt = forced ? by(acceptedAt, true, (14 + rand() * 12) * DAY) : null;
    const last = [created, firstReview, shortlisted, interviewed, decision].filter((value): value is number => value !== null).pop()!;
    const stopped = selected === null && last + 9 * DAY <= anchor;
    const analysed = shortlisted !== null || rand() < 0.45;
    const exited = index === profile.exits && joinedAt !== null && joinedAt + 41 * DAY <= anchor ? dayOf(joinedAt + 41 * DAY) : null;
    apps.push({
      id: `${jobId}-history-${index + 1}`,
      name: `${FIRST[(index * 7 + jobId.length) % FIRST.length]} ${LAST[index % LAST.length]}`,
      channel: forced ? profile.channels[0] : pick(profile.channels),
      created,
      firstReview,
      shortlisted,
      interviewed,
      lastInterviewed,
      decision,
      selected,
      offerRequested,
      offerApproved,
      sent,
      accepted: acceptedAt === null || index === profile.noAcceptance ? null : dayOf(acceptedAt),
      declined: declinedAt === null ? null : dayOf(declinedAt),
      joined: joinedAt === null ? null : dayOf(joinedAt),
      exited,
      rejected: stopped ? Math.min(last + (1 + rand() * 3) * DAY, anchor) : null,
      phrase: analysed ? (forced ? OVERALL[1 + Math.floor(rand() * 2)] : pick(OVERALL)) : null,
      params: analysed ? PARAMETERS.map((label) => [label, pick(WORDS)]) : [],
      joinWord: analysed ? (forced ? pick(WORDS.slice(0, 3)) : pick(WORDS)) : null,
      stayWord: analysed ? pick(WORDS) : null,
    });
  }
  return apps;
}

/* The starting store ------------------------------------------------------- */

const NORTHWIND = "co-northwind";

export function seedIntelligence(now: Date = new Date()): IntelligenceStore {
  const at = now.getTime();
  const ago = (days: number, hours = 0) => new Date(at - days * DAY - hours * HOUR).toISOString();
  const day = (days: number) => dayOf(at - days * DAY);
  const ahead = (days: number) => dayOf(at + days * DAY);
  const fy = Number(day(0).slice(0, 4)) - (Number(day(0).slice(5, 7)) < 4 ? 1 : 0);

  let serial = 0;
  const item = (company_id: string, kind: string, summary: string, values: Record<string, unknown>, from: string, to: string | null, scope = "", by = "Meera Sample"): StoredItem => ({
    id: `cfg-${(serial += 1)}`,
    company_id,
    kind,
    scope_key: scope,
    values,
    summary,
    effective_from: from,
    effective_to: to,
    status: from > day(0) ? "scheduled" : to && to < day(0) ? "ended" : "current",
    created_by_name: by,
    created_at: ago(200 - serial),
  });
  const inr = (amount: number) => `INR ${amount.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const start = `${fy}-04-01`;
  const end = `${fy + 1}-03-31`;
  const items: StoredItem[] = [
    item(NORTHWIND, "reporting_conventions", "INR, Financial year starts in month: 4, Calendar days, Excluding recoverable tax, Asia/Kolkata",
      { currency: "INR", financial_year_start: 4, day_basis: "calendar", tax_basis: "exclusive", timezone: "Asia/Kolkata" }, `${fy - 1}-04-01`, null),
    item(NORTHWIND, "recruitment_team_cost", `Talent acquisition team, ${inr(420000)}, Per month`,
      { team: "Talent acquisition team", amount: 420000, basis: "monthly", currency: "INR" }, start, null, "talent acquisition team"),
    item(NORTHWIND, "recruitment_team_cost", `Talent acquisition team, ${inr(380000)}, Per month`,
      { team: "Talent acquisition team", amount: 380000, basis: "monthly", currency: "INR" }, `${fy - 1}-04-01`, `${fy}-03-31`, "talent acquisition team"),
    item(NORTHWIND, "recruitment_time_allocation", "Talent acquisition team, 70%",
      { team: "Talent acquisition team", percent: 70 }, start, null, "talent acquisition team"),
    item(NORTHWIND, "shared_cost_allocation", "Requisition count", { allocation_method: "requisition_count" }, start, null),
    item(NORTHWIND, "job_portal_subscription", `Sample Jobs Portal, ${inr(180000)}, Requisition count, Vivekium job board`,
      { name: "Sample Jobs Portal", amount: 180000, allocation_method: "requisition_count", channel: "careers_board", currency: "INR" }, start, end, "sample jobs portal"),
    item(NORTHWIND, "common_advertising", `Engineering hiring week, ${inr(60000)}, Requisition count`,
      { name: "Engineering hiring week", amount: 60000, allocation_method: "requisition_count", currency: "INR" }, day(70), day(40), "engineering hiring week"),
    item(NORTHWIND, "assessment_charge", `Per assessment, ${inr(650)}`, { basis: "each", amount: 650, currency: "INR" }, start, null),
    item(NORTHWIND, "assessment_charge", `Per assessment, ${inr(500)}`, { basis: "each", amount: 500, currency: "INR" }, `${fy - 1}-04-01`, `${fy}-03-31`),
    item(NORTHWIND, "bgv_charge", `Per check, ${inr(1200)}`, { basis: "each", amount: 1200, currency: "INR" }, start, null),
    item(NORTHWIND, "referral_policy", `A fixed amount, ${inr(25000)}, Employees who refer a person who completes 90 days, paid with the next salary`,
      { payout_basis: "fixed", amount: 25000, trigger: "Employees who refer a person who completes 90 days, paid with the next salary", currency: "INR" }, start, null),
    item(NORTHWIND, "agency_fee_rule", "Sample Talent Partners, A percentage of salary, 8.33%, First year fixed pay, Plus GST, 30 days after joining",
      { agency: "Sample Talent Partners", fee_basis: "percent", percent: 8.33, salary_basis: "First year fixed pay", tax_treatment: "Plus GST", payment_trigger: "30 days after joining" }, start, null, "sample talent partners"),
    item(NORTHWIND, "time_target", "Junior, Days to fill: 45", { level: "Junior", days: 45 }, start, null, "junior | "),
    item(NORTHWIND, "time_target", "Managerial, Days to fill: 60", { level: "Managerial", days: 60 }, start, null, "managerial | "),
    ...([["profile_review", "Profile review", 48], ["assessment_review", "V-HINT Analysis review", 48], ["interview_scheduling", "Interview scheduling", 72], ["interview_feedback", "Interview feedback", 24], ["selection_decision", "Selection decision", 48]] as const).map(
      ([action_type, label, hours]) => item(NORTHWIND, "action_sla", `${label}, Hours allowed: ${hours}`, { action_type, hours }, start, null, action_type),
    ),
    item(NORTHWIND, "outcome_window", "90, 180", { days: "90, 180" }, start, null),
    item(NORTHWIND, "prediction_rule", "Likely to join, Very High, High", { prediction: "joining", positive_words: ["Very High", "High"] }, start, null, "joining"),
    item(NORTHWIND, "prediction_rule", "Likely to stay, Very High, High", { prediction: "stay", positive_words: ["Very High", "High"] }, start, null, "stay"),
    item(NORTHWIND, "metric_target", "Offer acceptance rate, Target: 85, Hiring plan for the year", { metric_id: "offer_acceptance_rate", value: 85, source: "Hiring plan for the year" }, start, null, "offer_acceptance_rate"),
    item(NORTHWIND, "metric_target", "Time to shortlist, Target: 4, Talent acquisition team agreement", { metric_id: "time_to_shortlist", value: 4, source: "Talent acquisition team agreement" }, start, null, "time_to_shortlist"),
    // The other sample companies have only begun: their dashboards ask for more.
    item("co-bluefinch", "assessment_charge", `Per assessment, ${inr(700)}`, { basis: "each", amount: 700, currency: "INR" }, start, null, "", "Asha Sample"),
    item("co-saffron", "action_sla", "Profile review, Hours allowed: 72", { action_type: "profile_review", hours: 72 }, start, null, "profile_review", "Farah Sample"),
  ];

  let count = 0;
  const expense = (
    kind: string, category: string, amount: number, spent: number, job_id: string | null, extra: Partial<StoredExpense> = {},
  ): StoredExpense => ({
    id: `exp-${(count += 1)}`,
    company_id: NORTHWIND,
    kind,
    kind_label: { planned: "Planned", approved: "Approved budget", committed: "Committed", actual: "Actual" }[kind]!,
    category,
    category_label: {
      agency_fee: "Agency fee", job_portal: "Job portal for this job", advertising: "Advertising for this job", assessment: "Assessments",
      bgv: "Background verification", referral: "Referral payout", other: "Other recruitment expense",
    }[category]!,
    amount,
    currency: "INR",
    amount_display: inr(amount),
    spent_on: day(spent),
    job_id,
    job_title: job_id ? { "job-backend": "Senior Backend Engineer", "job-frontend": "Frontend Engineer", "job-data": "Data Analyst", "job-devops": "Site Reliability Engineer", "job-ops": "Operations Planner" }[job_id] ?? null : null,
    link_id: null,
    channel: null,
    allocation_method: null,
    vendor: null,
    description: null,
    evidence_reference: null,
    created_by_name: "Meera Sample",
    created_at: ago(spent),
    voided_at: null,
    void_reason: null,
    ...extra,
  });
  const expenses: StoredExpense[] = [
    expense("approved", "other", 450000, 74, "job-backend", { description: "Recruitment budget for four engineers" }),
    expense("approved", "other", 240000, 57, "job-frontend", { description: "Recruitment budget for three engineers" }),
    expense("approved", "other", 150000, 39, "job-data", { description: "Recruitment budget for two analysts" }),
    expense("approved", "other", 200000, 86, "job-devops", { description: "Recruitment budget for two reliability engineers" }),
    expense("approved", "other", 80000, 35, "job-ops", { description: "Recruitment budget for one planner" }),
    expense("actual", "job_portal", 18000, 80, "job-devops", { vendor: "Sample Jobs Portal", channel: "careers_board", evidence_reference: "INV-SJP-0093" }),
    expense("committed", "agency_fee", 150000, 70, "job-devops", { vendor: "Sample Talent Partners", channel: "agency", description: "Agency search, fee due on joining" }),
    expense("planned", "agency_fee", 180000, 73, "job-backend", { vendor: "Sample Talent Partners", channel: "agency", description: "Agency search for the senior seat" }),
    expense("committed", "job_portal", 30000, 50, "job-frontend", { vendor: "Sample Jobs Portal", channel: "careers_board", description: "Featured listing, three months" }),
    expense("actual", "advertising", 42000, 66, "job-backend", { vendor: "Sample Media Co", evidence_reference: "INV-SM-2041", description: "Sponsored posts for the backend role" }),
    expense("actual", "job_portal", 26500, 48, "job-frontend", { vendor: "Sample Jobs Portal", channel: "careers_board", evidence_reference: "INV-SJP-0118" }),
    expense("actual", "referral", 25000, 18, "job-backend", { channel: "referral", link_id: "job-backend-history-5", evidence_reference: "PAY-REF-0007", description: "Referral payout after 90 days" }),
    expense("actual", "advertising", 15500, 30, "job-data", { vendor: "Sample Media Co", evidence_reference: "INV-SM-2077" }),
    expense("actual", "other", 18000, 35, null, { allocation_method: "requisition_count", vendor: "Sample Events Ltd", evidence_reference: "INV-SE-0311", description: "Stall at a campus career fair" }),
    expense("actual", "advertising", 42000, 64, "job-backend", {
      vendor: "Sample Media Co", evidence_reference: "INV-SM-2041", description: "Entered twice by mistake",
      voided_at: ago(63), void_reason: "The same invoice was already recorded.",
    }),
  ];

  const requisition = (facts: Record<string, unknown>, approvedDaysAgo: number | null, extra: Partial<StoredRequisition> = {}): StoredRequisition => ({
    facts: {
      business_unit: null, role_family: null, positions: null, priority: null, approval_date: null, target_joining_date: null,
      target_days_to_fill: null, demand_type: null, replacement_reference: null, planned_channels: [], agency_involved: null,
      agency_fee_terms: null, advertising_allocation: null, assessment_cost: null, bgv_cost: null, referral_incentive: null,
      other_expense_amount: null, other_expense_note: null, ...facts,
    },
    approved_at: approvedDaysAgo === null ? null : ago(approvedDaysAgo),
    approval_source: approvedDaysAgo === null ? null : "approval_workflow",
    approval_required: true,
    legacy: false,
    original_positions: (facts.positions as number | undefined) ?? null,
    sourcing_at: approvedDaysAgo === null ? null : ago(approvedDaysAgo - 1),
    ...extra,
  });
  const requisitions: Record<string, StoredRequisition> = {
    "job-backend": requisition({
      business_unit: "Platform", role_family: "Software engineering", positions: 4, priority: "High", demand_type: "new",
      target_joining_date: ahead(30), target_days_to_fill: 60, planned_channels: ["careers_board", "apply_link", "agency", "referral"],
      agency_involved: true, agency_fee_terms: "8.33% of first year fixed pay, paid 30 days after joining", advertising_allocation: 50000,
    }, 76, { original_positions: 3 }),
    "job-frontend": requisition({
      business_unit: "Platform", role_family: "Software engineering", positions: 2, priority: "Medium", demand_type: "new",
      target_days_to_fill: 45, planned_channels: ["careers_board", "databank", "recruiter_sourced"], agency_involved: false, advertising_allocation: 30000,
    }, 58, { original_positions: 3 }),
    "job-data": requisition({
      business_unit: "Operations", positions: 2, priority: "Critical", demand_type: "replacement", replacement_reference: "The analyst who moved to Planning in October",
      planned_channels: ["careers_board", "referral"], agency_involved: false,
    }, 41, { approval_source: "hr_entered", legacy: true, sourcing_at: ago(44), original_positions: 1 }),
    "job-qa": requisition({
      business_unit: "Platform", role_family: "Quality engineering", positions: 2, priority: "Medium", demand_type: "new", target_days_to_fill: 45,
      planned_channels: ["careers_board", "apply_link", "databank"], agency_involved: false,
    }, 20),
    "job-ops": requisition({
      business_unit: "Operations", role_family: "Planning", positions: 1, priority: "High", demand_type: "replacement",
      replacement_reference: "Planner who moved to the Pune depot", target_days_to_fill: 40, planned_channels: ["careers_board", "referral"], agency_involved: false,
    }, 36),
    "job-devops": requisition({
      business_unit: "Platform", role_family: "Software engineering", positions: 2, priority: "Critical", demand_type: "new", target_days_to_fill: 60,
      planned_channels: ["careers_board", "databank", "agency"], agency_involved: true, agency_fee_terms: "Fixed fee, paid after joining",
    }, 88),
    "job-accounts": requisition({
      business_unit: "Corporate", role_family: "Finance", positions: 1, priority: "Medium", demand_type: "replacement",
      replacement_reference: "Accounts executive who left in August", target_days_to_fill: 45, planned_channels: ["careers_board", "apply_link"], agency_involved: false,
    }, 62),
    "job-talent": requisition({
      business_unit: "Corporate", role_family: "Human resources", positions: 1, priority: "High", demand_type: "new", target_days_to_fill: 50,
      planned_channels: ["careers_board", "referral"], agency_involved: false,
    }, 92, { approval_source: "approval_workflow", sourcing_at: ago(94) }),
    "job-payroll": requisition({ business_unit: "Corporate", role_family: "Finance", positions: 1, priority: "Low", demand_type: "new" }, null),
    "job-fleet": requisition({ business_unit: "Platform", positions: 2, priority: "High", demand_type: "new" }, null),
    "job-sales": requisition({ business_unit: "Hospital sales", role_family: "Sales", positions: 2, priority: "High", demand_type: "new", target_days_to_fill: 60, planned_channels: ["careers_board", "agency"] }, 52, { approval_required: false, approval_source: "publication" }),
    "job-support": requisition({ business_unit: "Customer care", positions: 1, priority: "Medium", demand_type: "replacement", replacement_reference: "Support lead who left in September" }, 33, { approval_required: false, approval_source: "publication" }),
    "job-finance": requisition({ role_family: "Finance", positions: 1, priority: "Critical", demand_type: "new", target_days_to_fill: 75 }, 47, { approval_required: false, approval_source: "publication" }),
    "job-people": requisition({ role_family: "Human resources", positions: 1, priority: "Medium", demand_type: "new" }, 26, { approval_required: false, approval_source: "publication" }),
    "job-platform": requisition({ role_family: "Software engineering", positions: 2, priority: "High", demand_type: "new", target_days_to_fill: 50 }, 44, { approval_required: false, approval_source: "publication" }),
  };

  const change = (field: string, field_label: string, change_type: StoredChange["change_type"], from: string, to: string, reason: string | null, daysAgo: number, by: string): StoredChange => ({
    field, field_label, change_type, from, to, reason, changed_by_name: by, changed_at: ago(daysAgo),
  });
  const changes: Record<string, StoredChange[]> = {
    "job-backend": [
      change("priority", "Hiring priority", "other", "Medium", "High", "The payments launch moved forward a month.", 30, "Meera Sample"),
      change("positions", "Approved positions", "material", "3", "4", "A fourth engineer for the new region was approved.", 52, "Meera Sample"),
    ],
    "job-frontend": [
      change("positions", "Approved positions", "material", "3", "2", "The design system work moved to next quarter.", 21, "Meera Sample"),
      change("location", "Job location", "material", "Bengaluru", "India", null, 40, "Arjun Sample"),
    ],
    "job-data": [
      change("positions", "Approved positions", "material", "1", "2", "Planning asked for a second analyst for the new depots.", 25, "Meera Sample"),
      change("priority", "Hiring priority", "other", "High", "Critical", "Morning planning reports are falling behind.", 12, "Meera Sample"),
    ],
    "job-devops": [change("compensation", "Compensation range", "material", "2400000 to 3200000", "2600000 to 3600000", null, 70, "Arjun Sample")],
  };

  return {
    items,
    expenses,
    anchor: now.toISOString(),
    requisitions,
    changes,
    slotEnds: {
      "job-frontend-slot-3": { status: "cancelled", reason: "The design system work moved to next quarter.", at: ago(21) },
    },
    offers: {},
    outcomes: {},
  };
}

/** Old visitors kept an earlier, smaller store; this tells the two apart. */
export const isCurrentStore = (value: DemoState["intelligence"]): value is IntelligenceStore =>
  typeof (value as Partial<IntelligenceStore>).anchor === "string";
