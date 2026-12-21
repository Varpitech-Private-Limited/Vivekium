// The Intelligence Dashboard with invented results, in the product's own
// shape. Filters change the address, not the sample. Every one of the seven
// statuses appears, and only a measure with a result carries a number.
import type { IntelligenceOverview, IntelligenceSection, IntelligenceSource, MetricCard, MetricDetail, MetricStatus } from "@/lib/intelligence";
import type { Configuration, ConfigurationItem, ConfigurationSource, Expense, ExpenseSource } from "@/lib/intelligence-forms";
import type { FormFieldSpec } from "@/lib/schema-form";
import { act, getState, latency, newId } from "./store";

const UPDATED = "2026-12-20T06:30:00Z";
const PERIOD = { since: "2026-10-01", until: "2026-12-20" };

type Extra = Partial<Pick<MetricCard, "numerator" | "denominator" | "sample_size" | "median" | "average" | "status_reason" | "missing_inputs">> & { status?: MetricStatus };
interface Sample {
  card: MetricCard;
  definition: string;
  formula: string;
}

function measure(id: string, title: string, unit: MetricCard["unit"], value: number | string | null, display: string | null, definition: string, formula: string, extra: Extra = {}): Sample {
  return {
    card: {
      id, title, unit, value, display,
      status: "available", average: null, median: null, numerator: null, denominator: null, sample_size: null,
      status_reason: null, missing_inputs: [], period: PERIOD, last_updated: UPDATED, section: "",
      ...extra,
    },
    definition,
    formula,
  };
}

const rate = (id: string, title: string, top: number, bottom: number, definition: string, formula: string) =>
  measure(id, title, "percent", (top / bottom) * 100, `${((top / bottom) * 100).toFixed(1)}%`, definition, formula, { numerator: top, denominator: bottom, sample_size: bottom });

const days = (id: string, title: string, median: number, average: number, sample: number, definition: string, formula: string) =>
  measure(id, title, "days", median, `${median} days`, definition, formula, { median, average, sample_size: sample });

const none = (id: string, title: string, unit: MetricCard["unit"], status: MetricStatus, reason: string, definition: string, formula: string, missing: string[] = []) =>
  measure(id, title, unit, null, null, definition, formula, { status, status_reason: reason, missing_inputs: missing });

