// The Intelligence Dashboard counted in the browser, in the product's own
// shapes (backend/app/services/intelligence_*.py). Every measure is worked out
// from the sample history, the live applications and what HR entered, and the
// filters change what is counted. Only a measure with a result carries a
// number; V-HINT results are counts of the engine's own words.
import { ACTION_TYPES, ALLOCATION_METHODS, CALCULATION_VERSION, CHANNELS, DEFAULT_PRIORITIES, EXPENSE_CATEGORIES, EXPENSE_FIELDS, EXPENSE_KINDS, KINDS, METRICS, SECTIONS, STAGE_LABELS, type DictKind, type DictMetric } from "@/lib/demo-backend/handlers/intelligence-dictionary";
import type { FilterChoices, IntelligenceOverview, IntelligenceSource, MetricCard, MetricDetail } from "@/lib/intelligence";
import type { Configuration, ConfigurationSource, ExpenseSource, Expenses } from "@/lib/intelligence-forms";
import type { FormFieldSpec } from "@/lib/schema-form";
import { moveStage } from "./actions";
import { setupOf, visibleJobs } from "./hiring";
import { createSeed } from "./seed";
import { DAY, dayOf, HOUR, isCurrentStore, PROFILES, sampleHistory, seedIntelligence, type IntelligenceStore, type StoredChange, type StoredExpense, type StoredItem, type StoredRequisition } from "./seed-intelligence";
import { getState, latency, update } from "./store";
import type { Application, DemoState, Job } from "./types";
import { findStaff, holds, type StaffMember } from "./workspace";

/** A sentence the server would refuse with, and its status. */
export class IntelligenceRefusal extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}
const refuse = (status: number, message: string) => new IntelligenceRefusal(status, message);

/* The store ----------------------------------------------------------------- */

let legacy: IntelligenceStore | null = null;
/** The intelligence data; a visitor from before this store gets the seed. */
export function storeOf(state: DemoState): IntelligenceStore {
  if (isCurrentStore(state.intelligence)) return state.intelligence;
  return (legacy ??= seedIntelligence());
}
function writable(draft: DemoState): IntelligenceStore {
  if (!isCurrentStore(draft.intelligence)) draft.intelligence = structuredClone(storeOf(draft));
  return draft.intelligence as IntelligenceStore;
}

/* Filters and context ------------------------------------------------------- */

export interface Filters {
  since: string | null;
  until: string | null;
  department_id: string | null;
  location: string | null;
  level: string | null;
  role_family: string | null;
  business_unit: string | null;
  job_id: string | null;
}
const FILTER_KEYS = ["since", "until", "department_id", "location", "level", "role_family", "business_unit", "job_id"] as const;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

export function readFilters(query: URLSearchParams): Filters {
  const filters = Object.fromEntries(FILTER_KEYS.map((key) => [key, query.get(key) || null])) as unknown as Filters;
  for (const key of ["since", "until"] as const) {
    if (filters[key] && !DATE.test(filters[key]!)) throw refuse(422, "Input should be a valid date.");
  }
  if (filters.since && filters.until && filters.until < filters.since) throw refuse(422, "The end of the period is before its start.");
  return filters;
}

interface JobInfo {
  job: Job;
  id: string;
  title: string;
  department: string | null;
  location: string | null;
  level: string | null;
  role_family: string | null;
  business_unit: string | null;
  req: StoredRequisition;
  approvedAt: number | null;
}

interface Conventions {
  day_basis: "calendar" | "business";
  currency: string;
  timezone: string;
  tax_basis: "exclusive" | "inclusive";
  financial_year_start: number;
  configured: boolean;
}

interface Ctx {
  state: DemoState;
  store: IntelligenceStore;
  me: StaffMember;
  companyId: string;
  now: number;
  today: string;
  anchor: number;
  config: StoredItem[];
  conventions: Conventions;
  filters: Filters;
  /** Every job the reader may see, and the ones the filters keep. */
  visible: JobInfo[];
  selected: JobInfo[];
  cache: Map<string, unknown>;
}

const NO_REQUISITION = (): StoredRequisition => ({
  facts: { planned_channels: [] }, approved_at: null, approval_source: null, approval_required: false, legacy: false, original_positions: null, sourcing_at: null,
});

function jobInfo(state: DemoState, store: IntelligenceStore, job: Job): JobInfo {
  const setup = setupOf(state, job.id);
  const stated = store.requisitions[job.id];
  // A job published without a requisition record was approved by publishing it.
  const published = job.status !== "Draft" ? setup.publishedAt ?? (job.postedAt || null) : null;
  const req = stated ?? { ...NO_REQUISITION(), approved_at: published, approval_source: published ? "publication" : null, sourcing_at: published };
  const facts = req.facts;
  return {
    job,
    id: job.id,
    title: job.title,
    department: job.department || null,
    location: setup.analysis.location || job.location || null,
    level: setup.grade || null,
    role_family: (facts.role_family as string | null) ?? null,
    business_unit: (facts.business_unit as string | null) ?? null,
    req,
    approvedAt: req.approved_at ? Date.parse(req.approved_at) : null,
  };
}

const onDay = (item: StoredItem, day: string) => item.effective_from <= day && (item.effective_to === null || day <= item.effective_to);

function conventionsOf(config: StoredItem[], today: string): Conventions {
  const stated = config.find((item) => item.kind === "reporting_conventions" && onDay(item, today));
  const base: Conventions = { day_basis: "calendar", currency: "INR", timezone: "Asia/Kolkata", tax_basis: "exclusive", financial_year_start: 4, configured: false };
  return stated ? { ...base, ...(stated.values as Partial<Conventions>), configured: true } : base;
}

export function context(state: DemoState, me: StaffMember, filters: Filters = readFilters(new URLSearchParams())): Ctx {
  const store = storeOf(state);
  const now = Date.now();
  const today = dayOf(now);
  const config = store.items.filter((item) => item.company_id === me.companyId);
  const visible = visibleJobs(state, me).map((job) => jobInfo(state, store, job));
  const keep = (info: JobInfo) =>
    (!filters.department_id || info.department === filters.department_id) &&
    (!filters.location || info.location === filters.location) &&
    (!filters.level || info.level === filters.level) &&
    (!filters.role_family || info.role_family === filters.role_family) &&
    (!filters.business_unit || info.business_unit === filters.business_unit) &&
    (!filters.job_id || info.id === filters.job_id);
  return {
    state, store, me, companyId: me.companyId, now, today, anchor: Date.parse(store.anchor), config,
    conventions: conventionsOf(config, today), filters, visible, selected: visible.filter(keep), cache: new Map(),
  };
}

const configOn = (ctx: Ctx, kind: string, day = ctx.today) => ctx.config.filter((item) => item.kind === kind && onDay(item, day));

/* Relations: the rows each measure counts ----------------------------------- */

interface AppRow {
  info: JobInfo;
  link_id: string;
  name: string;
  live: boolean;
  channel: string;
  recruiter: string;
  manager: string;
  interviewer: string;
  approver: string;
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
  withdrawn: string | null;
  joined: string | null;
  exited: string | null;
  observed: string | null;
  rejected: number | null;
  phrase: string | null;
  params: [string, string][];
  joinWord: string | null;
  stayWord: string | null;
}

const OVERALL_BY_GRADE: Record<string, string> = { "Very High": "Highly Matching", High: "Matching", Medium: "Partly Matching", Low: "Not Matching" };
const GRADE_ORDER = ["Highly Matching", "Matching", "Partly Matching", "Not Matching"];

function owners(ctx: Pick<Ctx, "state">, info: JobInfo): { role: string; label: string; name: string }[] {
  const seats = ctx.state.access.assignments
    .filter((seat) => seat.jobId === info.id)
    .map((seat) => ({ role: seat.role, label: ROLE_LABELS[seat.role] ?? seat.role, name: findStaff(ctx.state, seat.staffId)?.name ?? "A former member" }));
  const profile = PROFILES[info.id];
  if (profile && !seats.some((seat) => seat.role === "recruiter")) seats.push({ role: "recruiter", label: "Recruiter", name: profile.recruiter });
  if (profile && !seats.some((seat) => seat.role === "hiring_manager")) seats.push({ role: "hiring_manager", label: "Hiring Manager", name: profile.manager });
  return seats;
}

const ROLE_LABELS: Record<string, string> = {
  recruiter: "Recruiter", coordinator: "Coordinator", hiring_manager: "Hiring Manager", interview_manager: "Interviewer or Panel Member",
  hr_manager: "HR or TA Head", head_hr: "HR or TA Head", chro: "HR or TA Head", cxo: "Business or Functional Head", ceo: "Business or Functional Head",
  md: "Business or Functional Head", bgv_officer: "BGV Officer", approver: "Approving Authority",
};

function liveApp(ctx: Ctx, info: JobInfo, application: Application): AppRow {
  const when = (test: (entry: Application["history"][number]) => boolean) => {
    const found = application.history.find(test);
    return found ? Date.parse(found.at) : null;
  };
  // The finer pipeline moves the team made (`hiring.moves`), over the demo's five stages.
  const moves = ctx.state.hiring.moves?.[application.id] ?? [];
  const moved = (status: string) => {
    const found = moves.find((move) => move.status === status);
    return found ? Date.parse(found.at) : null;
  };
  const created = Date.parse(application.appliedAt);
  const decided = when((entry) => entry.stage === "Decision");
  const closed = when((entry) => entry.stage === "Closed");
  const offer = ctx.store.offers[application.id];
  // Closed as selected is the pipeline's Joined.
  const joined = offer?.joined_on ?? (application.stage === "Closed" && application.outcome === "Selected" && closed !== null ? dayOf(closed) : null);
  const selected = moved("offer_extended") ?? (joined ? closed : null);
  const interviewed = moved("interview_completed");
  const outcome = ctx.store.outcomes[application.id];
  const report = application.assessment.report;
  const seats = owners(ctx, info);
  const named = (role: string) => seats.find((seat) => seat.role === role)?.name ?? "Not assigned";
  return {
    info, link_id: application.id, live: true,
    name: ctx.state.candidates.find((person) => person.id === application.candidateId)?.profile.name ?? "Candidate",
    channel: "careers_board", recruiter: named("recruiter"), manager: named("hiring_manager"), interviewer: named("hiring_manager"), approver: "Approving Authority",
    created,
    firstReview: when((entry) => entry.stage !== "Applied"),
    shortlisted: moved("shortlisted") ?? decided ?? selected,
    interviewed,
    lastInterviewed: interviewed,
    decision: interviewed === null ? null : selected,
    selected,
    offerRequested: null,
    offerApproved: null,
    sent: offer?.sent_at ? Date.parse(offer.sent_at) : selected,
    accepted: offer?.accepted_on ?? null,
    declined: offer?.declined_on ?? null,
    withdrawn: offer?.withdrawn_on ?? null,
    joined,
    exited: outcome?.exited_on ?? null,
    observed: outcome?.observed_on ?? null,
    rejected: application.stage === "Closed" && application.outcome !== "Selected" ? when((entry) => entry.stage === "Closed") : null,
    phrase: report ? OVERALL_BY_GRADE[report.overall] ?? null : null,
    params: report ? Object.entries(report.parameters).flatMap(([label, { grade }]) => (grade ? [[label, grade] as [string, string]] : [])) : [],
    joinWord: null,
    stayWord: null,
  };
}

/** Every application of one job: its sample history and the demo's live ones. */
function appsOfJob(ctx: Ctx, info: JobInfo): AppRow[] {
  const key = `apps:${info.id}`;
  if (ctx.cache.has(key)) return ctx.cache.get(key) as AppRow[];
  const profile = PROFILES[info.id];
  const history = profile && info.approvedAt !== null ? sampleHistory(info.id, info.approvedAt, ctx.anchor) : [];
  const rows: AppRow[] = history.map((app) => ({
    ...app, info, link_id: app.id, live: false, withdrawn: null,
    // HR confirmed each sample joiner's status when the sample was made.
    observed: app.joined ? dayOf(ctx.anchor) : null,
    recruiter: profile.recruiter, manager: profile.manager, interviewer: profile.interviewer, approver: profile.approver,
  }));
  for (const application of ctx.state.applications) if (application.jobId === info.id) rows.push(liveApp(ctx, info, application));
  ctx.cache.set(key, rows);
  return rows;
}

const cached = <T>(ctx: Ctx, key: string, make: () => T): T => {
  if (!ctx.cache.has(key)) ctx.cache.set(key, make());
  return ctx.cache.get(key) as T;
};

const apps = (ctx: Ctx) => cached(ctx, "apps", () => ctx.selected.flatMap((info) => appsOfJob(ctx, info)));

