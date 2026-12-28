"use client";

// The one definition panel every measure opens (specification section 4).

import * as React from "react";
import Link from "next/link";

import { ErrorState, LoadingText } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import {
  countWords,
  formatDate,
  formatMoment,
  hasResult,
  narrowQuery,
  periodWords,
  targetWords,
  type IntelligenceSource,
  type MetricDetail,
  type MetricSegment,
} from "@/lib/intelligence";
import { countsLine, MetricResult, StatusWord } from "./metric-result";
import { SelectField } from "./schema-fields";

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-border py-4 text-sm">
      <h3 className="mb-1.5 text-label font-semibold">{title}</h3>
      {children}
    </section>
  );
}

const PRESENT = { true: "Present", false: "Missing" } as const;

function Detail({
  metric,
  timezone,
  currency,
  jobHref,
  onSegment,
  narrowed,
  onNarrow,
}: {
  metric: MetricDetail;
  timezone?: string;
  currency?: string;
  jobHref: (id: string) => string;
  onSegment: (value: string) => void;
  /** The breakdown row whose records are shown, if one was opened. */
  narrowed: MetricSegment | null;
  onNarrow: (segment: MetricSegment | null) => void;
}) {
  const { evidence } = metric;
  return (
    <>
      <div className="pb-4"><MetricResult metric={metric} large /></div>
      <Block title="What it helps you decide"><p>{metric.purpose}</p></Block>
      <Block title="Definition"><p>{metric.definition}</p></Block>
      <Block title="Formula"><p className="break-words">{metric.formula}</p></Block>
      <Block title="Required inputs">
        {metric.required_inputs.length ? (
          <ul className="space-y-3">
            {metric.required_inputs.map((input) => (
              <li key={input.label}>
                <span className="font-medium">{input.label}</span>
                {input.present === null ? null : <span className="font-semibold">, {PRESENT[`${input.present}`]}</span>}
                <span className="block">Source: {input.source}. Entered by: {input.entered_by}.</span>
              </li>
            ))}
          </ul>
        ) : (
          <p>None.</p>
        )}
      </Block>
      <Block title="Data status">
        <StatusWord status={metric.status} />
      </Block>
      <Block title="Calculation rules">
        <ul className="list-disc space-y-1 pl-5">
          {metric.calculation_rules.map((rule) => <li key={rule}>{rule}</li>)}
          <li>Period: {periodWords(metric.period)}.</li>
        </ul>
      </Block>
      <Block title="Result evidence">
        <dl className="grid grid-cols-3 gap-3">
          {([["Numerator", evidence.numerator], ["Denominator", evidence.denominator], ["Sample size", evidence.sample_size]] as const).map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd className="font-semibold">{value === null ? "None" : countWords(value)}</dd>
            </div>
          ))}
        </dl>
      </Block>
      <Block title="Breakdown">
        {metric.segment_options.length > 1 ? (
          <div className="mb-3 space-y-1.5">
            <Label htmlFor="segment-by">Group by</Label>
            <SelectField id="segment-by" label="Group by" value={metric.segment_by ?? ""} options={metric.segment_options} onChange={onSegment} />
          </div>
        ) : null}
        {metric.segments.length ? (
          <table className="w-full table-fixed border-collapse">
            <thead>
              <tr className="text-left">
                <th scope="col" className="pb-1.5 pr-3 font-semibold">Group</th>
                <th scope="col" className="w-1/4 pb-1.5 pr-3 font-semibold">Result</th>
                <th scope="col" className="w-1/3 pb-1.5 font-semibold">Based on</th>
              </tr>
            </thead>
            <tbody>
              {metric.segments.map((segment) => (
                <tr key={segment.label} className="border-t border-border align-top">
                  <th scope="row" className="break-words py-2 pr-3 text-left font-medium">{segment.label}</th>
                  <td className="break-words py-2 pr-3">
                    {segment.value === null || !segment.display ? (
                      "N/A"
                    ) : segment.word || segment.job_id ? (
                      <button
                        type="button"
                        className="font-semibold underline underline-offset-2"
                        aria-label={`Open the records for ${segment.label}`}
                        onClick={() => onNarrow(segment)}
                      >
                        {segment.display}
                      </button>
                    ) : (
                      segment.display
                    )}
                  </td>
                  <td className="break-words py-2">{countsLine({ ...segment, unit: metric.unit }) ?? "No records"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>There is no breakdown for this result.</p>
        )}
      </Block>
      <Block title="Records">
        {narrowed ? (
          <p className="mb-2">
            Records for {narrowed.label}.{" "}
            <button type="button" className="underline underline-offset-2" onClick={() => onNarrow(null)}>
              Show every record
            </button>
          </p>
        ) : null}
        {metric.records.length ? (
          <>
            <p>Showing {countWords(metric.records.length)} of {countWords(metric.records_total)} records you may open.</p>
            <ul className="mt-2 divide-y divide-border">
              {metric.records.map((record, index) => (
                <li key={`${record.job_id}-${index}`} className="py-2">
                  {record.job_id ? (
                    <Link href={jobHref(record.job_id)} className="font-medium underline underline-offset-2">{record.job_title ?? "Open the job"}</Link>
                  ) : null}
                  <span className="block">{[record.label, record.detail, formatDate(record.at)].filter(Boolean).join(", ")}</span>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p>There are no records to open for this result.</p>
        )}
      </Block>
      <Block title="Target">
        {metric.target ? (
          <p>
            <span className="font-semibold">{targetWords(metric.target.value, metric.unit, currency)}</span>
            {metric.target.source ? `, from ${metric.target.source}` : ""}
            {metric.target.effective_from ? `, in effect since ${formatDate(metric.target.effective_from)}` : ""}.
          </p>
        ) : (
          <p>No target is set, so this result is not judged as good or poor.</p>
        )}
      </Block>
      <Block title="Freshness">
        <p>{metric.last_updated ? `Last updated ${formatMoment(metric.last_updated, timezone)}.` : "Not calculated yet."}</p>
        <p>Calculation version {metric.calculation_version}.</p>
      </Block>
      {hasResult(metric) ? null : <p className="sr-only">No number is shown for this measure.</p>}
    </>
  );
}

export function MetricPanel({
  metricId,
  title,
  query,
  source,
  timezone,
  currency,
  jobHref,
  onClose,
}: {
  metricId: string | null;
  /** The name from the dashboard, so the panel is labelled before it has loaded. */
  title?: string;
  query: string;
  source: IntelligenceSource;
  timezone?: string;
  currency?: string;
  jobHref: (id: string) => string;
  onClose: () => void;
}) {
  const [loaded, setLoaded] = React.useState<{ key: string; query: string; metric?: MetricDetail; error?: string } | null>(null);
  const [attempt, setAttempt] = React.useState(0);
  const [segment, setSegment] = React.useState("");
  const [narrowed, setNarrowed] = React.useState<MetricSegment | null>(null);
  React.useEffect(() => {
    setSegment("");
    setNarrowed(null);
  }, [metricId]);
  const regroup = (value: string) => {
    setSegment(value);
    setNarrowed(null);
  };
  const base = narrowed ? narrowQuery(query, narrowed) : query;
  const asked = [base, segment ? `segment_by=${encodeURIComponent(segment)}` : ""].filter(Boolean).join("&");
  const key = `${metricId}?${asked}#${attempt}`;
  // Regrouping keeps the panel on screen; another measure or filter does not.
  const current = loaded && (loaded.key === key || (loaded.metric?.id === metricId && loaded.query === query)) ? loaded : null;
  // The row that opened the panel: `metricId` is already null while it closes.
  const opener = React.useRef<string | null>(null);
  if (metricId) opener.current = metricId;

  React.useEffect(() => {
    if (!metricId) return;
    let active = true;
    source
      .metric(metricId, asked)
      .then((metric) => active && setLoaded({ key, query, metric }))
      .catch((error: unknown) => active && setLoaded({ key, query, error: error instanceof Error ? error.message : "Try again in a moment." }));
    return () => {
      active = false;
    };
  }, [metricId, query, asked, source, key]);

  return (
    <Sheet open={metricId !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent
        className="w-full overflow-y-auto border-border bg-surface sm:max-w-xl"
        onCloseAutoFocus={(event) => {
          // There is no Radix trigger here, so focus goes back by hand.
          event.preventDefault();
          document.getElementById(`measure-${opener.current}`)?.focus();
        }}
      >
        <SheetHeader className="mb-4 pr-8 text-left">
          <SheetTitle>{current?.metric?.title ?? title ?? "Measure"}</SheetTitle>
          <SheetDescription className="text-foreground">How this result is defined, what it is made of, and how far it can be trusted.</SheetDescription>
        </SheetHeader>
        {current?.error ? (
          <ErrorState
            title="This measure could not be loaded"
            description={current.error}
            action={<Button variant="outline" onClick={() => setAttempt((count) => count + 1)}>Try again</Button>}
          />
        ) : current?.metric ? (
          <Detail
            metric={current.metric}
            timezone={timezone}
            currency={currency}
            jobHref={jobHref}
            onSegment={regroup}
            narrowed={narrowed}
            onNarrow={setNarrowed}
          />
        ) : (
          <LoadingText lines={8} label="Loading the definition" />
        )}
      </SheetContent>
    </Sheet>
  );
}
