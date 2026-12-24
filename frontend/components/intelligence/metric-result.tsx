// One result, in the only ways it may be shown: the server's words for a
// number that exists, and the status words with the reason for one that does not.

import { countWords, hasResult, STATUS_LABEL, type MetricCard } from "@/lib/intelligence";
import { cn } from "@/lib/utils";

export function StatusWord({ status, className }: { status: MetricCard["status"]; className?: string }) {
  return (
    <span className={cn("inline-block border px-2 py-0.5 text-xs font-semibold", status === "available" ? "border-violet-600 text-violet-600" : "border-field text-foreground", className)}>
      {STATUS_LABEL[status]}
    </span>
  );
}

type Counts = Pick<MetricCard, "numerator" | "denominator" | "sample_size">;

/** "12 of 40" beside a percentage, and the sample behind any other result. */
export function countsLine(metric: Counts & Pick<MetricCard, "unit">): string | null {
  const parts: string[] = [];
  if (metric.unit === "percent" && metric.numerator !== null && metric.denominator !== null) {
    parts.push(`${countWords(metric.numerator)} of ${countWords(metric.denominator)}`);
  }
  if (metric.sample_size !== null) parts.push(`${parts.length ? "s" : "S"}ample size ${countWords(metric.sample_size)}`);
  return parts.join(", ") || null;
}

/** The typical and the mean duration, when the server sends both. */
export function averagesLine(metric: Pick<MetricCard, "unit" | "median" | "average">): string | null {
  if (metric.median === null || metric.average === null) return null;
  return `Median ${countWords(metric.median)}, average ${countWords(metric.average)}${metric.unit === "days" || metric.unit === "hours" ? ` ${metric.unit}` : ""}`;
}

export function MetricResult({ metric, large = false }: { metric: MetricCard; large?: boolean }) {
  const shown = hasResult(metric);
  const missing = metric.missing_inputs.length && !metric.status_reason?.includes("Missing:") ? `Missing: ${metric.missing_inputs.join(", ")}.` : null;
  if (!shown) {
    return (
      <div className="space-y-1 text-sm">
        {/* A row has the status word beside it already; the panel does not. */}
        {metric.status === "not_applicable" ? (
          <p className={cn("font-semibold", large ? "text-3xl" : "text-xl")}>N/A</p>
        ) : large ? (
          <p className="text-xl font-semibold">{STATUS_LABEL[metric.status]}</p>
        ) : null}
        {metric.status_reason ? <p>{metric.status_reason}</p> : null}
        {missing ? <p>{missing}</p> : null}
      </div>
    );
  }
  const averages = averagesLine(metric);
  const counts = countsLine(metric);
  return (
    <div className="space-y-1 text-sm">
      <p className={cn("font-semibold leading-tight", large ? "text-3xl" : "text-xl")}>{metric.display}</p>
      {averages ? <p>{averages}</p> : null}
      {counts ? <p>{counts}</p> : null}
      {metric.status === "partial" ? <p>{[metric.status_reason, missing].filter(Boolean).join(" ")}</p> : null}
    </div>
  );
}
