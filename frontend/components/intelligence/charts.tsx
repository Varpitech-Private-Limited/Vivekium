"use client";

// The three drawn forms: how demand splits, how applications narrow, and how
// long each step takes. Every bar carries its own figure in text, so nothing
// is known by colour or by hovering. A bar needs a real result to be drawn.
// Series colours are violet-led tokens (ink, violet, slate) so they hold in both themes.

import * as React from "react";

import { countWords, hasResult, type MetricCard } from "@/lib/intelligence";
import { cn } from "@/lib/utils";

type ById = Record<string, MetricCard | undefined>;
const byId = (metrics: MetricCard[]): ById => Object.fromEntries(metrics.map((metric) => [metric.id, metric]));
const countOf = (metric: MetricCard | undefined): number | null =>
  metric && hasResult(metric) && typeof metric.value === "number" ? metric.value : null;

function Figure({ title, note, children }: { title: string; note: string; children: React.ReactNode }) {
  return (
    <figure className="border-t border-border pt-5">
      <figcaption>
        <h3 className="text-subheading font-semibold">{title}</h3>
        <p className="mt-1 text-sm">{note}</p>
      </figcaption>
      <div className="mt-4">{children}</div>
    </figure>
  );
}

/** Filled, open and cancelled positions as one whole. */
export function DemandSplit({ metrics }: { metrics: MetricCard[] }) {
  const find = byId(metrics);
  const parts = [
    { label: "Filled", count: countOf(find.filled_positions), fill: "bg-ink" },
    { label: "Open", count: countOf(find.open_positions), fill: "bg-violet-600" },
    { label: "Cancelled or closed", count: countOf(find.cancelled_positions), fill: "bg-field" },
  ].filter((part): part is typeof part & { count: number } => part.count !== null);
  const total = parts.reduce((sum, part) => sum + part.count, 0);
  if (parts.length < 2 || total === 0) return null;
  return (
    <Figure title="Where the approved positions stand" note={`${countWords(total)} position${total === 1 ? "" : "s"} in the selected period and filters.`}>
      <div className="flex h-7 gap-0.5" aria-hidden="true">
        {parts.filter((part) => part.count > 0).map((part) => (
          <span key={part.label} className={cn("block min-w-1 rounded", part.fill)} style={{ flexGrow: part.count, flexBasis: 0 }} />
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm">
        {parts.map((part) => (
          <li key={part.label} className="flex items-center gap-2">
            <span className={cn("h-3 w-3 rounded-sm", part.fill)} aria-hidden="true" />
            <span><span className="font-semibold">{countWords(part.count)}</span> {part.label}</span>
          </li>
        ))}
      </ul>
    </Figure>
  );
}

function BarRows({ rows }: { rows: { label: string; left: number; width: number; value: string; detail?: string | null }[] }) {
  return (
    <ol className="space-y-3">
      {rows.map((row) => (
        <li key={row.label} className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[11rem_1fr] sm:items-center">
          <span className="font-medium">{row.label}</span>
          <span className="flex items-center gap-3">
            <span className="relative h-5 min-w-0 flex-1 bg-muted" aria-hidden="true">
              <span
                className="absolute inset-y-0 min-w-0.5 rounded-r bg-violet-600"
                style={{ left: `${row.left}%`, width: `${row.width}%` }}
              />
            </span>
            <span className="w-32 shrink-0 tabular-nums sm:w-40">
              <span className="font-semibold">{row.value}</span>
              {row.detail ? <span className="block text-xs">{row.detail}</span> : null}
            </span>
          </span>
        </li>
      ))}
    </ol>
  );
}

const FUNNEL = [
  { label: "Shortlisted", metric: "shortlist_rate" },
  { label: "Interviewed", metric: "interview_rate" },
  { label: "Selected", metric: "interview_to_selection_rate" },
  { label: "Offered", metric: "offer_rate" },
  { label: "Accepted", metric: "offer_acceptance_rate" },
  { label: "Joined", metric: "offer_to_join_rate" },
];

/** Raw application counts at each stage: the numerators the rates are made of. */
export function FunnelBars({ metrics }: { metrics: MetricCard[] }) {
  const find = byId(metrics);
  const received = countOf(find.applications_received);
  if (!received) return null;
  const stages = [{ label: "Received", count: received, rate: null as MetricCard | null }];
  for (const stage of FUNNEL) {
    const rate = find[stage.metric];
    if (rate && hasResult(rate) && rate.numerator !== null) stages.push({ label: stage.label, count: rate.numerator, rate });
  }
  if (stages.length < 2) return null;
  const peak = Math.max(...stages.map((stage) => stage.count));
  return (
    <Figure title="Applications at each stage" note={`Applications, not people, out of ${countWords(received)} received. A stage with no result yet is left out.`}>
      <BarRows
        rows={stages.map((stage) => ({
          label: stage.label,
          left: 0,
          width: (stage.count / peak) * 100,
          value: countWords(stage.count),
          detail: stage.rate ? `${stage.rate.display} of ${countWords(stage.rate.denominator ?? 0)}` : null,
        }))}
      />
    </Figure>
  );
}

const STEPS = [
  { label: "To shortlist", metric: "time_to_shortlist" },
  { label: "To interview", metric: "time_to_interview" },
  { label: "Interview decision", metric: "interview_decision_turnaround" },
  { label: "Offer approval", metric: "offer_approval_turnaround" },
  { label: "Offer release", metric: "offer_release_turnaround" },
  { label: "Offer to joining", metric: "offer_to_joining" },
];

const inDays = (metric: MetricCard): number | null => {
  const value = metric.median ?? (typeof metric.value === "number" ? metric.value : null);
  if (value === null) return null;
  return metric.unit === "hours" ? value / 24 : value;
};

/** Each step starts where the typical step before it ended. */
export function DurationWaterfall({ metrics, dayBasis }: { metrics: MetricCard[]; dayBasis: string }) {
  const find = byId(metrics);
  const steps = STEPS.flatMap((step) => {
    const metric = find[step.metric];
    const days = metric && hasResult(metric) ? inDays(metric) : null;
    return metric && days !== null && days >= 0 ? [{ ...step, metric, days }] : [];
  });
  const total = steps.reduce((sum, step) => sum + step.days, 0);
  if (steps.length < 2 || total === 0) return null;
  let start = 0;
  const rows = steps.map((step) => {
    const left = (start / total) * 100;
    start += step.days;
    return {
      label: step.label,
      left,
      width: (step.days / total) * 100,
      value: step.metric.unit === "hours" ? `${countWords(step.metric.median ?? Number(step.metric.value))} hours` : `${countWords(step.days)} days`,
      detail: step.metric.sample_size === null ? null : `Sample size ${countWords(step.metric.sample_size)}`,
    };
  });
  return (
    <Figure
      title="Typical time in each step"
      note={`Median durations, ${dayBasis} days. Each step is measured on its own completed cases, so the steps do not add up to one candidate's journey.`}
    >
      <BarRows rows={rows} />
    </Figure>
  );
}
