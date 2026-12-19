// The Talent Intelligence dashboards, with invented readings. Names, formulas
// and bands are the product's. A metric the product cannot measure yet has a
// reason here too, not a figure.
import data from "./intelligence.json";

export type Health = "green" | "amber" | "red" | "no_data";

export interface Metric {
  id: string;
  title: string;
  formula: string;
  thresholds: string;
  note: string | null;
  /** Null for a composite index or ratio, which is shown as its health word. */
  value: string | null;
  status: Health;
  reason: string | null;
}

const metrics = data.metrics as Record<string, Omit<Metric, "id">>;

export const HEALTH_LABEL: Record<Health, string> = { green: "Green", amber: "Amber", red: "Red", no_data: "No data" };

export const DASHBOARDS = data.dashboards.map((item) => ({
  ...item,
  tierTitle: data.tiers.find((tier) => tier.tier === item.tier)?.title ?? "",
  metrics: item.widgets.map((id): Metric => ({ id, ...metrics[id] })),
}));
export type Dashboard = (typeof DASHBOARDS)[number];

export const TIERS = data.tiers.map((tier) => ({ ...tier, dashboards: DASHBOARDS.filter((item) => item.tier === tier.tier) }));

/** Every measured metric outside its green band, with the first dashboard that shows it. */
export const ALERTS = DASHBOARDS.flatMap((dashboard) => dashboard.metrics.map((metric) => ({ ...metric, dashboard })))
  .filter(({ id, status }, index, all) => (status === "red" || status === "amber") && all.findIndex((other) => other.id === id) === index)
  .sort((a, b) => Number(b.status === "red") - Number(a.status === "red"));