const SAMPLES: { key: string; title: string; question: string; samples: Sample[] }[] = [
  {
    key: "demand",
    title: "Hiring Demand & Fulfilment",
    question: "How many positions were approved, and how many have a joiner?",
    samples: [
      measure("approved_positions", "Approved positions", "count", 14, "14", "Position slots on requisitions approved in the period. One requisition can hold several.", "Sum of approved positions", { sample_size: 6 }),
      measure("filled_positions", "Filled positions", "count", 5, "5", "Slots with a confirmed joiner.", "Count of slots with a joining date", { sample_size: 14 }),
      measure("open_positions", "Open positions", "count", 7, "7", "Slots still being hired for.", "Approved minus filled, cancelled and formally closed", { sample_size: 14 }),
      rate("fulfilment_rate", "Fulfilment rate", 5, 14, "The share of approved positions that have a joiner.", "Filled positions / approved positions x 100"),
      measure("cancelled_positions", "Cancelled or closed positions", "count", 2, "2", "Slots cancelled or closed without a joiner, kept with their reasons.", "Count of cancelled and closed slots", { sample_size: 14 }),
      days("open_position_ageing", "Open position ageing", 31, 38.4, 7, "How long each open position has waited since approval.", "Today minus the requisition approval date"),
    ],
  },
  {
    key: "speed",
    title: "Hiring Speed & Efficiency",
    question: "Where does the time go between approval and joining?",
    samples: [
      days("time_to_fill", "Time to fill", 47, 51.2, 5, "Days from approval to the actual joining date of each filled position.", "Actual joining date minus requisition approval date"),
      days("time_to_hire", "Time to hire", 26, 28.5, 6, "Days from the application being added to the job to the offer being accepted.", "Offer acceptance minus application added"),
      days("time_to_shortlist", "Time to shortlist", 4, 5.1, 22, "Days from the application being added to the first shortlist decision.", "First shortlist decision minus application added"),
      days("time_to_interview", "Time to interview", 7, 7.8, 15, "Days from the shortlist decision to the first completed interview.", "First completed interview minus shortlist decision"),
      days("interview_decision_turnaround", "Interview decision turnaround", 3, 4.2, 12, "Days from the last required interview to the decision.", "Decision minus last required interview"),
      days("offer_approval_turnaround", "Offer approval turnaround", 2, 2.6, 7, "Days an offer waits for its approver.", "Approval decision minus approval request"),
      days("offer_release_turnaround", "Offer release turnaround", 1, 1.3, 7, "Days from the approval to the offer being sent.", "Offer sent minus offer approved"),
      days("offer_to_joining", "Offer to joining", 21, 23.4, 5, "Days from acceptance to the actual joining date.", "Actual joining date minus offer acceptance"),
    ],
  },
  {
    key: "cost",
    title: "Hiring Cost & Economics",
    question: "What did hiring cost, and against which budget?",
    samples: [
      measure("external_recruitment_cost", "External recruitment cost", "money", 412000, "INR 4,12,000", "Actual agency, portal, assessment, verification and referral spend.", "Sum of actual external expenses", { sample_size: 9 }),
      measure("total_recruitment_cost", "Total recruitment cost", "money", 412000, "INR 4,12,000", "Internal and external recruitment cost together.", "Internal cost + external cost", { status: "partial", sample_size: 9, status_reason: "Only the external part is known.", missing_inputs: ["Recruitment team cost"] }),
      none("cost_per_hire", "Cost per hire", "money", "needs_hr_input", "HR has not entered what the recruitment team costs.", "Total recruitment cost of the joiners, for each joiner.", "Total recruitment cost / actual joiners", ["Recruitment team cost", "Recruitment time allocation"]),
      none("agency_cost_per_hire", "Agency cost per hire", "money", "not_applicable", "No joiner in this period came through an agency.", "Agency fees for each agency joiner.", "Agency fees / agency joiners"),
      rate("budget_utilisation", "Budget utilisation", 412000, 600000, "The share of the approved recruitment budget already spent.", "Actual spend / approved recruitment budget x 100"),
      none("cost_of_vacancy", "Cost of vacancy", "money", "needs_hr_input", "HR has not entered a contribution loss for a vacant day.", "What an unfilled position costs while it is vacant.", "Daily contribution loss x vacancy days + temporary cover", ["Daily contribution loss assumption"]),
    ],
  },
  {
    key: "funnel",
    title: "Hiring Funnel Effectiveness",
    question: "At which stage do applications stop?",
    samples: [
      measure("applications_received", "Applications received", "count", 86, "86", "Applications added to a job. One person on three jobs counts three times.", "Count of applications", { sample_size: 86 }),
      rate("shortlist_rate", "Shortlist rate", 22, 86, "The share of applications that were shortlisted.", "Shortlisted / received x 100"),
      rate("interview_rate", "Interview rate", 15, 22, "The share of shortlisted applications with a completed interview.", "Interviewed / shortlisted x 100"),
      rate("interview_to_selection_rate", "Interview to selection rate", 8, 15, "The share of interviewed applications that were selected.", "Selected / interviewed x 100"),
      rate("offer_rate", "Offer rate", 7, 8, "The share of selected applications that received an offer.", "Offers released / selected x 100"),
      rate("offer_acceptance_rate", "Offer acceptance rate", 6, 7, "The share of offers that were accepted.", "Offers accepted / offers released x 100"),
      rate("offer_to_join_rate", "Offer to join rate", 5, 7, "The share of offers that ended in a joiner.", "Joiners / offers released x 100"),
    ],
  },
  {
    key: "quality",
    title: "Hiring Quality & Outcomes",
    question: "Did the people who joined turn out as expected?",
    samples: [
      measure("vhint_grades", "V-HINT Analysis grades", "words", "Matching", "Mostly Matching", "The grade words of the V-HINT Analyses in the period, as the Analysis gave them.", "Count of Analyses by grade word", { sample_size: 12 }),
      none("joining_prediction_accuracy", "Joining prediction accuracy", "percent", "needs_hr_input", "HR has not said which grade words count as expecting the person to join.", "The share of joining expectations that came true.", "Correct expectations / expectations with a known outcome x 100", ["Grade words that expect joining"]),
      none("early_attrition_90", "Early attrition, 90 days", "percent", "waiting", "No joiner has completed 90 days yet.", "The share of joiners who left within 90 days, once all 90 have passed.", "Exits within 90 days / joiners past 90 days x 100"),
      none("quality_of_hire", "Quality of hire", "percent", "needs_hr_input", "There are no approved outcomes and weights after joining.", "A weighted view of approved outcomes after joining.", "Sum of outcome x weight / sum of weights", ["Approved outcomes and weights"]),
    ],
  },
  {
    key: "team",
    title: "Hiring Team Performance & Accountability",
    question: "Whose step is waiting, and for how long?",
    samples: [
      rate("sla_compliance", "Actions done on time", 41, 52, "The share of assigned actions finished by their due time.", "Done on time / actions due x 100"),
      days("profile_review_turnaround", "Profile review turnaround", 2, 2.9, 34, "Days from a profile being assigned to its first review.", "First review minus profile assigned"),
      days("interview_feedback_turnaround", "Interview feedback turnaround", 1, 1.8, 15, "Days from the interview to the submitted feedback.", "Feedback submitted minus interview completed"),
      measure("overdue_actions", "Overdue actions", "count", 0, "0", "Actions past their due time and still open. Nothing is overdue here: this zero is counted, not assumed.", "Count of open actions past due", { sample_size: 11 }),
      measure("recruiter_open_requisitions", "Open requisitions for each recruiter", "count", 3, "3", "Active requisitions assigned to one recruiter.", "Count of active requisitions", { sample_size: 2 }),
    ],
  },
  {
    key: "governance",
    title: "Hiring Governance & Requirement Effectiveness",
    question: "Were requirements complete, approved and kept stable?",
    samples: [
      rate("requirement_completeness", "Requirement completeness", 58, 66, "The share of needed job creation fields that were filled in.", "Fields completed / fields needed x 100"),
      rate("approval_compliance", "Approval compliance", 5, 6, "The share of requisitions approved before sourcing began.", "Approved first / needing approval x 100"),
      measure("priority_changes", "Priority changes", "count", 2, "2", "Times the priority changed after approval.", "Count of priority changes", { sample_size: 6 }),
      none("requirement_feasibility", "Requirement feasibility", "words", "needs_external_data", "No approved talent market source is connected.", "How realistic a requirement is in the market.", "Not defined until a source and a method are approved"),
      none("diversity_funnel", "Diversity across the funnel", "percent", "not_measurable", "Vivekium does not collect demographic details and never infers them.", "Representation at each stage.", "Not calculated"),
    ],
  },
];

