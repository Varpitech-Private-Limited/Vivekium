// The Intelligence Dashboard's contract with `/api/v1/intelligence`
// (docs/architecture/JOB_ACCESS_AND_INTELLIGENCE.md, section 3) and the few
// rules every screen that draws it shares. No network here: the demo uses it.

export type MetricStatus =
  | "available"
  | "partial"
  | "waiting"
  | "needs_hr_input"
  | "needs_external_data"
  | "not_measurable"
  | "not_applicable";

/** The specification's own words (section 5). One label per status, everywhere. */
export const STATUS_LABEL: Record<MetricStatus, string> = {
  available: "Available",
  partial: "Partial",
  waiting: "Waiting for first activity",
  needs_hr_input: "Needs HR input",
  needs_external_data: "Needs external data/integration",
  not_measurable: "Not measurable by design",
  not_applicable: "Not applicable",
};

export interface MetricCard {
  id: string;
  title: string;
  unit: "count" | "percent" | "days" | "hours" | "money" | "words";
  status: MetricStatus;
  /** Null unless the status is `available` or `partial`. */
  value: number | string | null;
  /** The result as the server words it. */
  display: string | null;
  average: number | null;
  median: number | null;
  numerator: number | null;
  denominator: number | null;
  sample_size: number | null;
  status_reason: string | null;
  missing_inputs: string[];
  period: { since: string | null; until: string | null };
  last_updated: string | null;
  section: string;
}

export interface MetricSegment {
  label: string;
  value: number | string | null;
  display: string | null;
  numerator: number | null;
  denominator: number | null;
  sample_size: number | null;
  /** What the row opens: one word of a words measure, and one job. */
  word?: string | null;
  job_id?: string | null;
}

/** The query that opens the records behind one breakdown row. */
export function narrowQuery(query: string, segment: Pick<MetricSegment, "word" | "job_id">): string {
  const params = new URLSearchParams(query);
  if (segment.word) params.set("word", segment.word);
  if (segment.job_id) params.set("job_id", segment.job_id);
  return params.toString();
}

export interface MetricRecord {
  job_id: string | null;
  job_title: string | null;
  label: string;
  detail: string | null;
  at: string | null;
}

export interface MetricDetail extends MetricCard {
  definition: string;
  purpose: string;
  formula: string;
  required_inputs: { label: string; source: string; entered_by: string; present: boolean | null }[];
  calculation_rules: string[];
  evidence: { numerator: number | null; denominator: number | null; sample_size: number | null };
  segments: MetricSegment[];
  /** The grouping of `segments`, and the others `?segment_by=` accepts. */
  segment_by: string | null;
  segment_options: FilterOption[];
  records: MetricRecord[];
  records_total: number;
  target: { value: number | string; source: string | null; effective_from: string | null } | null;
  calculation_version: string;
}

export interface IntelligenceSection {
  key: string;
  number: number;
  title: string;
  question: string;
  metrics: MetricCard[];
}

export interface IntelligenceOverview {
  sections: IntelligenceSection[];
  filters_applied: Record<string, string | null>;
  conventions: {
    day_basis: string;
    currency: string;
    timezone: string;
    tax_basis: string;
    financial_year_start: string | number;
    /** False while HR has not set the reporting conventions. */
    configured: boolean;
  };
  computed_at: string;
}

/** The dimension filters, in the order the row shows them. The period comes first. */
export const FILTERS = [
  { key: "business_unit", label: "Business unit", choices: "business_units" },
  { key: "department_id", label: "Department", choices: "departments" },
  { key: "location", label: "Location", choices: "locations" },
  { key: "level", label: "Job level", choices: "levels" },
  { key: "role_family", label: "Role family", choices: "role_families" },
  { key: "job_id", label: "Requisition", choices: "jobs" },
] as const;
export interface FilterOption {
  value: string;
  label: string;
}
export type FilterChoices = Record<(typeof FILTERS)[number]["choices"], FilterOption[]>;

/** Where the screens read from: the API in the product, sample data in the demo. */
export interface IntelligenceSource {
  overview: (query: string) => Promise<IntelligenceOverview>;
  metric: (id: string, query: string) => Promise<MetricDetail>;
  filters: () => Promise<FilterChoices>;
}

const QUERY_KEYS = ["since", "until", ...FILTERS.map((filter) => filter.key)];

/** The part of the address the server reads; `metric` and anything unknown stay behind. */
export function filterQuery(params: URLSearchParams): string {
  const query = new URLSearchParams();
  for (const key of QUERY_KEYS) {
    const value = params.get(key);
    if (value) query.set(key, value);
  }
  return query.toString();
}

/** A number is shown only for these two statuses; a missing display is never a zero. */
export const hasResult = (metric: Pick<MetricCard, "status" | "value" | "display">): boolean =>
  (metric.status === "available" || metric.status === "partial") && metric.value !== null && Boolean(metric.display);

export const countWords = (value: number): string => value.toLocaleString("en-IN", { maximumFractionDigits: 1 });

const UNIT_WORDS = { percent: "%", days: " days", hours: " hours", count: "", money: "", words: "" };

/** A target in the measure's own unit. */
export const targetWords = (value: number | string, unit: MetricCard["unit"], currency = ""): string =>
  `${unit === "money" && currency ? `${currency} ` : ""}${typeof value === "number" ? countWords(value) : value}${UNIT_WORDS[unit]}`;

export function formatDate(value: string | null | undefined): string | null {
  if (!value) return null;
  // A bare date is a calendar day: read it as one, whatever the reader's zone.
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" }).format(date);
}

export function formatMoment(value: string | null | undefined, timeZone?: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone }).format(date);
}

export function periodWords(period: { since: string | null; until: string | null }): string {
  const since = formatDate(period.since);
  const until = formatDate(period.until);
  if (since && until) return `${since} to ${until}`;
  if (since) return `Since ${since}`;
  return until ? `Up to ${until}` : "All dates";
}