interface SlotRow { info: JobInfo; id: string; number: number; status: "open" | "filled" | "cancelled" | "closed"; reason: string | null; joined_on: string | null; changed_at: string | null; approvedAt: number }

function slotsOfJob(ctx: Ctx, info: JobInfo): SlotRow[] {
  const positions = info.req.facts.positions as number | null | undefined;
  if (info.approvedAt === null || !positions) return [];
  const ends = ctx.store.slotEnds;
  const cancelled = Object.keys(ends).filter((id) => id.startsWith(`${info.id}-slot-`) && ends[id].status === "cancelled").length;
  const joiners = appsOfJob(ctx, info).filter((app) => app.joined).sort((a, b) => a.joined!.localeCompare(b.joined!));
  const archived = setupOf(ctx.state, info.id).archivedAt;
  const rows: SlotRow[] = [];
  for (let number = 1; number <= positions + cancelled; number += 1) {
    const id = `${info.id}-slot-${number}`;
    const ended = ends[id];
    const base = { info, id, number, approvedAt: info.approvedAt, joined_on: null, changed_at: info.req.approved_at };
    if (ended) rows.push({ ...base, status: ended.status, reason: ended.reason, changed_at: ended.at });
    else if (joiners.length) {
      const joiner = joiners.shift()!;
      rows.push({ ...base, status: "filled", reason: null, joined_on: joiner.joined, changed_at: `${joiner.joined}T06:30:00.000Z` });
    } else if (archived) rows.push({ ...base, status: "closed", reason: "The job was archived", changed_at: archived });
    else if (info.job.status === "Closed") rows.push({ ...base, status: "closed", reason: "The job was closed" });
    else rows.push({ ...base, status: "open", reason: null });
  }
  return rows;
}
const slots = (ctx: Ctx) => cached(ctx, "slots", () => ctx.selected.flatMap((info) => slotsOfJob(ctx, info)));

const MANDATORY: [label: string, applies: (info: JobInfo) => boolean, present: (info: JobInfo, ctx: Ctx) => boolean][] = [
  ["Job title", () => true, (info) => Boolean(info.title)],
  ["Business unit", () => true, (info) => Boolean(info.business_unit)],
  ["Department", () => true, (info) => Boolean(info.department)],
  ["Job location", () => true, (info) => Boolean(info.location)],
  ["Role family", () => true, (info) => Boolean(info.role_family)],
  ["Job level", () => true, (info) => Boolean(info.level)],
  ["Approved positions", () => true, (info) => info.req.facts.positions != null],
  ["Hiring priority", () => true, (info) => info.req.facts.priority != null],
  ["Target days to fill", () => true, (info) => info.req.facts.target_days_to_fill != null],
  ["New position or replacement", () => true, (info) => info.req.facts.demand_type != null],
  ["Replacement reference", (info) => info.req.facts.demand_type === "replacement", (info) => Boolean(info.req.facts.replacement_reference)],
  ["Agency fee terms", (info) => info.req.facts.agency_involved === true, (info) => Boolean(info.req.facts.agency_fee_terms)],
  ["Hiring Manager", () => true, (info, ctx) => owners(ctx, info).some((seat) => seat.role === "hiring_manager")],
  ["Recruiter", () => true, (info, ctx) => owners(ctx, info).some((seat) => seat.role === "recruiter")],
  ["Approving authority", (info) => info.req.approval_required, (info, ctx) => info.req.approval_source === "approval_workflow" || ctx.state.access.approvals.some((ask) => ask.jobId === info.id && ask.workflow === "requisition")],
];

function completeness(ctx: Ctx, info: JobInfo) {
  const applying = MANDATORY.filter(([, applies]) => applies(info));
  const missing = applying.filter(([, , present]) => !present(info, ctx)).map(([label]) => label);
  return { completed: applying.length - missing.length, total: applying.length, missing };
}

/** The requirement facts the scope change rate compares. */
const REQUIREMENT_FIELDS = ["title", "business_unit", "department", "role_family", "level", "location", "positions", "priority", "demand_type", "target_days_to_fill", "must_have_skills", "experience", "compensation"];

interface ReqRow {
  info: JobInfo; approvedAt: number; positions: number | null; original_positions: number | null; open_slots: number;
  fields_done: number; fields_total: number; baseline_fields: number; changed_fields: number; priority_changes: number;
  exceptions: number; approval_required: boolean; compliant: boolean; recruiter: string | null;
}

const reqs = (ctx: Ctx) =>
  cached(ctx, "reqs", () =>
    ctx.selected.filter((info) => info.approvedAt !== null).map((info): ReqRow => {
      const done = completeness(ctx, info);
      const changes = ctx.store.changes[info.id] ?? [];
      const positions = (info.req.facts.positions as number | null) ?? null;
      const jobSlots = slotsOfJob(ctx, info);
      const joiners = appsOfJob(ctx, info).filter((app) => app.joined).length;
      const sourcing = info.req.sourcing_at ? Date.parse(info.req.sourcing_at) : info.approvedAt!;
      const compliant = info.req.approval_source === "approval_workflow" && info.approvedAt! <= sourcing;
      const baseline = 3 + ["title", "business_unit", "department", "role_family", "level", "location"].filter((key) => Boolean((info as unknown as Record<string, unknown>)[key])).length
        + ["positions", "priority", "demand_type", "target_days_to_fill"].filter((key) => info.req.facts[key] != null).length;
      return {
        info, approvedAt: info.approvedAt!, positions, original_positions: info.req.original_positions,
        open_slots: jobSlots.filter((slot) => slot.status === "open").length,
        fields_done: done.completed, fields_total: done.total, baseline_fields: baseline,
        changed_fields: new Set(changes.filter((change) => REQUIREMENT_FIELDS.includes(change.field)).map((change) => change.field)).size,
        priority_changes: changes.filter((change) => change.field === "priority").length,
        exceptions: Number(info.req.approval_required && !compliant) + changes.filter((change) => change.change_type === "material" && !change.reason).length + Math.max(0, joiners - (positions ?? 0)),
        approval_required: info.req.approval_required, compliant,
        recruiter: owners(ctx, info).find((seat) => seat.role === "recruiter")?.name ?? null,
      };
    }),
  );

interface StageRow { info: JobInfo; link_id: string; name: string; stage: string; created: number; entered: number; left: number | null; dropped: boolean; progressed: boolean }

const stages = (ctx: Ctx) =>
  cached(ctx, "stages", () =>
    apps(ctx).flatMap((app) => {
      const path = ([
        ["applied", app.created], ["shortlisted", app.shortlisted], ["interview_completed", app.interviewed],
        ["offer_extended", app.sent], ["joined", app.joined ? Date.parse(`${app.joined}T06:30:00Z`) : null],
      ] as [string, number | null][]).filter((step): step is [string, number] => step[1] !== null);
      return path.filter(([stage]) => stage !== "joined").map(([stage, entered], index): StageRow => {
        const next = path[index + 1]?.[1] ?? null;
        const out = next ?? (app.rejected ?? (app.declined || app.withdrawn ? Date.parse(`${app.declined ?? app.withdrawn}T06:30:00Z`) : null));
        return { info: app.info, link_id: app.link_id, name: app.name, stage, created: app.created, entered, left: out, dropped: next === null && out !== null, progressed: next !== null };
      });
    }),
  );

interface ActionRow { info: JobInfo; link_id: string | null; type: string; label: string; owner: string; owner_role: string; role_label: string; started: number; chainStarted: number; due: number | null; ended: number | null; outcome: "completed" | "cancelled" | null }

const actions = (ctx: Ctx) =>
  cached(ctx, "actions", () => {
    const hours = (type: string) => configOn(ctx, "action_sla").find((item) => item.values.action_type === type)?.values.hours as number | undefined;
    const rows: ActionRow[] = [];
    const add = (app: AppRow, type: string, owner: string, owner_role: string, started: number | null, ended: number | null, cancelled = false, due?: number) => {
      if (started === null) return;
      const allowed = hours(type);
      rows.push({
        info: app.info, link_id: app.link_id, type, label: type === "approval" ? "Approval" : ACTION_TYPES[type] ?? type, owner, owner_role,
        role_label: ROLE_LABELS[owner_role] ?? owner_role, started, chainStarted: started,
        due: due ?? (allowed === undefined ? null : started + allowed * HOUR), ended: ended ?? (cancelled ? app.rejected : null),
        outcome: ended !== null ? "completed" : cancelled ? "cancelled" : null,
      });
    };
    for (const app of apps(ctx)) {
      const stopped = app.rejected !== null;
      add(app, "profile_review", app.recruiter, "recruiter", app.created, app.firstReview, stopped && app.firstReview === null);
      add(app, "interview_feedback", app.interviewer, "interview_manager", app.interviewed, app.interviewed === null ? null : app.interviewed + (2 + ((app.created / HOUR) % 40)) * HOUR);
      if (app.lastInterviewed !== null) add(app, "selection_decision", app.manager, "hiring_manager", app.lastInterviewed, app.decision ?? (stopped ? app.rejected : null));
      add(app, "approval", app.approver, "approver", app.offerRequested, app.offerApproved, false, app.offerRequested === null ? undefined : app.offerRequested + 24 * HOUR);
    }
    return rows;
  });

const answersFor = (ctx: Ctx, row: ActionRow) =>
  row.due !== null && row.started <= row.due && row.due <= ctx.now && (row.ended === null || row.ended > row.due || row.outcome === "completed");
const onTime = (row: ActionRow) => row.outcome === "completed" && row.due !== null && row.ended! <= row.due;

interface JoinerRow { info: JobInfo; link_id: string; name: string; joined: string; window: number; first: boolean; matured: boolean; leftEarly: boolean; verified: boolean }

const windowsOf = (ctx: Ctx) => {
  const item = configOn(ctx, "outcome_window")[0];
  return item ? String(item.values.days).split(",").map((part) => Number(part.trim())).filter(Boolean) : [];
};
const plus = (day: string, days: number) => dayOf(Date.parse(`${day}T06:30:00Z`) + days * DAY);

const joiners = (ctx: Ctx) =>
  cached(ctx, "joiners", () =>
    apps(ctx).filter((app) => app.joined).flatMap((app) =>
      windowsOf(ctx).map((window, index): JoinerRow => {
        const end = plus(app.joined!, window);
        return {
          info: app.info, link_id: app.link_id, name: app.name, joined: app.joined!, window, first: index === 0, matured: end <= ctx.today,
          leftEarly: app.exited !== null && app.exited <= end, verified: app.exited !== null || (app.observed !== null && app.observed >= end),
        };
      }),
    ),
  );

const analyses = (ctx: Ctx) => cached(ctx, "analyses", () => apps(ctx).filter((app) => app.phrase !== null));
const parameters = (ctx: Ctx) =>
  cached(ctx, "parameters", () => analyses(ctx).flatMap((app) => app.params.map(([label, word]) => ({ ...app, word: `${label}: ${word}` }))));

const positiveWords = (ctx: Ctx, prediction: string) =>
  (configOn(ctx, "prediction_rule").find((item) => item.values.prediction === prediction)?.values.positive_words as string[] | undefined) ?? [];

const predictions = (ctx: Ctx) =>
  cached(ctx, "predictions", () =>
    analyses(ctx).map((app) => {
      const first = joiners(ctx).find((row) => row.link_id === app.link_id && row.first);
      return {
        ...app,
        joinOutcome: app.joinWord === null ? null : app.joined ? true : app.declined ? false : null,
        stayOutcome: app.stayWord !== null && first?.matured && first.verified ? !first.leftEarly : null,
      };
    }),
  );

/* Measures ------------------------------------------------------------------ */

type Row = { info: JobInfo } & Record<string, unknown>;
interface Spec {
  rows: (ctx: Ctx) => Row[];
  /** The day that puts a row inside the period; absent: always inside. */
  period?: (row: Row) => string | null;
  where?: (row: Row, ctx: Ctx) => boolean;
  num?: (row: Row, ctx: Ctx) => number | boolean;
  den?: (row: Row) => number;
  start?: (row: Row) => number | null;
  end?: (row: Row, ctx: Ctx) => number | null;
  missing?: (row: Row) => boolean;
  word?: (row: Row) => string;
  /** How a record is named and described. */
  label?: (row: Row, ctx: Ctx) => string;
  state?: (row: Row) => string | null;
}

