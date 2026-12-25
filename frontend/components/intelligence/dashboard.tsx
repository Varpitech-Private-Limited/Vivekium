"use client";

// The Intelligence Dashboard: one page, seven sections in the server's order.
// It draws what the server decided. It never fills a gap with a zero.

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ChevronRight } from "lucide-react";

import { ErrorState, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import {
  filterQuery,
  formatMoment,
  periodWords,
  type FilterChoices,
  type IntelligenceOverview,
  type IntelligenceSection,
  type IntelligenceSource,
  type MetricCard,
} from "@/lib/intelligence";
import { cn } from "@/lib/utils";
import { DemandSplit, DurationWaterfall, FunnelBars } from "./charts";
import { IntelligenceFilters } from "./filters";
import { MetricPanel } from "./metric-panel";
import { MetricResult, StatusWord } from "./metric-result";
import { SelectField } from "./schema-fields";

/** Shown before "Show more": enough to decide with, not a wall. */
const FIRST = 4;

function MetricRow({ metric, timezone, onOpen }: { metric: MetricCard; timezone: string; onOpen: (id: string) => void }) {
  return (
    <li className="grid gap-x-6 gap-y-2 border-t border-border py-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_14rem]">
      <div>
        <button
          type="button"
          id={`measure-${metric.id}`}
          aria-haspopup="dialog"
          onClick={() => onOpen(metric.id)}
          className="group -my-2 inline-flex min-h-11 items-center gap-1 rounded py-2 text-left font-semibold underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {metric.title}
          <ChevronRight className="h-4 w-4 shrink-0" aria-hidden="true" />
        </button>
      </div>
      <MetricResult metric={metric} />
      <div className="space-y-1.5 text-xs sm:text-right">
        <StatusWord status={metric.status} />
        <p>{metric.last_updated ? `Updated ${formatMoment(metric.last_updated, timezone)}` : "Not calculated yet"}</p>
      </div>
    </li>
  );
}

function SectionBlock({
  section,
  overview,
  onOpen,
  extra,
}: {
  section: IntelligenceSection;
  overview: IntelligenceOverview;
  onOpen: (id: string) => void;
  /** Drawn at the end of the section. */
  extra?: React.ReactNode;
}) {
  const [all, setAll] = React.useState(false);
  const { metrics } = section;
  const shown = all ? metrics : metrics.slice(0, FIRST);
  const rest = metrics.length - FIRST;
  return (
    <section id={section.key} aria-labelledby={`${section.key}-title`} tabIndex={-1} className="scroll-mt-48 pb-12 md:scroll-mt-32 xl:scroll-mt-24 focus:outline-none">
      <h2 id={`${section.key}-title`} className="text-heading font-semibold">
        {section.number}. {section.title}
      </h2>
      <p className="mb-5 mt-1 text-body">{section.question}</p>
      <div className="mb-6 empty:hidden">
        {section.key === "demand" ? <DemandSplit metrics={metrics} /> : null}
        {section.key === "speed" ? <DurationWaterfall metrics={metrics} dayBasis={overview.conventions.day_basis} /> : null}
        {section.key === "funnel" ? <FunnelBars metrics={metrics} /> : null}
      </div>
      <ul className="border-b border-border">
        {shown.map((metric) => (
          <MetricRow key={metric.id} metric={metric} timezone={overview.conventions.timezone} onOpen={onOpen} />
        ))}
      </ul>
      {rest > 0 ? (
        <Button type="button" variant="outline" className="mt-4" aria-expanded={all} onClick={() => setAll((value) => !value)}>
          {all ? "Show fewer measures" : `Show ${rest} more measure${rest === 1 ? "" : "s"}`}
        </Button>
      ) : null}
      {extra ? <div className="mt-10">{extra}</div> : null}
    </section>
  );
}

/** The section being read, for the navigator. */
function useCurrentSection(keys: string): string {
  const [current, setCurrent] = React.useState("");
  React.useEffect(() => {
    if (!keys || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        const top = entries.filter((entry) => entry.isIntersecting)[0];
        if (top) setCurrent(top.target.id);
      },
      // One thin line a third of the way down, so a single section crosses it.
      { rootMargin: "-33% 0px -66% 0px" },
    );
    for (const key of keys.split(" ")) {
      const element = document.getElementById(key);
      if (element) observer.observe(element);
    }
    return () => observer.disconnect();
  }, [keys]);
  return current || keys.split(" ")[0];
}

function goToSection(key: string) {
  window.location.hash = key;
  const element = document.getElementById(key);
  element?.scrollIntoView?.({ block: "start" });
  element?.focus({ preventScroll: true });
}

