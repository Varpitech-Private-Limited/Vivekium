"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

import { GradeMeter, KiteChart } from "./grade-visuals";
import { INSIGHTS, PARAMETERS, SAMPLE_ANALYSIS, type InsightKey, type ParameterKey } from "./sample-analysis";

type PartKey = "overall" | ParameterKey | InsightKey;

const PARTS: ReadonlyArray<{ key: PartKey; name: string }> = [
  { key: "overall", name: "Overall Analysis" },
  ...PARAMETERS,
  ...INSIGHTS,
];

/** The parts whose explanation is the same wherever the sample is shown. */
const EXPLAINED = {
  overall:
    "Brings the four parameters together into a consolidated view, with supporting evidence and a suggested next step.",
  joining: "An insight intended to support understanding and planning around the likelihood of a person joining.",
  stay: "A separate insight into considerations associated with sustained employment.",
  background: "Relevant verification information and evidence considered as part of the broader decision picture.",
};

const CHOICE =
  "flex min-h-11 w-full items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left text-sm text-ink transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none";
const chosen = (on: boolean) => (on ? "border-teal-600 bg-teal-600/10" : "border-transparent hover:border-border");

/**
 * An illustrative V-HINT Analysis (V04). Choosing a part explains it and marks
 * its axis on the chart; it opens on Overall Analysis, the consolidated view.
 * The three additional insights stand apart. No person, and every grade is a
 * word (rule 1).
 */
export function ReportPreview({
  heading,
  parameters,
  children,
  className,
}: {
  heading: React.ReactNode;
  /** What each of the four parameters says when it is chosen. */
  parameters: Record<ParameterKey, string>;
  /** Rows after the insights. */
  children?: React.ReactNode;
  className?: string;
}) {
  const [part, setPart] = React.useState<PartKey>("overall");
  const { grades, overall } = SAMPLE_ANALYSIS;
  const explanations: Record<PartKey, string> = { ...EXPLAINED, ...parameters };
  const choice = (key: PartKey) => ({
    type: "button" as const,
    "aria-pressed": part === key,
    onClick: () => setPart(key),
    className: cn(CHOICE, chosen(part === key)),
  });

  return (
    <figure
      className={cn(
        "rounded-2xl border border-border bg-surface p-5 text-ink shadow-[0_24px_60px_-30px_hsl(var(--violet-900)/0.45)] sm:p-6",
        className,
      )}
    >
      {heading}
      <div role="group" aria-label="Choose a part of the report" className="mt-5">
        <div className="grid gap-5 sm:grid-cols-2 sm:items-center">
          <KiteChart grades={grades} active={PARAMETERS.find((p) => p.key === part)?.key} />
          <div className="grid gap-1">
            <button {...choice("overall")}>
              <span>
                <span className="block">Overall Analysis</span>
                <span className="block font-display text-title-sm">{overall}</span>
              </span>
            </button>
            {PARAMETERS.map((p) => (
              <button key={p.key} {...choice(p.key)} className={cn(CHOICE, "flex-col items-start gap-0.5", chosen(part === p.key))}>
                <span>{p.name}</span>
                <GradeMeter grade={grades[p.key]} />
              </button>
            ))}
          </div>
        </div>

        <div aria-live="polite" className="mt-5 grid border-y border-border py-4">
          {PARTS.map(({ key, name }) => (
            <p
              key={key}
              data-reveal
              className={cn("col-start-1 row-start-1 text-sm", part !== key && "invisible")}
            >
              <strong className="font-semibold">{name}: </strong>
              {explanations[key]}
            </p>
          ))}
        </div>

        <p className="mt-5 text-sm font-semibold">Additional decision insights</p>
        <div className="mt-2 grid gap-2 sm:grid-cols-3">
          {INSIGHTS.map((insight) => (
            <button
              key={insight.key}
              {...choice(insight.key)}
              className={cn(CHOICE, "border-dashed", part === insight.key ? "border-teal-600 bg-teal-600/10" : "border-ink/40 hover:border-ink")}
            >
              <span>
                <span className="block font-semibold">{insight.name}</span>
                <span className="block">{insight.view}</span>
              </span>
            </button>
          ))}
        </div>
      </div>
      {children}
      <figcaption className="mt-5 text-body-sm">
        Illustrative presentation only. No real candidate information or actual assessment result.
      </figcaption>
    </figure>
  );
}