const SECTIONS: IntelligenceSection[] = SAMPLES.map(({ samples, ...section }, index) => ({
  ...section,
  number: index + 1,
  metrics: samples.map(({ card }) => ({ ...card, section: section.key })),
}));

export const OVERVIEW: IntelligenceOverview = {
  sections: SECTIONS,
  filters_applied: PERIOD,
  conventions: { day_basis: "calendar", currency: "INR", timezone: "Asia/Kolkata", tax_basis: "exclusive", financial_year_start: 4, configured: true },
  computed_at: UPDATED,
};

export function sampleMetric(id: string): MetricDetail {
  const sample = SAMPLES.flatMap((section) => section.samples.map((item) => ({ ...item, card: { ...item.card, section: section.key } }))).find((item) => item.card.id === id);
  if (!sample) throw new Error("There is no measure at this address.");
  const { card, definition, formula } = sample;
  const { numerator, denominator, sample_size } = card;
  const known = card.value !== null;
  return {
    ...card,
    definition,
    formula,
    purpose: SAMPLES.find((section) => section.key === card.section)!.question,
    required_inputs: card.missing_inputs.length
      ? card.missing_inputs.map((label) => ({ label, source: "Central HR Configuration", entered_by: "HR", present: false }))
      : [{ label: "Hiring activity on the job", source: "Automatic Vivekium Capture", entered_by: "System", present: known }],
    calculation_rules: ["Only applications and positions inside the filters are counted.", "With nothing to divide by, the result is N/A."],
    evidence: { numerator, denominator, sample_size },
    segments: [],
    segment_by: null,
    segment_options: [],
    records: known ? [{ job_id: "job-backend", job_title: "Senior Backend Engineer", label: "Sample record", detail: null, at: "2026-12-12" }] : [],
    records_total: known ? 1 : 0,
    target: null,
    calculation_version: "Sample",
  };
}

const choice = (label: string) => ({ value: label, label });

export const demoIntelligence: IntelligenceSource = {
  overview: async () => (await latency(), OVERVIEW),
  metric: async (id) => (await latency(), sampleMetric(id)),
  filters: async () => ({
    business_units: [choice("Payments")],
    departments: [choice("Engineering"), choice("Sales")],
    locations: [choice("Chennai"), choice("Pune")],
    levels: [choice("Junior"), choice("Managerial")],
    role_families: [choice("Software")],
    jobs: [{ value: "job-backend", label: "Senior Backend Engineer" }],
  }),
};