function SectionNav({ sections }: { sections: IntelligenceSection[] }) {
  const current = useCurrentSection(sections.map((section) => section.key).join(" "));
  return (
    <>
      <nav aria-label="Dashboard sections" className="sticky top-24 hidden self-start xl:block">
        <ol className="space-y-1 border-l border-border text-sm">
          {sections.map((section) => (
            <li key={section.key}>
              <a
                href={`#${section.key}`}
                aria-current={section.key === current ? "location" : undefined}
                className={cn(
                  "-ml-px flex min-h-11 items-center border-l-2 px-3 py-1.5 hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  section.key === current ? "border-violet-600 font-semibold" : "border-transparent",
                )}
              >
                {section.number}. {section.title}
              </a>
            </li>
          ))}
        </ol>
      </nav>
      <div className="sticky top-32 z-20 -mx-1 bg-canvas px-1 py-2 md:top-16 xl:hidden">
        <SelectField
          id="section-jump"
          label="Go to section"
          value={current}
          options={sections.map((section) => ({ value: section.key, label: `${section.number}. ${section.title}` }))}
          onChange={goToSection}
        />
      </div>
    </>
  );
}

export function IntelligenceDashboard({
  source,
  jobHref,
  configurationHref,
  funnelExtra,
}: {
  source: IntelligenceSource;
  jobHref: (id: string) => string;
  /** Given only to somebody who may enter what is missing. */
  configurationHref?: string;
  /** Drawn under "Hiring Funnel Effectiveness": the people in each stage (owner, 2026-12-26). */
  funnelExtra?: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const params = React.useMemo(() => new URLSearchParams(search?.toString()), [search]);
  const query = filterQuery(params);
  const metricId = params.get("metric");

  const [overview, setOverview] = React.useState<IntelligenceOverview | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [attempt, setAttempt] = React.useState(0);
  const [choices, setChoices] = React.useState<FilterChoices | null>(null);
  const [choicesFailed, setChoicesFailed] = React.useState(false);

  React.useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    source
      .overview(query)
      .then((result) => active && setOverview(result))
      .catch((reason: unknown) => {
        if (!active) return;
        // Results for other filters must not stay under these ones.
        setOverview(null);
        setError(reason instanceof Error ? reason.message : "Try again in a moment.");
      })
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [source, query, attempt]);

  React.useEffect(() => {
    let active = true;
    source
      .filters()
      .then((result) => active && setChoices(result))
      .catch(() => active && setChoicesFailed(true));
    return () => {
      active = false;
    };
  }, [source]);

  // The sections arrive after the page, so a link to one is followed here.
  const ready = overview !== null;
  React.useEffect(() => {
    if (ready) document.getElementById(window.location.hash.slice(1))?.scrollIntoView?.({ block: "start" });
  }, [ready]);

  const go = (changes: Record<string, string | null>, how: "push" | "replace" = "push") => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    const text = next.toString();
    router[how](text ? `${pathname}?${text}` : pathname, { scroll: false });
  };

  const metrics = overview?.sections.flatMap((section) => section.metrics) ?? [];
  const needsHr = metrics.filter((metric) => metric.status === "needs_hr_input").length;

  return (
    <div>
      <IntelligenceFilters params={params} choices={choices} choicesFailed={choicesFailed} onChange={(changes) => go(changes)} />
      {error ? (
        <ErrorState
          title="The dashboard could not be loaded"
          description={error}
          action={<Button variant="outline" onClick={() => setAttempt((count) => count + 1)}>Try again</Button>}
        />
      ) : !overview ? (
        <LoadingRows rows={6} label="Loading the dashboard" />
      ) : (
        <>
          <div className="mb-8 space-y-1 text-sm">
            <p>
              {periodWords({ since: overview.filters_applied.since ?? null, until: overview.filters_applied.until ?? null })}.{" "}
              Calculated {formatMoment(overview.computed_at, overview.conventions.timezone)}, in {overview.conventions.day_basis} days and {overview.conventions.currency}.
              {overview.conventions.configured ? null : " HR has not set the reporting conventions yet, so the standard ones apply."}
            </p>
            {needsHr && configurationHref ? (
              <p>
                {needsHr === 1 ? "One measure is" : `${needsHr} measures are`} waiting for HR input.{" "}
                <Link href={configurationHref} className="font-medium underline underline-offset-2">Open HR Configuration</Link>
              </p>
            ) : null}
            <p role="status" className="sr-only">{loading ? "Updating the results" : "Results are up to date"}</p>
          </div>
          <div className="gap-10 xl:grid xl:grid-cols-[14rem_minmax(0,1fr)]">
            <SectionNav sections={overview.sections} />
            <div aria-busy={loading} className={cn("min-w-0 pt-6 xl:pt-0", loading && "opacity-60")}>
              {overview.sections.map((section) => (
                <SectionBlock
                  key={section.key}
                  section={section}
                  overview={overview}
                  onOpen={(metric) => go({ metric })}
                  extra={section.key === "funnel" ? funnelExtra : undefined}
                />
              ))}
            </div>
          </div>
        </>
      )}
      <MetricPanel
        metricId={metricId}
        title={metrics.find((metric) => metric.id === metricId)?.title}
        query={query}
        source={source}
        timezone={overview?.conventions.timezone}
        currency={overview?.conventions.currency}
        jobHref={jobHref}
        onClose={() => go({ metric: null }, "replace")}
      />
    </div>
  );
}