const A = (row: Row) => row as unknown as AppRow;
const S = (row: Row) => row as unknown as SlotRow;
const R = (row: Row) => row as unknown as ReqRow;
const T = (row: Row) => row as unknown as ActionRow;
const noon = (day: string | null) => (day ? Date.parse(`${day}T06:30:00Z`) : null);
const d = (ms: unknown) => (typeof ms === "number" ? dayOf(ms) : null);
const asRows = <T,>(make: (ctx: Ctx) => T[]) => make as unknown as (ctx: Ctx) => Row[];

const APPS = asRows(apps);
const STEP = (start: (row: AppRow) => number | null, end: (row: AppRow) => number | null, period: (row: AppRow) => string | null, extra: Partial<Spec> = {}): Spec => ({
  rows: APPS, start: (row) => start(A(row)), end: (row) => end(A(row)), period: (row) => period(A(row)), ...extra,
});
const FUNNEL = (where: (row: AppRow) => boolean, num: (row: AppRow) => boolean): Spec => ({
  rows: APPS, period: (row) => d(A(row).created), where: (row) => where(A(row)), num: (row) => num(A(row)),
});
const SLOTS: Pick<Spec, "rows" | "period" | "label" | "state"> = {
  rows: asRows(slots), period: (row) => d(S(row).approvedAt), label: (row) => `Position ${S(row).number}`,
  state: (row) => `${S(row).status[0].toUpperCase()}${S(row).status.slice(1)}${S(row).reason ? `, ${S(row).reason}` : ""}`,
};
const REQS: Pick<Spec, "rows" | "period" | "label"> = { rows: asRows(reqs), period: (row) => d(R(row).approvedAt), label: (row) => row.info.title };
const ACTIONS: Pick<Spec, "rows" | "label" | "state"> = {
  rows: asRows(actions), label: (row) => `${T(row).label}: ${T(row).owner} (${T(row).role_label})`,
  state: (row) => (T(row).ended === null ? "Pending" : T(row).outcome === "cancelled" ? "Cancelled" : "Completed"),
};
const SLA: Spec = { ...ACTIONS, period: (row) => d(T(row).due), where: (row, ctx) => answersFor(ctx, T(row)), num: (row) => onTime(T(row)) };

const SPECS: Record<string, Spec> = {
  approved_positions: { ...SLOTS },
  filled_positions: { ...SLOTS, num: (row) => S(row).status === "filled" },
  open_positions: { ...SLOTS, num: (row) => S(row).status === "open" },
  cancelled_positions: { ...SLOTS, num: (row) => S(row).status === "cancelled" || S(row).status === "closed" },
  fulfilment_rate: { ...SLOTS, num: (row) => S(row).status === "filled" },
  open_position_ageing: { ...SLOTS, where: (row) => S(row).status === "open", start: (row) => S(row).approvedAt, end: (_, ctx) => ctx.now },
  demand_change: { ...REQS, where: (row) => R(row).original_positions !== null, num: (row) => (R(row).positions ?? 0) - R(row).original_positions! },
  demand_change_rate: { ...REQS, where: (row) => R(row).original_positions !== null, num: (row) => (R(row).positions ?? 0) - R(row).original_positions!, den: (row) => R(row).original_positions! },
  time_to_fill: { ...SLOTS, period: (row) => S(row).joined_on, start: (row) => S(row).approvedAt, end: (row) => noon(S(row).joined_on) },
  open_requisition_age: { ...REQS, where: (row) => R(row).open_slots > 0, start: (row) => R(row).approvedAt, end: (_, ctx) => ctx.now },
  time_to_hire: STEP((row) => row.created, (row) => noon(row.accepted), (row) => row.accepted ?? row.joined, { missing: (row) => A(row).joined !== null && A(row).accepted === null }),
  time_to_shortlist: STEP((row) => row.created, (row) => row.shortlisted, (row) => d(row.shortlisted)),
  time_to_interview: STEP((row) => row.shortlisted, (row) => row.interviewed, (row) => d(row.interviewed)),
  interview_decision_turnaround: STEP((row) => row.lastInterviewed, (row) => row.decision, (row) => d(row.decision)),
  offer_approval_turnaround: STEP((row) => row.offerRequested, (row) => row.offerApproved, (row) => d(row.offerApproved)),
  offer_release_turnaround: STEP((row) => row.offerApproved, (row) => row.sent, (row) => d(row.sent)),
  offer_to_joining: STEP((row) => noon(row.accepted), (row) => noon(row.joined), (row) => row.joined, { where: (row) => A(row).joined !== null, missing: (row) => A(row).accepted === null }),
  stage_turnaround: {
    rows: asRows(stages), period: (row) => d(row.left), start: (row) => row.entered as number, end: (row) => row.left as number | null,
    state: (row) => STAGE_LABELS[row.stage as string] ?? String(row.stage),
  },
  sla_compliance: SLA,
  applications_received: { rows: APPS, period: (row) => d(A(row).created) },
  shortlist_rate: FUNNEL(() => true, (row) => row.shortlisted !== null),
  interview_rate: FUNNEL((row) => row.shortlisted !== null, (row) => row.interviewed !== null),
  interview_to_selection_rate: FUNNEL((row) => row.interviewed !== null, (row) => row.selected !== null),
  offer_rate: FUNNEL((row) => row.selected !== null, (row) => row.sent !== null),
  offer_acceptance_rate: FUNNEL((row) => row.sent !== null, (row) => row.accepted !== null),
  offer_to_join_rate: FUNNEL((row) => row.sent !== null, (row) => row.joined !== null),
  accepted_offer_to_join_rate: FUNNEL((row) => row.accepted !== null, (row) => row.joined !== null),
  stage_drop_off_rate: { rows: asRows(stages), period: (row) => d(row.created), num: (row) => Boolean(row.dropped), state: (row) => STAGE_LABELS[row.stage as string] ?? null },
  stage_conversion_rate: { rows: asRows(stages), period: (row) => d(row.created), num: (row) => Boolean(row.progressed), state: (row) => STAGE_LABELS[row.stage as string] ?? null },
  vhint_overall_result: { rows: asRows(analyses), period: (row) => d(A(row).created), word: (row) => A(row).phrase!, state: (row) => A(row).phrase },
  vhint_parameter_result: { rows: asRows(parameters), period: (row) => d(A(row).created), word: (row) => String(row.word), state: (row) => String(row.word) },
  joining_prediction_accuracy: {
    rows: asRows(predictions), period: (row) => d(A(row).created), where: (row) => row.joinOutcome !== null,
    num: (row, ctx) => positiveWords(ctx, "joining").includes(A(row).joinWord!) === row.joinOutcome,
  },
  stay_prediction_accuracy: {
    rows: asRows(predictions), period: (row) => A(row).joined, where: (row) => row.stayOutcome !== null && row.stayOutcome !== undefined,
    num: (row, ctx) => positiveWords(ctx, "stay").includes(A(row).stayWord!) === row.stayOutcome,
  },
  early_attrition_rate: {
    rows: asRows(joiners), period: (row) => String(row.joined), where: (row) => Boolean(row.matured && row.first),
    num: (row) => Boolean(row.leftEarly), missing: (row) => !row.verified,
  },
  stakeholder_sla_compliance: SLA,
  profile_review_turnaround: STEP((row) => row.created, (row) => row.firstReview, (row) => d(row.firstReview)),
  interview_feedback_turnaround: {
    ...ACTIONS, period: (row) => d(T(row).ended), where: (row) => T(row).type === "interview_feedback" && T(row).outcome === "completed",
    start: (row) => T(row).chainStarted, end: (row) => T(row).ended,
  },
  approval_turnaround: {
    ...ACTIONS, period: (row) => d(T(row).ended), where: (row) => T(row).type === "approval" && T(row).outcome === "completed",
    start: (row) => T(row).started, end: (row) => T(row).ended,
  },
  overdue_actions: { ...ACTIONS, where: (row) => T(row).ended === null && T(row).due !== null, num: (row, ctx) => T(row).due! < ctx.now },
  stakeholder_waiting_time: {
    ...ACTIONS, period: (row) => d(T(row).started), where: (row) => T(row).outcome !== "cancelled",
    num: (row, ctx) => ((T(row).ended ?? ctx.now) - T(row).started) / HOUR,
  },
  recruiter_active_requisitions: { ...REQS, period: undefined, where: (row) => R(row).open_slots > 0, num: (row) => R(row).recruiter !== null, label: (row) => R(row).recruiter ?? "Not assigned" },
  recruiter_open_applications: { ...ACTIONS, where: (row) => T(row).ended === null, num: (row) => T(row).owner_role === "recruiter" },
  recruiter_delivery: { rows: APPS, period: (row) => d(A(row).created), num: (row) => A(row).joined !== null },
  requirement_completeness: { ...REQS, num: (row) => R(row).fields_done, den: (row) => R(row).fields_total },
  approval_compliance: { ...REQS, where: (row) => R(row).approval_required, num: (row) => R(row).compliant },
  scope_change_rate: { ...REQS, where: (row) => R(row).baseline_fields > 0, num: (row) => R(row).changed_fields, den: (row) => R(row).baseline_fields },
  priority_change_count: { ...REQS, num: (row) => R(row).priority_changes },
  exception_rate: { ...REQS, num: (row) => R(row).exceptions > 0 },
};

/* From rows to a figure ------------------------------------------------------ */

interface Result {
  status: string;
  value: number | string | null;
  average: number | null;
  median: number | null;
  numerator: number | null;
  denominator: number | null;
  sample_size: number;
  reason: string | null;
  missing: string[];
  text: string | null;
}
const result = (status: string, extra: Partial<Result> = {}): Result => ({
  status, value: null, average: null, median: null, numerator: null, denominator: null, sample_size: 0, reason: null, missing: [], text: null, ...extra,
});