/* The two data-entry pages. What a visitor adds stays in the demo's own store. */

const MONEY: FormFieldSpec = { key: "amount", label: "Amount in INR", type: "money", required: true };
const KINDS: { kind: string; label: string; description: string; unlocks: string[]; fields: FormFieldSpec[] }[] = [
  {
    kind: "team_cost",
    label: "Recruitment team cost",
    description: "What the recruitment team costs the company, by role.",
    unlocks: ["Total recruitment cost", "Cost per hire"],
    fields: [
      { key: "role", label: "Role or team", type: "text", required: true },
      MONEY,
      { key: "basis", label: "Paid", type: "select", required: true, options: [{ value: "monthly", label: "Monthly" }, { value: "annual", label: "Yearly" }] },
    ],
  },
  {
    kind: "time_allocation",
    label: "Recruitment time allocation",
    description: "How much of that working time goes into recruitment.",
    unlocks: ["Cost per hire"],
    fields: [
      { key: "role", label: "Role or team", type: "text", required: true },
      { key: "share", label: "Percentage of working time", type: "percent", required: true },
    ],
  },
  {
    kind: "assessment_charge",
    label: "Assessment charges",
    description: "The rate for one assessment.",
    unlocks: ["External recruitment cost"],
    fields: [MONEY],
  },
];

const EXPENSE_KINDS = ["Planned", "Approved", "Committed", "Actual"].map(choice);
const EXPENSE_FIELDS: FormFieldSpec[] = [
  { key: "kind", label: "Type of amount", type: "select", required: true, options: EXPENSE_KINDS },
  { key: "category", label: "Category", type: "select", required: true, options: ["Agency fee", "Job portal", "Advertising", "Referral payout"].map(choice) },
  MONEY,
  { key: "spent_on", label: "Date", type: "date", required: true },
  { key: "description", label: "Description", type: "text" },
];

const inr = (amount: unknown) => `INR ${Number(amount).toLocaleString("en-IN")}`;
const day = () => new Date().toISOString().slice(0, 10);

export const demoConfiguration: ConfigurationSource = {
  read: async (): Promise<Configuration> => {
    await latency();
    const { items } = getState().intelligence;
    return {
      kinds: KINDS.map((kind) => {
        const own = items.filter((item) => item.kind === kind.kind);
        const missing = !own.some((item) => item.status === "current");
        return { ...kind, period_required: false, items: own, missing, missing_reason: missing ? "Nothing is entered for today." : null };
      }),
    };
  },
  add: (kind, values, from, to) =>
    act((draft) => {
      const amount = values.amount === undefined ? `${values.share}% of working time` : inr(values.amount);
      const item: ConfigurationItem = {
        id: newId("cfg"),
        kind,
        summary: [values.role, amount].filter(Boolean).join(", "),
        effective_from: from,
        effective_to: to,
        status: from > day() ? "scheduled" : to && to < day() ? "ended" : "current",
        created_by_name: null,
        created_at: new Date().toISOString(),
      };
      draft.intelligence.items.unshift(item);
    }),
  end: (id, on) =>
    act((draft) => {
      const item = draft.intelligence.items.find((one) => one.id === id);
      if (item) Object.assign(item, { effective_to: on, status: on < day() ? "ended" : item.status });
    }),
};

export const demoExpenses: ExpenseSource = {
  read: async () => (await latency(), { fields: EXPENSE_FIELDS, items: getState().intelligence.expenses }),
  add: (values) =>
    act((draft) => {
      const expense: Expense = {
        id: newId("exp"),
        kind: String(values.kind),
        kind_label: String(values.kind),
        category_label: String(values.category),
        amount_display: inr(values.amount),
        spent_on: String(values.spent_on),
        description: values.description ? String(values.description) : null,
        vendor: null,
        evidence_reference: null,
        job_title: null,
        created_by_name: null,
        voided_at: null,
        void_reason: null,
      };
      draft.intelligence.expenses.unshift(expense);
    }),
  void: (id, reason) =>
    act((draft) => {
      const expense = draft.intelligence.expenses.find((one) => one.id === id);
      if (expense) Object.assign(expense, { voided_at: new Date().toISOString(), void_reason: reason });
    }),
};