const round = (value: number | null): number | null => (value === null ? null : Math.round(value * 100) / 100);
const trim = (value: number) => {
  const shown = value.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return shown.endsWith(".0") ? shown.slice(0, -2) : shown;
};
export const money = (amount: number, currency: string) =>
  `${currency} ${amount.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

function display(unit: string, value: number | string, currency: string): string {
  if (typeof value === "string") return value;
  if (unit === "percent") return `${value.toFixed(1)}%`;
  if (unit === "money") return money(value, currency);
  if (unit === "days" || unit === "hours") {
    const shown = trim(value);
    return `${shown} ${shown === "1" ? unit.slice(0, -1) : unit}`;
  }
  return trim(value);
}

const STATUS_DISPLAY: Record<string, string> = {
  waiting: "Waiting for first activity", needs_hr_input: "Needs HR input", needs_external_data: "Needs external data",
  not_measurable: "Not measurable by design", not_applicable: "N/A",
};

/** The time between two moments in the measure's unit, weekends left out on a business-day basis. */
function span(ctx: Ctx, start: number, end: number, unit: string): number {
  let length = end - start;
  if (ctx.conventions.day_basis === "business" && length > 0) {
    for (let moment = start; moment < end; moment += DAY) {
      const weekday = new Date(moment + 5.5 * HOUR).getUTCDay();
      if (weekday === 0 || weekday === 6) length -= Math.min(DAY, end - moment);
    }
  }
  return length / (unit === "hours" ? HOUR : DAY);
}

const inPeriod = (ctx: Ctx, day: string | null) =>
  (!ctx.filters.since || (day !== null && day >= ctx.filters.since)) && (!ctx.filters.until || (day !== null && day <= ctx.filters.until));

function counted(ctx: Ctx, spec: Spec, all: Row[]): Row[] {
  return all.filter((row) => (spec.period === undefined || inPeriod(ctx, spec.period(row))) && (spec.where?.(row, ctx) ?? true));
}

const median = (values: number[]) => {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
};

function missingKinds(ctx: Ctx, metric: DictMetric): DictKind[] {
  return metric.needs.flatMap((need) => {
    const [kind, scope] = need.split(":");
    const found = configOn(ctx, kind).some((item) => !scope || item.values.prediction === scope);
    return found ? [] : [KINDS.find((item) => item.kind === kind)!];
  });
}

function judge(ctx: Ctx, metric: DictMetric, spec: Spec, all: Row[]): Result {
  const rows = counted(ctx, spec, all);
  if (metric.shape === "words") {
    const words = new Map<string, number>();
    for (const row of rows) words.set(spec.word!(row), (words.get(spec.word!(row)) ?? 0) + 1);
    if (!words.size) return result("waiting", { reason: metric.empty_reason });
    const links = new Set(rows.map((row) => row.link_id)).size;
    if (metric.id === "vhint_parameter_result") return result("available", { value: `${links} analysed`, text: `${links} analysed`, sample_size: links });
    const top = [...words].sort((a, b) => b[1] - a[1] || GRADE_ORDER.indexOf(a[0]) - GRADE_ORDER.indexOf(b[0]))[0];
    return result("available", { value: top[0], numerator: top[1], denominator: links, sample_size: links, text: `${top[0]} (${top[1]} of ${links})` });
  }
  const unstated = missingKinds(ctx, metric);
  const needed = unstated.map((kind) => kind.label);
  const missing = spec.missing ? rows.filter(spec.missing).length : 0;
  const out = result("available", { sample_size: rows.length });
  if (metric.shape === "ratio") {
    const den = rows.reduce((sum, row) => sum + (spec.den ? spec.den(row) : 1), 0);
    const num = rows.reduce((sum, row) => sum + Number(spec.num!(row, ctx)), 0);
    if (den > 0) Object.assign(out, { numerator: round(num), denominator: round(den), value: Math.round((num / den) * 1000) / 10 });
    if ((missing && missing >= rows.length) || (needed.length && metric.relation !== "actions")) out.value = null;
  } else if (metric.shape === "duration") {
    const lengths = rows.flatMap((row) => {
      const start = spec.start!(row);
      const end = spec.end!(row, ctx);
      return start === null || end === null ? [] : [span(ctx, start, end, metric.unit)];
    });
    const kept = lengths.filter((value) => value >= 0);
    const impossible = lengths.length - kept.length;
    Object.assign(out, { sample_size: kept.length, average: kept.length ? round(kept.reduce((a, b) => a + b, 0) / kept.length) : null, median: kept.length ? round(median(kept)) : null });
    out.value = out.median;
    if (impossible) out.reason = `${impossible} left out as a data exception: the end is before the start.`;
  } else if (rows.length > 0) {
    out.value = round(rows.reduce((sum, row) => sum + (spec.num ? Number(spec.num(row, ctx)) : 1), 0));
  }
  if (out.value !== null) {
    const lacking = [...needed, ...(missing ? [metric.missing_label!] : [])];
    if (lacking.length) Object.assign(out, { status: "partial", missing: lacking, reason: missing ? `Missing for ${missing} of ${rows.length}.` : "Some deadlines are not configured." });
    return out;
  }
  Object.assign(out, { numerator: null, denominator: null, average: null, median: null });
  if (needed.length || missing) {
    return Object.assign(out, {
      status: "needs_hr_input",
      missing: [...needed, ...(missing ? [metric.missing_label!] : [])],
      reason: needed.length ? `${unstated[0].missing_reason} Open Intelligence, Configuration.` : `${metric.missing_label} is missing for ${missing} of ${rows.length}.`,
    });
  }
  if (all.length === 0) return Object.assign(out, { status: "waiting", reason: "No activity has been recorded for this yet." });
  return Object.assign(out, { status: metric.shape === "ratio" && rows.length > 0 ? "not_applicable" : metric.empty, reason: out.reason ?? metric.empty_reason });
}

/* Cost ---------------------------------------------------------------------- */

interface JobCost {
  info: JobInfo;
  internal: number;
  total: number;
  byCategory: Record<string, number>;
  byChannel: Map<string | null, number>;
  series: Record<string, number>;
  joiners: number;
  agencyJoiners: number;
  agencyFees: number;
  active: boolean;
  channelJoiners: Map<string, number>;
  channelApps: Map<string, number>;
  vacancyDays: number;
}

interface Ledger {
  jobs: JobCost[];
  selected: JobCost[];
  internalMissing: string[];
  externalMissing: string[];
  hasInternal: boolean;
  hasExternal: boolean;
  unallocated: number;
  unlinkedAgencyFees: number;
}

const overlap = (from: string, to: string | null, low: string, high: string) => {
  const start = from > low ? from : low;
  const end = to !== null && to < high ? to : high;
  return end < start ? 0 : (Date.parse(end) - Date.parse(start)) / DAY + 1;
};

function ledger(ctx: Ctx): Ledger {
  return cached(ctx, "ledger", () => {
    const high = ctx.filters.until ?? ctx.today;
    const approvals = ctx.visible.filter((info) => info.approvedAt !== null).map((info) => dayOf(info.approvedAt!));
    const low = ctx.filters.since ?? (approvals.length ? approvals.sort()[0] : high);
    const inside = (day: string | null) => day !== null && day >= low && day <= high;
    const own = ctx.store.expenses.filter((item) => item.company_id === ctx.companyId && item.voided_at === null);
    const selectedIds = new Set(ctx.selected.map((info) => info.id));
    const charge = (kind: string) => configOn(ctx, kind, high)[0]?.values;
    const assessment = charge("assessment_charge");
    const bgv = charge("bgv_charge");
    const externalMissing = new Set<string>();
    const jobs: JobCost[] = ctx.visible.filter((info) => info.approvedAt !== null).map((info) => {
      const rows = appsOfJob(ctx, info);
      const joined = rows.filter((app) => inside(app.joined));
      const costs = own.filter((item) => item.job_id === info.id);
      const byCategory: Record<string, number> = {};
      const byChannel = new Map<string | null, number>();
      const spend = (category: string, amount: number, channel: string | null) => {
        byCategory[category] = (byCategory[category] ?? 0) + amount;
        byChannel.set(channel, (byChannel.get(channel) ?? 0) + amount);
      };
      const series: Record<string, number> = {};
      for (const item of costs) {
        if (item.kind !== "actual") series[item.kind] = (series[item.kind] ?? 0) + item.amount;
        else if (inside(item.spent_on)) spend(item.category, item.amount, item.channel ?? ({ agency_fee: "agency", referral: "referral" } as Record<string, string>)[item.category] ?? null);
      }
      const analysed = rows.filter((app) => app.phrase !== null && inside(dayOf(app.created))).length;
      if (analysed && !byCategory.assessment) {
        if (assessment) spend("assessment", analysed * (assessment.basis === "each" ? Number(assessment.amount) : Number(assessment.amount) / Number(assessment.units || 1)), null);
        else externalMissing.add("Assessment charges");
      }
      if (joined.length && !byCategory.bgv) {
        if (bgv) spend("bgv", joined.length * (bgv.basis === "each" ? Number(bgv.amount) : Number(bgv.amount) / Number(bgv.units || 1)), null);
        else externalMissing.add("Background verification charges");
      }
      const agencyLinks = new Set(costs.filter((item) => item.category === "agency_fee" && item.kind === "actual" && item.link_id && inside(item.spent_on)).map((item) => item.link_id));
      const tally = (list: AppRow[]) => list.reduce((map, app) => map.set(app.channel, (map.get(app.channel) ?? 0) + 1), new Map<string, number>());
      const vacancy = slotsOfJob(ctx, info).reduce((sum, slot) => {
        const ends = slot.joined_on ?? (slot.status === "open" ? high : dayOf(Date.parse(slot.changed_at ?? info.req.approved_at!)));
        return sum + Math.max(0, overlap(dayOf(info.approvedAt!), ends, low, high));
      }, 0);
      return {
        info, internal: 0, total: Object.values(byCategory).reduce((a, b) => a + b, 0), byCategory, byChannel, series,
        joiners: joined.length, agencyJoiners: joined.filter((app) => agencyLinks.has(app.link_id)).length,
        agencyFees: costs.filter((item) => item.category === "agency_fee" && item.kind === "actual" && item.link_id && inside(item.spent_on)).reduce((sum, item) => sum + item.amount, 0),
        active: rows.some((app) => inside(dayOf(app.created))) || dayOf(info.approvedAt!) <= high,
        channelJoiners: tally(joined), channelApps: tally(rows.filter((app) => inside(dayOf(app.created)))), vacancyDays: vacancy,
      };
    });
    let unallocated = 0;
    const share = (category: string, amount: number, method: string, channel: string | null) => {
      const weight = (job: JobCost) => (method === "requisition_count" ? (job.active ? 1 : 0) : method === "joiner_count" ? job.joiners : [...job.channelApps.values()].reduce((a, b) => a + b, 0));
      const whole = jobs.reduce((sum, job) => sum + weight(job), 0);
      if (!whole) {
        unallocated += amount;
        return;
      }
      for (const job of jobs) {
        const part = (amount * weight(job)) / whole;
        if (!part) continue;
        job.byCategory[category] = (job.byCategory[category] ?? 0) + part;
        job.byChannel.set(channel, (job.byChannel.get(channel) ?? 0) + part);
        job.total += part;
      }
    };
    for (const kind of ["job_portal_subscription", "common_advertising"]) {
      for (const item of ctx.config.filter((one) => one.kind === kind)) {
        const length = overlap(item.effective_from, item.effective_to, item.effective_from, item.effective_to ?? high);
        const used = overlap(item.effective_from, item.effective_to, low, high);
        if (used && length) share(kind === "job_portal_subscription" ? "job_portal" : "advertising", (Number(item.values.amount) * used) / length, String(item.values.allocation_method), (item.values.channel as string | undefined) ?? null);
      }
    }
    for (const item of own.filter((one) => one.job_id === null && one.kind === "actual" && inside(one.spent_on))) share("other", item.amount, item.allocation_method ?? "requisition_count", item.channel);
    // The recruitment team's own time, divided once by HR's one method.
    const internalMissing: string[] = [];
    const teams = ctx.config.filter((item) => item.kind === "recruitment_team_cost");
    const method = configOn(ctx, "shared_cost_allocation", high)[0]?.values.allocation_method as string | undefined;
    if (!teams.length) internalMissing.push("Recruitment team cost");
    if (!method) internalMissing.push("How recruitment team cost is shared");
    let pool = 0;
    for (const team of teams) {
      const time = ctx.config.find((item) => item.kind === "recruitment_time_allocation" && item.scope_key === team.scope_key && onDay(item, high));
      if (!time) {
        if (!internalMissing.includes("Recruitment time")) internalMissing.push("Recruitment time");
        continue;
      }
      const monthly = team.values.basis === "annual" ? Number(team.values.amount) / 12 : Number(team.values.amount);
      pool += ((monthly * overlap(team.effective_from, team.effective_to, low, high)) / 30.4375) * (Number(time.values.percent) / 100);
    }
    const hasInternal = pool > 0 && Boolean(method);
    if (hasInternal) {
      const before = new Map(jobs.map((job) => [job, job.total]));
      share("internal", pool, method!, null);
      for (const job of jobs) job.internal = job.total - before.get(job)!;
    }
    const selected = jobs.filter((job) => selectedIds.has(job.info.id));
    return {
      jobs, selected, internalMissing, externalMissing: [...externalMissing], hasInternal,
      hasExternal: selected.some((job) => job.total - job.internal > 0) || jobs.some((job) => job.total - job.internal > 0),
      unallocated,
      unlinkedAgencyFees: own.filter((item) => item.category === "agency_fee" && item.kind === "actual" && !item.link_id && item.job_id && selectedIds.has(item.job_id) && inside(item.spent_on)).length,
    };
  });
}

function costOf(book: Ledger, value: number, sample: number, missing: string[], extra: Partial<Result> = {}): Result {
  const notes = extra.reason ? [extra.reason] : [];
  if (missing.length) notes.push("Not every cost is known yet.");
  if (book.unallocated > 0.005) notes.push("Some shared cost could not be divided, because nothing in the period used it.");
  const partial = missing.length > 0 || book.unallocated > 0.005;
  return result(partial ? "partial" : "available", { ...extra, value: round(value), sample_size: sample, missing, reason: notes.join(" ") || null, numerator: extra.numerator === undefined ? null : round(extra.numerator) });
}
const needs = (missing: string[], where = "Open Intelligence, Configuration.") => result("needs_hr_input", { missing, reason: `Missing: ${missing.join(", ")}. ${where}` });
const nobodyJoined = (reason = "Nobody joined in this selection, so there is no cost per hire.") => result("not_applicable", { reason });

function judgeCost(ctx: Ctx, book: Ledger, id: string, jobs = book.selected): Result {
  const missing = [...book.internalMissing, ...book.externalMissing];
  const known = book.hasInternal || book.hasExternal;
  const joined = jobs.reduce((sum, job) => sum + job.joiners, 0);
  const total = (list: JobCost[]) => list.reduce((sum, job) => sum + job.total, 0);
  if (id === "internal_recruitment_cost") {
    if (!book.hasInternal) return needs(book.internalMissing.length ? book.internalMissing : ["Recruitment time"]);
    return costOf(book, jobs.reduce((sum, job) => sum + job.internal, 0), jobs.length, book.internalMissing);
  }
  if (id === "external_recruitment_cost") {
    if (!book.hasExternal) return needs(book.externalMissing.length ? book.externalMissing : ["Recruitment expenses"]);
    return costOf(book, jobs.reduce((sum, job) => sum + job.total - job.internal, 0), jobs.length, book.externalMissing);
  }
  if (id === "cost_of_vacancy") {
    const assumption = configOn(ctx, "vacancy_assumption");
    if (!assumption.length) return needs(["Cost of a vacancy"]);
    const days = jobs.reduce((sum, job) => sum + job.vacancyDays, 0);
    if (!days) return result("waiting", { reason: "No requisition has been approved yet." });
    const rate = (level: string | null) => {
      const values = (assumption.find((item) => item.values.level === level) ?? assumption.find((item) => !item.values.level))?.values;
      return values ? Number(values.daily_contribution_loss) + Number(values.daily_cover_cost ?? 0) : null;
    };
    const priced = jobs.filter((job) => job.vacancyDays && rate(job.info.level) !== null);
    if (!priced.length) return needs(["Cost of a vacancy"]);
    const without = jobs.filter((job) => job.vacancyDays).length - priced.length;
    return result(without ? "partial" : "available", {
      value: round(priced.reduce((sum, job) => sum + job.vacancyDays * rate(job.info.level)!, 0)), sample_size: priced.length,
      missing: without ? ["Cost of a vacancy"] : [], reason: without ? `${without} requisition(s) have no approved loss for their job level.` : null,
    });
  }
  if (id === "agency_cost_per_hire") {
    const hired = jobs.reduce((sum, job) => sum + job.agencyJoiners, 0);
    const fees = jobs.reduce((sum, job) => sum + job.agencyFees, 0);
    const lacking = book.unlinkedAgencyFees ? [`Application named on ${book.unlinkedAgencyFees} agency fee(s)`] : [];
    if (hired) return costOf(book, fees / hired, hired, lacking, { numerator: fees, denominator: hired });
    return lacking.length && joined ? needs(lacking, "Record each agency fee against the person it hired.") : nobodyJoined("Nobody in this selection was hired through an agency.");
  }
  if (["cost_per_hire", "department_cost_per_hire", "sourcing_channel_cost_per_hire"].includes(id) && !joined) return nobodyJoined();
  if (!known) return needs(missing);
  if (id === "cost_per_hire" || id === "department_cost_per_hire") {
    const cost = total(jobs.filter((job) => job.joiners));
    return costOf(book, cost / joined, joined, missing, { numerator: cost, denominator: joined });
  }
  if (id === "budget_variance" || id === "budget_utilisation") {
    const funded = jobs.filter((job) => job.series.approved);
    if (!funded.length) return needs(["Approved recruitment budget"], "Add it under Expenses as an approved budget.");
    const budget = funded.reduce((sum, job) => sum + job.series.approved, 0);
    const actual = total(funded);
    const bare = jobs.filter((job) => job.active && !job.series.approved).length;
    return costOf(book, id === "budget_variance" ? actual - budget : (actual / budget) * 100, funded.length, missing, {
      numerator: actual, denominator: round(budget), reason: bare ? `${bare} requisition(s) with no approved budget are left out.` : undefined,
    });
  }
  if (id === "sourcing_channel_cost_per_hire") return costOf(book, total(jobs) / joined, joined, missing, { numerator: total(jobs), denominator: joined });
  return costOf(book, total(jobs), jobs.length, missing);
}

function channelCosts(book: Ledger, jobs = book.selected): Map<string, [number, number]> {
  const cost = new Map<string, number>();
  const joined = new Map<string, number>();
  const brought = new Map<string, number>();
  let loose = 0;
  for (const job of jobs) {
    for (const [channel, amount] of job.byChannel) if (channel === null) loose += amount; else cost.set(channel, (cost.get(channel) ?? 0) + amount);
    for (const [channel, n] of job.channelJoiners) joined.set(channel, (joined.get(channel) ?? 0) + n);
    for (const [channel, n] of job.channelApps) brought.set(channel, (brought.get(channel) ?? 0) + n);
  }
  const whole = [...brought.values()].reduce((a, b) => a + b, 0);
  for (const [channel, n] of brought) if (whole && n) cost.set(channel, (cost.get(channel) ?? 0) + (loose * n) / whole);
  if (loose && !whole) cost.set("Not tied to a channel", loose);
  return new Map([...new Set([...cost.keys(), ...joined.keys()])].map((channel) => [channel, [cost.get(channel) ?? 0, joined.get(channel) ?? 0]]));
}

/* Cards, segments and records ------------------------------------------------ */

interface Computed { metric: DictMetric; result: Result }

function compute(ctx: Ctx, metric: DictMetric): Result {
  if (metric.shape === "fixed") {
    return result(metric.status!, { reason: metric.reason, missing: metric.status === "needs_external_data" ? metric.inputs.map((input) => input.label) : [] });
  }
  if (metric.shape === "cost") return judgeCost(ctx, ledger(ctx), metric.id);
  const spec = SPECS[metric.id];
  return judge(ctx, metric, spec, spec.rows(ctx));
}

function card(ctx: Ctx, { metric, result: found }: Computed): MetricCard & { display: string } {
  const shown = found.status === "available" || found.status === "partial";
  return {
    id: metric.id,
    title: metric.title,
    unit: metric.unit,
    status: found.status as MetricCard["status"],
    value: shown ? found.value : null,
    display: shown ? found.text ?? display(metric.unit, found.value!, ctx.conventions.currency) : STATUS_DISPLAY[found.status],
    average: found.average,
    median: found.median,
    numerator: found.numerator,
    denominator: found.denominator,
    sample_size: found.sample_size,
    status_reason: found.reason,
    missing_inputs: found.missing,
    period: { since: ctx.filters.since, until: ctx.filters.until },
    last_updated: new Date(ctx.now).toISOString(),
    section: metric.section,
  };
}

const conventionsOut = (ctx: Ctx) => ({ ...ctx.conventions });

export function overview(ctx: Ctx): IntelligenceOverview {
  const cards = METRICS.map((metric) => card(ctx, { metric, result: compute(ctx, metric) }));
  return {
    sections: SECTIONS.map((section) => ({ ...section, metrics: cards.filter((one) => one.section === section.key) })),
    filters_applied: { ...ctx.filters },
    conventions: conventionsOut(ctx),
    computed_at: new Date(ctx.now).toISOString(),
  };
}

const JOB_SEGMENTS: Record<string, [string, (row: Row) => string]> = {
  department: ["Department", (row) => row.info.department ?? "No department"],
  business_unit: ["Business unit", (row) => row.info.business_unit ?? "No business unit"],
  location: ["Location", (row) => row.info.location ?? "No location"],
  level: ["Job level", (row) => row.info.level ?? "No level"],
  role_family: ["Role family", (row) => row.info.role_family ?? "No role family"],
  job: ["Requisition", (row) => row.info.title],
};
const RELATION_OF: Record<string, string> = Object.fromEntries(METRICS.map((metric) => [metric.id, metric.relation ?? ""]));
const EXTRA_SEGMENTS: Record<string, Record<string, [string, (row: Row) => string]>> = {
  slots: { status: ["Position status", (row) => `${S(row).status[0].toUpperCase()}${S(row).status.slice(1)}${S(row).reason ? `: ${S(row).reason}` : ""}`] },
  apps: { channel: ["Source channel", (row) => CHANNELS[A(row).channel] ?? A(row).channel], stakeholder: ["Recruiter", (row) => A(row).recruiter] },
  recruiters: { stakeholder: ["Recruiter", (row) => R(row).recruiter ?? "Not assigned"] },
  stages: { stage: ["Stage", (row) => STAGE_LABELS[row.stage as string] ?? String(row.stage)] },
  actions: {
    stakeholder: ["Stakeholder", (row) => `${T(row).owner} (${T(row).role_label})`],
    role: ["Stakeholder role", (row) => T(row).role_label],
    action: ["Action", (row) => T(row).label],
  },
  joiners: { window: ["Window", (row) => `Within ${row.window} days`] },
};
const segmentsOf = (metric: DictMetric) => ({ ...(EXTRA_SEGMENTS[RELATION_OF[metric.id]] ?? {}), ...JOB_SEGMENTS });

function relationSegments(ctx: Ctx, metric: DictMetric, spec: Spec, by: string) {
  const [, keyOf] = segmentsOf(metric)[by];
  const all = spec.rows(ctx);
  const groups = new Map<string, Row[]>();
  // The ageing of a period, and a stage's own rows, are grouped before the window applies.
  for (const row of all) groups.set(keyOf(row), [...(groups.get(keyOf(row)) ?? []), row]);
  return [...groups]
    .map(([label, rows]) => ({ label, rows, n: counted(ctx, spec, rows).length }))
    .filter((group) => group.n > 0)
    .sort((a, b) => b.n - a.n || a.label.localeCompare(b.label))
    .slice(0, 50)
    .flatMap(({ label, rows }) => {
      const found = judge(ctx, metric, spec, rows);
      if (metric.shape === "count" && spec.num && !found.value) return [];
      const shown = card(ctx, { metric, result: found });
      return [{ label, value: shown.value, display: shown.display, numerator: shown.numerator, denominator: shown.denominator, sample_size: shown.sample_size }];
    });
}

function delivery(ctx: Ctx, spec: Spec) {
  const rows = counted(ctx, spec, spec.rows(ctx)).map(A);
  const people = [...new Set(rows.map((row) => row.recruiter))].sort();
  const steps: [string, (list: AppRow[]) => number][] = [
    ["Assigned requisitions", (list) => new Set(list.map((row) => row.info.id)).size],
    ["Profiles reviewed", (list) => list.filter((row) => row.firstReview !== null).length],
    ["Shortlisted applications", (list) => list.filter((row) => row.shortlisted !== null).length],
    ["Interviewed applications", (list) => list.filter((row) => row.interviewed !== null).length],
    ["Offers sent", (list) => list.filter((row) => row.sent !== null).length],
    ["Joiners", (list) => list.filter((row) => row.joined !== null).length],
  ];
  return people.flatMap((who) => {
    const list = rows.filter((row) => row.recruiter === who);
    return steps.map(([name, count]) => ({ label: `${who}: ${name}`, value: count(list), display: trim(count(list)), numerator: null, denominator: null, sample_size: list.length }));
  });
}

function costSegments(ctx: Ctx, metric: DictMetric, book: Ledger) {
  const found = judgeCost(ctx, book, metric.id);
  if (found.value === null) return [];
  const currency = ctx.conventions.currency;
  const row = (label: string, value: number | null, sample: number, unit = "money", num: number | null = null, den: number | null = null) => ({
    label, value: round(value), display: value === null ? "N/A" : display(unit, value, currency), numerator: round(num), denominator: den, sample_size: sample,
  });
  const jobs = book.selected;
  if (metric.segment === "category") {
    const totals = new Map<string, number>();
    for (const job of jobs) for (const [category, amount] of Object.entries(job.byCategory)) if (category !== "internal") totals.set(category, (totals.get(category) ?? 0) + amount);
    return [...totals].sort((a, b) => b[1] - a[1]).map(([category, amount]) => row(EXPENSE_CATEGORIES[category] ?? (category === "job_portal" ? "Job portal" : category), amount, jobs.length));
  }
  if (metric.segment === "series") {
    const sum = (kind: string) => jobs.reduce((total, job) => total + (job.series[kind] ?? 0), 0);
    return [row("Planned", sum("planned"), jobs.length), row("Approved budget", sum("approved"), jobs.length), row("Committed", sum("committed"), jobs.length), row("Actual", jobs.reduce((t, job) => t + job.total, 0), jobs.length)];
  }
  if (metric.segment === "channel") {
    return [...channelCosts(book)].sort((a, b) => b[1][0] - a[1][0]).map(([channel, [cost, joined]]) =>
      metric.id === "sourcing_channel_cost_per_hire"
        ? row(CHANNELS[channel] ?? channel, joined ? cost / joined : null, joined, "money", cost, joined)
        : row(CHANNELS[channel] ?? channel, cost, joined));
  }
  if (metric.segment === "job") {
    return jobs.filter((job) => job.series.approved).map((job) => row(job.info.title, (job.total / job.series.approved) * 100, 1, "percent", job.total, round(job.series.approved)));
  }
  const groups = new Map<string, JobCost[]>();
  for (const job of jobs) groups.set(job.info.department ?? "No department", [...(groups.get(job.info.department ?? "No department") ?? []), job]);
  return [...groups].map(([label, list]) => {
    const part = judgeCost(ctx, book, metric.id, list);
    return row(label, part.value as number | null, part.sample_size, metric.unit, part.numerator, part.denominator);
  });
}

function costRecords(ctx: Ctx, metric: DictMetric, book: Ledger) {
  const currency = ctx.conventions.currency;
  const list = book.selected.map((job) => {
    const amount = metric.id === "internal_recruitment_cost" ? job.internal : metric.id === "external_recruitment_cost" ? job.total - job.internal : job.total;
    const parts = [money(amount, currency), job.joiners ? `${job.joiners} joined` : null, job.series.approved ? `approved budget ${money(job.series.approved, currency)}` : null];
    return { job_id: job.info.id, job_title: job.info.title, label: job.info.title, detail: parts.filter(Boolean).join(", "), at: job.info.req.approved_at ? dayOf(job.info.approvedAt!) : null };
  });
  return { records: list, total: list.length };
}

function records(ctx: Ctx, metric: DictMetric, spec: Spec) {
  const graded = ["analyses", "parameters", "predictions"].includes(RELATION_OF[metric.id]);
  const mayName = holds(ctx.me, graded ? "view_candidate_reports" : "view_review_screen");
  let rows = counted(ctx, spec, spec.rows(ctx));
  if (metric.shape === "duration") rows = rows.filter((row) => spec.start!(row) !== null && spec.end!(row, ctx) !== null);
  else if (metric.shape === "count" && spec.num) rows = rows.filter((row) => spec.num!(row, ctx));
  else if (metric.shape === "ratio" && spec.den) rows = rows.filter((row) => spec.den!(row) > 0);
  const at = (row: Row) => spec.period?.(row) ?? (T(row).started !== undefined && RELATION_OF[metric.id] === "actions" ? d(T(row).started) : row.info.approvedAt === null ? null : dayOf(row.info.approvedAt));
  const sorted = rows.map((row) => ({ row, at: at(row) })).sort((a, b) => (b.at ?? "").localeCompare(a.at ?? "") || a.row.info.id.localeCompare(b.row.info.id));
  const out = sorted.slice(0, 100).map(({ row, at: when }) => {
    const parts: string[] = [];
    const state = spec.state?.(row);
    if (state) parts.push(state);
    if (metric.shape === "ratio" && !spec.den) parts.push(spec.num!(row, ctx) ? metric.words[0] : metric.words[1]);
    else if (metric.shape === "ratio") parts.push(`${trim(Number(spec.num!(row, ctx)))} of ${trim(spec.den!(row))}`);
    else if (metric.shape === "duration") {
      const length = span(ctx, spec.start!(row)!, spec.end!(row, ctx)!, metric.unit);
      parts.push(length < 0 ? "Left out: the end is before the start" : display(metric.unit, Math.round(length * 100) / 100, ""));
    } else if (metric.shape === "sum") {
      const value = Number(spec.num!(row, ctx));
      parts.push(metric.id === "demand_change" ? `${value >= 0 ? "+" : ""}${value}` : trim(value));
    }
    if (RELATION_OF[metric.id] === "actions") {
      if (T(row).due !== null) parts.push(`due ${dayOf(T(row).due!)}`);
      if (T(row).ended !== null) parts.push(`ended ${dayOf(T(row).ended!)}`);
    }
    const label = spec.label?.(row, ctx) ?? (mayName ? String(row.name ?? "Application") : "Application");
    return { job_id: row.info.id, job_title: row.info.title, label, detail: parts.join(", "), at: when };
  });
  return { records: out, total: rows.length };
}

function target(ctx: Ctx, metric: DictMetric) {
  const stated = configOn(ctx, "metric_target").find((item) => item.values.metric_id === metric.id);
  if (stated) return { value: Number(stated.values.value), source: String(stated.values.source), effective_from: stated.effective_from };
  if (metric.id === "time_to_fill") {
    const fit = configOn(ctx, "time_target").find((item) => [undefined, null, ctx.filters.level].includes(item.values.level as string) && [undefined, null, ctx.filters.role_family].includes(item.values.role_family as string));
    if (fit) return { value: Number(fit.values.days), source: "Time to fill targets", effective_from: fit.effective_from };
  }
  return null;
}

function conventionsRules(ctx: Ctx, metric: DictMetric): string[] {
  const rules: string[] = [];
  if (metric.unit === "days" || metric.unit === "hours") {
    rules.push(ctx.conventions.day_basis === "business" ? "Counts business days, Monday to Friday; public holidays are counted." : "Counts calendar days.");
  }
  if (metric.unit === "money" || metric.shape === "cost") {
    rules.push(`Amounts are in ${ctx.conventions.currency}, ${ctx.conventions.tax_basis === "inclusive" ? "including" : "excluding"} recoverable tax.`);
  }
  if (metric.shape === "ratio" || metric.shape === "cost") rules.push("With nothing to divide by, the measure does not apply; it is never shown as zero.");
  rules.push(`Dates follow the ${ctx.conventions.timezone} timezone. Only jobs you may see are counted.`);
  return rules;
}

export function detail(ctx: Ctx, id: string, segmentBy: string | null): MetricDetail {
  const metric = METRICS.find((item) => item.id === id);
  if (!metric) throw refuse(404, "Unknown measure");
  let segments: MetricDetail["segments"] = [];
  let found: Result;
  let list: { records: MetricDetail["records"]; total: number } = { records: [], total: 0 };
  let options: Record<string, string> = {};
  let by = segmentBy || metric.segment;
  if (metric.shape === "cost") {
    const book = ledger(ctx);
    found = judgeCost(ctx, book, metric.id);
    segments = costSegments(ctx, metric, book);
    list = costRecords(ctx, metric, book);
    by = metric.segment;
  } else if (metric.shape !== "fixed") {
    const spec = SPECS[metric.id];
    found = judge(ctx, metric, spec, spec.rows(ctx));
    if (metric.shape === "words") {
      const rows = counted(ctx, spec, spec.rows(ctx));
      const words = new Map<string, number>();
      for (const row of rows) words.set(spec.word!(row), (words.get(spec.word!(row)) ?? 0) + 1);
      segments = [...words].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([word, n]) => ({ label: word, value: n, display: String(n), numerator: n, denominator: found.sample_size, sample_size: found.sample_size }));
      by = "word";
    } else if (metric.id === "recruiter_delivery" && by === "stakeholder") {
      segments = delivery(ctx, spec);
    } else {
      options = Object.fromEntries(Object.entries(segmentsOf(metric)).map(([key, [label]]) => [key, label]));
      if (!(by in options)) by = metric.segment;
      segments = relationSegments(ctx, metric, spec, by);
    }
    list = records(ctx, metric, spec);
  } else {
    found = compute(ctx, metric);
  }
  const present = (input: DictMetric["inputs"][number]) =>
    input.kind ? configOn(ctx, input.kind).length > 0 : !found.missing.includes(input.label) && !["waiting", "needs_external_data", "not_measurable"].includes(found.status);
  return {
    ...card(ctx, { metric, result: found }),
    definition: metric.definition,
    purpose: metric.purpose,
    formula: metric.formula,
    required_inputs: metric.inputs.map((input) => ({ label: input.label, source: input.source, entered_by: input.entered_by, present: present(input) })),
    calculation_rules: [...metric.rules, ...conventionsRules(ctx, metric)],
    evidence: { numerator: found.numerator, denominator: found.denominator, sample_size: found.sample_size },
    segments,
    segment_by: by,
    segment_options: Object.entries(options).map(([value, label]) => ({ value, label })),
    records: list.records,
    records_total: list.total,
    target: target(ctx, metric),
    calculation_version: CALCULATION_VERSION,
    ...({ conventions: conventionsOut(ctx), filters_applied: { ...ctx.filters } } as object),
  };
}

export function filterChoices(ctx: Ctx): FilterChoices {
  const choices = (pick: (info: JobInfo) => [string | null, string | null]) => {
    const found = new Map<string, string>();
    for (const info of ctx.visible) {
      const [value, label] = pick(info);
      if (value !== null && label !== null) found.set(value, label);
    }
    return [...found].map(([value, label]) => ({ value, label })).sort((a, b) => a.label.toLowerCase().localeCompare(b.label.toLowerCase()));
  };
  return {
    departments: choices((info) => [info.department, info.department]),
    locations: choices((info) => [info.location, info.location]),
    levels: choices((info) => [info.level, info.level]),
    role_families: choices((info) => [info.role_family, info.role_family]),
    business_units: choices((info) => [info.business_unit, info.business_unit]),
    jobs: choices((info) => [info.id, info.title]),
  };
}

/* Central HR Configuration --------------------------------------------------- */

const FIELD_KINDS = new Map(KINDS.map((kind) => [kind.kind, kind]));

function summary(kind: DictKind, values: Record<string, unknown>): string {
  return kind.fields.flatMap((field) => {
    const value = values[field.key];
    if (value === null || value === undefined) return [];
    const labels = new Map((field.options ?? []).map((option) => [option.value, option.label]));
    if (field.type === "money") return [money(Number(value), String(values.currency ?? "INR"))];
    if (field.type === "percent") return [`${value}%`];
    if (field.type === "number") return [`${field.label}: ${value}`];
    if (Array.isArray(value)) return [value.map((one) => labels.get(String(one)) ?? one).join(", ")];
    return [labels.get(String(value)) ?? String(value)];
  }).join(", ");
}

const statusOf = (item: Pick<StoredItem, "effective_from" | "effective_to">, today: string): StoredItem["status"] =>
  onDay(item as StoredItem, today) ? "current" : item.effective_from > today ? "scheduled" : "ended";

export function configuration(ctx: Ctx) {
  const canEdit = holds(ctx.me, "manage_intelligence_configuration");
  return {
    kinds: KINDS.map((kind) => {
      const items = ctx.config.filter((item) => item.kind === kind.kind).sort((a, b) => b.effective_from.localeCompare(a.effective_from) || b.created_at.localeCompare(a.created_at));
      const missing = !items.some((item) => onDay(item, ctx.today));
      return {
        kind: kind.kind, label: kind.label, description: kind.description, fields: kind.fields, period_required: kind.period_required,
        items: canEdit ? items.map(({ company_id: _company, scope_key: _scope, ...item }) => ({ ...item, status: statusOf(item, ctx.today) })) : [],
        missing, missing_reason: missing ? kind.missing_reason : null, unlocks: kind.unlocks,
      };
    }),
    conventions: conventionsOut(ctx),
    currency: ctx.conventions.currency,
    can_edit: canEdit,
  };
}

function cleanValues(kind: DictKind, values: Record<string, unknown>, currency: string): Record<string, unknown> {
  const known = new Set(kind.fields.map((field) => field.key));
  const money = kind.fields.some((field) => field.type === "money");
  const extra = Object.keys(values).filter((key) => !known.has(key) && !(money && key === "currency"));
  if (extra.length) throw refuse(422, `Unknown field: ${extra.sort().join(", ")}.`);
  const cleaned: Record<string, unknown> = {};
  for (const field of kind.fields) {
    if (field.show_if && values[field.show_if.field] !== field.show_if.equals) continue;
    const value = values[field.key];
    if (value === null || value === undefined || value === "" || (Array.isArray(value) && !value.length)) {
      if (field.required) throw refuse(422, `Fill in: ${field.label}.`);
      continue;
    }
    const choices = (field.options ?? []).map((option) => option.value);
    if (["number", "money", "percent"].includes(field.type)) {
      const number = typeof value === "boolean" ? NaN : Number(value);
      if (!Number.isFinite(number)) throw refuse(422, `${field.label} must be a number.`);
      if (number < 0) throw refuse(422, `${field.label} cannot be negative.`);
      if (field.type === "number" && field.key !== "value" && !Number.isInteger(number)) throw refuse(422, `${field.label} must be a whole number.`);
      if (field.type === "percent" && number > 100) throw refuse(422, `${field.label} cannot be above 100 percent.`);
      cleaned[field.key] = number;
    } else if (field.type === "select") {
      if (!choices.includes(String(value))) throw refuse(422, `${field.label}: choose one of the listed values.`);
      cleaned[field.key] = value;
    } else if (field.type === "multi_select") {
      if (!Array.isArray(value) || value.some((one) => !choices.includes(String(one)))) throw refuse(422, `${field.label}: choose at least one of the listed values.`);
      cleaned[field.key] = choices.filter((choice) => value.includes(choice));
    } else {
      cleaned[field.key] = String(value).trim();
    }
  }
  if (money) {
    if (![undefined, null, "", currency].includes(values.currency as string)) throw refuse(422, `Amounts are kept in ${currency}, your reporting currency.`);
    cleaned.currency = currency;
  }
  if (kind.kind === "reporting_conventions") {
    cleaned.currency = String(cleaned.currency).toUpperCase();
    if (!/^[A-Z]{3}$/.test(String(cleaned.currency))) throw refuse(422, "Currency is three letters, for example INR.");
    if (Number(cleaned.financial_year_start) < 1 || Number(cleaned.financial_year_start) > 12) throw refuse(422, "The financial year starts in a month from 1 to 12.");
    if (!/^[A-Za-z]+\/[A-Za-z_]+$/.test(String(cleaned.timezone)) && cleaned.timezone !== "UTC") throw refuse(422, "Choose a timezone name such as Asia/Kolkata.");
  } else if (kind.kind === "outcome_window") {
    const days = [...new Set(String(cleaned.days).split(",").map((part) => Number(part.trim())).filter((part) => !Number.isNaN(part)))].sort((a, b) => a - b);
    if (!days.length || days[0] < 1 || days[days.length - 1] > 730 || days.some((one) => !Number.isInteger(one))) throw refuse(422, "Give each window as days from 1 to 730.");
    cleaned.days = days.join(", ");
  } else if (kind.kind === "priority_values") {
    const names = [...new Set(String(cleaned.names).split(",").map((part) => part.trim()).filter(Boolean))];
    if (names.length < 2 || names.length > 10 || names.some((name) => name.length > 40)) throw refuse(422, "Give between two and ten short priorities.");
    cleaned.names = names.join(", ");
  } else if (["days", "hours", "units"].some((key) => key in cleaned && Number(cleaned[key]) < 1)) {
    throw refuse(422, "Give a number of one or more.");
  }
  return cleaned;
}

const requireManager = (me: StaffMember) => {
  if (!holds(me, "manage_intelligence_configuration")) throw refuse(403, "Missing capability: manage_intelligence_configuration");
  if (me.role === "functional_head") throw refuse(403, "This view covers the whole company, so it is not available to an account limited to one department.");
};

export function addConfiguration(state: DemoState, me: StaffMember, body: { kind?: string; values?: Record<string, unknown>; effective_from?: string; effective_to?: string | null }): void {
  requireManager(me);
  const kind = FIELD_KINDS.get(String(body.kind));
  if (!kind) throw refuse(422, "Unknown configuration kind.");
  const from = body.effective_from ?? "";
  const to = body.effective_to || null;
  if (!DATE.test(from) || (to !== null && !DATE.test(to))) throw refuse(422, "Input should be a valid date.");
  if (to !== null && to < from) throw refuse(422, "The end date is before the start date.");
  if (kind.period_required && to === null) throw refuse(422, "Give the end date of the period this amount covers.");
  const ctx = context(state, me);
  const values = cleanValues(kind, body.values ?? {}, ctx.conventions.currency);
  if (kind.kind === "reporting_conventions") {
    const stated = new Set(ctx.config.filter((item) => item.kind !== "reporting_conventions" && item.values.currency).map((item) => String(item.values.currency)));
    ctx.store.expenses.filter((item) => item.company_id === me.companyId && item.voided_at === null).forEach((item) => stated.add(item.currency));
    if ([...stated].some((currency) => currency !== values.currency)) throw refuse(409, "Amounts are already recorded in another currency, so it cannot change now.");
  }
  const scope = kind.scope.map((key) => String(values[key] ?? "").toLowerCase()).join(" | ");
  update((draft) => {
    const store = writable(draft);
    const today = dayOf(Date.now());
    for (const item of store.items) {
      if (item.company_id !== me.companyId || item.kind !== kind.kind || item.scope_key !== scope) continue;
      if (item.effective_from > from) {
        if (to === null || to >= item.effective_from) {
          throw refuse(409, `A later entry already starts on ${item.effective_from}. End this one before that date, or start it later.`);
        }
      } else if (item.effective_to === null || item.effective_to >= from) {
        item.effective_to = dayOf(Date.parse(`${from}T06:30:00Z`) - DAY);
        item.status = statusOf(item, today);
      }
    }
    const added: StoredItem = {
      id: `cfg-${crypto.randomUUID()}`, company_id: me.companyId, kind: kind.kind, scope_key: scope, values,
      summary: summary(kind, values), effective_from: from, effective_to: to, status: "current", created_by_name: me.name, created_at: new Date().toISOString(),
    };
    added.status = statusOf(added, today);
    store.items.push(added);
  });
}

export function endConfiguration(state: DemoState, me: StaffMember, id: string, on: string | undefined): void {
  requireManager(me);
  if (!on || !DATE.test(on)) throw refuse(422, "Input should be a valid date.");
  const item = storeOf(state).items.find((one) => one.id === id && one.company_id === me.companyId);
  if (!item) throw refuse(404, "Configuration entry not found");
  if (on < dayOf(Date.parse(`${item.effective_from}T06:30:00Z`) - DAY)) throw refuse(422, "The end date is before the start date.");
  if (item.effective_to !== null && on > item.effective_to) throw refuse(409, "This entry has already ended. Add a new one instead.");
  update((draft) => {
    const stored = writable(draft).items.find((one) => one.id === id)!;
    stored.effective_to = on;
    stored.status = statusOf(stored, dayOf(Date.now()));
  });
}

/* Expenses ------------------------------------------------------------------- */

function hired(ctx: Ctx) {
  return ctx.visible.flatMap((info) => appsOfJob(ctx, info).filter((app) => app.accepted || app.joined).map((app) => ({ value: app.link_id, label: `${app.name}, ${info.title}` })));
}

export function expenses(ctx: Ctx): Expenses & { currency: string; can_edit: boolean } {
  const canEdit = holds(ctx.me, "manage_intelligence_configuration");
  const visible = new Set(ctx.visible.map((info) => info.id));
  const fields: FormFieldSpec[] = canEdit
    ? EXPENSE_FIELDS.map((field) => (field.key === "job_id" ? { ...field, options: filterChoices(ctx).jobs } : field.key === "link_id" ? { ...field, options: hired(ctx) } : field))
    : [];
  const items = ctx.store.expenses
    .filter((item) => item.company_id === ctx.companyId && ((item.job_id !== null && visible.has(item.job_id)) || (item.job_id === null && canEdit)))
    .sort((a, b) => b.spent_on.localeCompare(a.spent_on) || b.created_at.localeCompare(a.created_at))
    .slice(0, 500)
    .map(({ company_id: _company, ...item }) => item);
  return { fields, items, currency: ctx.conventions.currency, can_edit: canEdit };
}

export function addExpense(state: DemoState, me: StaffMember, body: Record<string, unknown>): void {
  requireManager(me);
  const ctx = context(state, me);
  const text = (key: string, max: number) => {
    const value = body[key];
    if (value === null || value === undefined || value === "") return null;
    if (String(value).length > max) throw refuse(422, `${key} is too long.`);
    return String(value).trim() || null;
  };
  const kind = String(body.kind ?? "");
  const category = String(body.category ?? "");
  if (!(kind in EXPENSE_KINDS)) throw refuse(422, "This is: choose one of the listed values.");
  if (!(category in EXPENSE_CATEGORIES)) throw refuse(422, "Category: choose one of the listed values.");
  const amount = Number(body.amount);
  if (!Number.isFinite(amount) || amount <= 0) throw refuse(422, "The amount must be more than zero.");
  const spent = String(body.spent_on ?? "");
  if (!DATE.test(spent)) throw refuse(422, "Input should be a valid date.");
  const jobId = text("job_id", 100);
  const linkId = text("link_id", 100);
  const channel = text("channel", 40);
  const method = text("allocation_method", 40);
  if (channel !== null && !(channel in CHANNELS)) throw refuse(422, "Sourcing channel: choose one of the listed values.");
  if (method !== null && !(method in ALLOCATION_METHODS)) throw refuse(422, "How is it shared between jobs?: choose one of the listed values.");
  const job = jobId === null ? null : ctx.visible.find((info) => info.id === jobId);
  if (jobId !== null && !job) throw refuse(404, "Job not found");
  if (jobId === null) {
    if (kind !== "actual" || category !== "other") throw refuse(422, "Choose the job. Portals, shared advertising and package prices belong in Configuration.");
    if (method === null) throw refuse(422, "Choose how this shared expense is divided between jobs.");
  } else if (method !== null) throw refuse(422, "An expense for one job is not divided between jobs.");
  const evidence = text("evidence_reference", 255);
  if (kind === "actual" && evidence === null) throw refuse(422, "Give the invoice or reference that shows this was spent.");
  if (kind === "actual" && spent > ctx.today) throw refuse(422, "An actual expense cannot be dated in the future.");
  if (linkId !== null && (!job || !appsOfJob(ctx, job).some((app) => app.link_id === linkId))) throw refuse(422, "That application is not on the chosen job.");
  update((draft) => {
    writable(draft).expenses.unshift({
      id: `exp-${crypto.randomUUID()}`, company_id: me.companyId, kind, kind_label: EXPENSE_KINDS[kind], category, category_label: EXPENSE_CATEGORIES[category],
      amount, currency: ctx.conventions.currency, amount_display: money(amount, ctx.conventions.currency), spent_on: spent,
      job_id: jobId, job_title: job?.title ?? null, link_id: linkId, channel, allocation_method: method,
      vendor: text("vendor", 255), description: text("description", 1000), evidence_reference: evidence,
      created_by_name: me.name, created_at: new Date().toISOString(), voided_at: null, void_reason: null,
    });
  });
}

export function voidExpense(state: DemoState, me: StaffMember, id: string, reason: unknown): void {
  requireManager(me);
  const why = typeof reason === "string" ? reason.trim() : "";
  if (!why || why.length > 1000) throw refuse(422, "Give the reason, in up to 1,000 characters.");
  const found = storeOf(state).expenses.find((item) => item.id === id && item.company_id === me.companyId && item.voided_at === null);
  if (!found) throw refuse(404, "Expense not found");
  update((draft) => {
    Object.assign(writable(draft).expenses.find((item) => item.id === id)!, { voided_at: new Date().toISOString(), void_reason: why });
  });
}

/* A job's requisition -------------------------------------------------------- */

const MONEY_FACTS = ["advertising_allocation", "assessment_cost", "bgv_cost", "referral_incentive", "other_expense_amount"];
const FACT_LABELS: Record<string, [string, StoredChange["change_type"]]> = {
  business_unit: ["Business unit", "other"], role_family: ["Role family", "other"], positions: ["Approved positions", "material"],
  priority: ["Hiring priority", "other"], demand_type: ["New position or replacement", "other"], target_joining_date: ["Target joining date", "other"],
  target_days_to_fill: ["Target days to fill", "other"],
};
const factText = (key: string, value: unknown) =>
  value === null || value === undefined ? null : key === "demand_type" ? (value === "new" ? "New position" : "Replacement") : String(value);

const priorities = (ctx: Ctx) => {
  const item = configOn(ctx, "priority_values")[0];
  return item ? String(item.values.names).split(",").map((name) => name.trim()).filter(Boolean) : [...DEFAULT_PRIORITIES];
};
export const requisitionOptions = (ctx: Ctx) => ({ priorities: priorities(ctx), channels: Object.entries(CHANNELS).map(([value, label]) => ({ value, label })) });

function visibleJob(ctx: Ctx, jobId: string): JobInfo {
  const info = ctx.visible.find((one) => one.id === jobId);
  if (!info) throw refuse(404, "Job not found");
  return info;
}

const mayEditRequisition = (me: StaffMember, info: JobInfo) =>
  holds(me, "manage_intelligence_configuration") || (info.approvedAt === null && holds(me, "edit_job_description"));

export function requisition(ctx: Ctx, jobId: string) {
  const info = visibleJob(ctx, jobId);
  const canEdit = mayEditRequisition(ctx.me, info);
  const showCost = canEdit || holds(ctx.me, "view_intelligence_dashboards");
  const facts = { ...NO_REQUISITION().facts, ...info.req.facts } as Record<string, unknown>;
  if (!showCost) for (const key of [...MONEY_FACTS, "agency_fee_terms", "other_expense_note"]) facts[key] = null;
  for (const key of Object.keys(NO_REQUISITION_FACTS)) if (!(key in facts)) facts[key] = NO_REQUISITION_FACTS[key];
  return {
    job_id: info.id,
    job_title: info.title,
    department: info.department,
    level: info.level,
    location: info.location,
    requisition: facts,
    approved_at: info.req.approved_at,
    approval_source: info.req.approval_source,
    approval_required: info.req.approval_required,
    can_enter_approval_date: info.req.legacy,
    owners: owners(ctx, info),
    completeness: completeness(ctx, info),
    slots: slotsOfJob(ctx, info).map(({ id, number, status, reason, joined_on, changed_at }) => ({ id, number, status, reason, joined_on, changed_at })),
    changes: [...(ctx.store.changes[info.id] ?? [])].sort((a, b) => b.changed_at.localeCompare(a.changed_at)).map((change) => ({ ...change, material: change.change_type === "material" })),
    ...requisitionOptions(ctx),
    currency: ctx.conventions.currency,
    can_edit: canEdit,
  };
}

const NO_REQUISITION_FACTS: Record<string, unknown> = {
  business_unit: null, role_family: null, positions: null, priority: null, approval_date: null, target_joining_date: null, target_days_to_fill: null,
  demand_type: null, replacement_reference: null, planned_channels: [], agency_involved: null, agency_fee_terms: null, advertising_allocation: null,
  assessment_cost: null, bgv_cost: null, referral_incentive: null, other_expense_amount: null, other_expense_note: null,
};

/** The facts a requisition accepts, cleaned as the server cleans them. */
function cleanFacts(body: Record<string, unknown>): Record<string, unknown> {
  const sent: Record<string, unknown> = {};
  for (const [key, raw] of Object.entries(body)) {
    if (key === "change_reason") continue;
    if (!(key in NO_REQUISITION_FACTS)) throw refuse(422, `Unknown field: ${key}.`);
    let value = typeof raw === "string" ? raw.replaceAll("\u2014", "-").trim() || null : raw;
    if (["positions", "target_days_to_fill"].includes(key) && value !== null) {
      value = Number(value);
      if (!Number.isInteger(value) || (value as number) < 1) throw refuse(422, "Give a whole number of one or more.");
    }
    if (MONEY_FACTS.includes(key) && value !== null) {
      value = Number(value);
      if (!Number.isFinite(value) || (value as number) < 0) throw refuse(422, "Give an amount of zero or more.");
    }
    if (key === "demand_type" && value !== null && value !== "new" && value !== "replacement") throw refuse(422, "Choose a new position or a replacement.");
    if (key === "planned_channels") {
      const list = Array.isArray(value) ? value.map(String) : [];
      if (list.some((item) => !(item in CHANNELS))) throw refuse(422, "Choose planned channels from the list.");
      value = Object.keys(CHANNELS).filter((item) => list.includes(item));
    }
    if (["target_joining_date", "approval_date"].includes(key) && value !== null && !DATE.test(String(value))) throw refuse(422, "Input should be a valid date.");
    sent[key] = value;
  }
  return sent;
}

/** Store a job's requisition facts: the job form's half and the requisition panel's. */
export function saveRequisition(draft: DemoState, me: StaffMember, jobId: string, body: Record<string, unknown>): void {
  const ctx = context(draft, me);
  const info = ctx.visible.find((one) => one.id === jobId) ?? jobInfo(draft, ctx.store, draft.jobs.find((job) => job.id === jobId)!);
  const sent = cleanFacts(body);
  const options = priorities(ctx);
  if (sent.priority != null && sent.priority !== info.req.facts.priority && !options.includes(String(sent.priority))) {
    throw refuse(422, `Choose a priority: ${options.join(", ")}.`);
  }
  const approved = info.approvedAt !== null;
  const reason = typeof body.change_reason === "string" ? body.change_reason.trim() || null : null;
  const store = writable(draft);
  const stored = (store.requisitions[jobId] ??= structuredClone(info.req));
  if (sent.approval_date != null && sent.approval_date !== stored.facts.approval_date) {
    if (!stored.legacy) throw refuse(422, "The approval date is recorded when the requisition is approved.");
    stored.approved_at = `${sent.approval_date}T06:30:00.000Z`;
    stored.approval_source = "hr_entered";
  }
  if (approved && sent.positions != null && sent.positions !== stored.facts.positions) {
    const filled = slotsOfJob(ctx, info).filter((slot) => slot.status === "filled").length;
    if ((sent.positions as number) < filled) throw refuse(409, `${filled} positions are already filled, so the count cannot go below that.`);
  }
  if (approved) {
    for (const [key, [label, type]] of Object.entries(FACT_LABELS)) {
      const before = factText(key, stored.facts[key]);
      if (!(key in sent) || before === null || before === factText(key, sent[key])) continue;
      (store.changes[jobId] ??= []).push({ field: key, field_label: label, change_type: type, from: before, to: factText(key, sent[key]), reason, changed_by_name: me.name, changed_at: new Date().toISOString() });
    }
  }
  Object.assign(stored.facts, sent);
  // The default target applies when HR left the job's own empty.
  if (stored.facts.target_days_to_fill == null) {
    const fit = configOn(ctx, "time_target").find((item) => item.values.level === info.level) ?? configOn(ctx, "time_target").find((item) => !item.values.level);
    if (fit) stored.facts.target_days_to_fill = Number(fit.values.days);
  }
  if (!approved && stored.original_positions === null) stored.original_positions = (stored.facts.positions as number | null) ?? null;
}

export function putRequisition(state: DemoState, me: StaffMember, jobId: string, body: Record<string, unknown>) {
  if (!holds(me, "view_company_jobs")) throw refuse(403, "Missing capability: view_company_jobs");
  const info = visibleJob(context(state, me), jobId);
  if (!mayEditRequisition(me, info)) throw refuse(403, "Only HR may change an approved requisition");
  update((draft) => saveRequisition(draft, me, jobId, body));
}

export function endSlot(state: DemoState, me: StaffMember, jobId: string, slotId: string, act: string, reason: unknown): void {
  requireManager(me);
  if (act !== "cancel" && act !== "close") throw refuse(422, "Input should be 'cancel' or 'close'.");
  const why = typeof reason === "string" ? reason.trim() : "";
  if (!why) throw refuse(422, "Give the reason.");
  const ctx = context(state, me);
  const info = visibleJob(ctx, jobId);
  const slot = slotsOfJob(ctx, info).find((one) => one.id === slotId);
  if (!slot) throw refuse(404, "Position not found");
  if (slot.status !== "open") throw refuse(409, `This position is already ${slot.status}.`);
  update((draft) => {
    const store = writable(draft);
    const status = act === "cancel" ? "cancelled" : "closed";
    store.slotEnds[slotId] = { status, reason: why, at: new Date().toISOString() };
    const stored = (store.requisitions[jobId] ??= structuredClone(info.req));
    if (status === "cancelled" && typeof stored.facts.positions === "number") {
      (store.changes[jobId] ??= []).push({
        field: "positions", field_label: "Approved positions", change_type: "material", from: String(stored.facts.positions), to: String(stored.facts.positions - 1),
        reason: why, changed_by_name: me.name, changed_at: new Date().toISOString(),
      });
      stored.facts.positions -= 1;
    }
  });
}

/* Offers and outcomes -------------------------------------------------------- */

function applicationFor(ctx: Ctx, linkId: string): { application: Application; info: JobInfo } {
  const application = ctx.state.applications.find((one) => one.id === linkId);
  const info = application && ctx.visible.find((one) => one.id === application.jobId);
  if (!application || !info) throw refuse(404, "Application not found");
  return { application, info };
}

export function offerOf(state: DemoState, linkId: string) {
  const offer = storeOf(state).offers[linkId];
  const outcome = storeOf(state).outcomes[linkId];
  return {
    link_id: linkId, sent_at: offer?.sent_at ?? null, accepted_on: offer?.accepted_on ?? null, declined_on: offer?.declined_on ?? null,
    withdrawn_on: offer?.withdrawn_on ?? null, joined_on: offer?.joined_on ?? null, reason: offer?.reason ?? null,
    exited_on: outcome?.exited_on ?? null, observed_on: outcome?.observed_on ?? null,
  };
}

export function recordOffer(state: DemoState, me: StaffMember, linkId: string, body: { event?: string; on?: string; reason?: string | null }) {
  if (!holds(me, "decide_profile")) throw refuse(403, "Missing capability: decide_profile");
  const ctx = context(state, me);
  const { application, info } = applicationFor(ctx, linkId);
  const event = String(body.event);
  if (!["accepted", "declined", "withdrawn", "joined"].includes(event)) throw refuse(422, "Input should be 'accepted', 'declined', 'withdrawn' or 'joined'.");
  if (event === "joined" && !holds(me, "update_pipeline_status")) throw refuse(403, "Missing capability: update_pipeline_status");
  const on = String(body.on ?? "");
  if (!DATE.test(on)) throw refuse(422, "Input should be a valid date.");
  if (on > ctx.today) throw refuse(409, "The date cannot be in the future.");
  const known = ctx.store.offers[linkId];
  if (known?.joined_on) throw refuse(409, "This candidate has already joined.");
  // An offer is sent when the application reaches the offer stage; the demo's
  // last recorded step stands in for that moment.
  const sent = known?.sent_at ?? liveApp(ctx, info, application).sent ?? Date.parse(application.history.at(-1)?.at ?? application.appliedAt);
  const sentAt = typeof sent === "number" ? new Date(sent).toISOString() : sent;
  if (on < dayOf(Date.parse(sentAt))) throw refuse(409, "The date is before the offer was sent.");
  const reason = typeof body.reason === "string" ? body.reason.trim() || null : null;
  update((draft) => {
    const store = writable(draft);
    const offer = (store.offers[linkId] ??= { sent_at: sentAt, accepted_on: null, declined_on: null, withdrawn_on: null, joined_on: null, reason: null });
    if (event === "accepted") Object.assign(offer, { accepted_on: on, declined_on: null, withdrawn_on: null, reason });
    if (event === "declined") Object.assign(offer, { declined_on: on, withdrawn_on: null, reason });
    if (event === "withdrawn") Object.assign(offer, { withdrawn_on: on, declined_on: null, reason });
    if (event === "joined") {
      offer.joined_on = on;
      // The same move as "Move to Joined" on the pipeline: closed as selected, with its email.
      moveStage(draft, linkId, "Closed", "Selected");
      (draft.hiring.statuses ??= {})[linkId] = "joined";
      ((draft.hiring.moves ??= {})[linkId] ??= []).push({ status: "joined", at: new Date().toISOString(), remarks: reason, by: me.name });
    }
  });
  return offerOf(getState(), linkId);
}

export function recordOutcome(state: DemoState, me: StaffMember, linkId: string, body: { exited_on?: string | null; source?: string; note?: string | null }) {
  requireManager(me);
  const ctx = context(state, me);
  applicationFor(ctx, linkId);
  const offer = ctx.store.offers[linkId];
  if (!offer?.joined_on) throw refuse(409, "This candidate has not joined.");
  const exited = body.exited_on || null;
  if (exited !== null && (!DATE.test(exited) || exited < offer.joined_on || exited > ctx.today)) throw refuse(409, "The exit date must be between the joining date and today.");
  const source = typeof body.source === "string" ? body.source.trim() : "";
  if (!source) throw refuse(422, "Say where this is recorded.");
  update((draft) => {
    writable(draft).outcomes[linkId] = { exited_on: exited, observed_on: ctx.today, source };
  });
  return offerOf(getState(), linkId);
}

/* For the earlier demo pages, until they are removed ------------------------ */

const sampleState = () => {
  const state = createSeed();
  return { state, me: findStaff(state, "p-owner")! };
};
const sample = sampleState();
/** The Northwind dashboard as it starts, for checks that read a fixed sample. */
export const OVERVIEW: IntelligenceOverview = overview(context(sample.state, sample.me));
export const sampleMetric = (id: string): MetricDetail => detail(context(sample.state, sample.me), id, null);

const viewer = () => {
  const state = getState();
  const me = findStaff(state, state.session.company);
  if (!me) throw new Error("Choose somebody to view the workspace as.");
  return { state, me };
};
const pause = async <T,>(make: () => T): Promise<T> => {
  await latency();
  return make();
};
export const demoIntelligence: IntelligenceSource = {
  overview: (query) => pause(() => overview(context(viewer().state, viewer().me, readFilters(new URLSearchParams(query))))),
  metric: (id, query) => {
    const params = new URLSearchParams(query);
    return pause(() => detail(context(viewer().state, viewer().me, readFilters(params)), id, params.get("segment_by")));
  },
  filters: () => pause(() => filterChoices(context(viewer().state, viewer().me))),
};
export const demoConfiguration: ConfigurationSource = {
  read: () => pause((): Configuration => configuration(context(viewer().state, viewer().me))),
  add: (kind, values, from, to) => pause(() => addConfiguration(viewer().state, viewer().me, { kind, values, effective_from: from, effective_to: to })),
  end: (id, on) => pause(() => endConfiguration(viewer().state, viewer().me, id, on)),
};
export const demoExpenses: ExpenseSource = {
  read: () => pause(() => expenses(context(viewer().state, viewer().me))),
  add: (values) => pause(() => addExpense(viewer().state, viewer().me, values)),
  void: (id, reason) => pause(() => voidExpense(viewer().state, viewer().me, id, reason)),
};
