"use client";

// How many people sit in each pipeline stage, as tables (FR-10.x, owner
// 2026-12-21). Shown in the Intelligence Dashboard under "4. Hiring Funnel
// Effectiveness"; the separate Dashboard page was retired (owner, 2026-12-26).
//
// Default view is the total across every job the caller may see: one row per
// job, one column per stage, and a totals row. Choosing a job in the selector
// (`?job=<id>`, linkable) shows that job alone as a stage-by-stage table.
//
// THE COUNTS HERE ARE NUMBERS OF PEOPLE, not rated output. The no-numbers rule
// covers scores, ranks and percentages; it does not cover "four shortlisted".
// Nothing on this page is derived from a grade. The server computes every
// count and the totals row (`GET /dashboard/summary`); this file adds nothing.

import * as React from "react";
import Link from "next/link";
import { LayoutDashboard } from "lucide-react";

import { ApiError, apiGet } from "@/lib/api";
import {
  PIPELINE_SHORT_LABELS,
  type DashboardStageCount,
  type DashboardSummary,
  type PipelineStage,
} from "@/lib/types";
import { CAP } from "@/lib/permissions";
import { useJobAccess } from "@/lib/use-job-access";
import { usePermissions } from "@/lib/use-permissions";
import { EmptyState, ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import {
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ExportXlsxButton } from "@/components/export-xlsx-button";
import {
  JobSelector,
  useJobParam,
  useVisibleJobs,
} from "@/components/candidate-dashboard/job-selector";

function stageLabel(stage: DashboardStageCount): string {
  return PIPELINE_SHORT_LABELS[stage.status as PipelineStage] ?? stage.label;
}

/** One sheet row per job, plus the totals row, in the table's own order. */
export function exportRows(summary: DashboardSummary) {
  const row = (name: string, stages: DashboardStageCount[], total: number) => ({
    job: name,
    ...Object.fromEntries(stages.map((stage) => [stageLabel(stage), stage.count])),
    total,
  });
  return [
    ...summary.jobs.map((job) => row(job.title, job.stages, job.total)),
    row("All jobs", summary.totals, summary.total),
  ];
}

const NUMBER_CELL = "px-2 text-right tabular-nums";

/** Every job against every stage, with the totals row. */
function AllJobsTable({ summary }: { summary: DashboardSummary }) {
  return (
    <div
      role="region"
      aria-label="People per stage, every job"
      tabIndex={0}
      className="max-h-[75vh] overflow-y-auto rounded-2xl border border-border bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <table
        aria-label="People per stage, every job"
        className="w-full table-fixed text-table [font-variant-numeric:tabular-nums]"
      >
        <colgroup>
          <col className="w-[18%]" />
          {summary.totals.map((stage) => (
            <col key={stage.status} />
          ))}
          <col className="w-[7%]" />
        </colgroup>
        <TableHeader className="bg-secondary">
          <TableRow className="hover:bg-transparent">
            <TableHead className="h-auto px-3 py-3 align-bottom">Job</TableHead>
            {summary.totals.map((stage) => (
              <TableHead
                key={stage.status}
                title={stage.label}
                className="h-auto whitespace-normal break-words px-2 py-3 text-right align-bottom leading-snug"
              >
                {stageLabel(stage)}
              </TableHead>
            ))}
            <TableHead className="h-auto px-2 py-3 text-right align-bottom">Total</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {summary.jobs.map((job) => (
            <TableRow key={job.job_id}>
              <TableCell className="break-words px-3 font-semibold">
                <Link
                  href={`/org/candidates?job=${job.job_id}`}
                  className="underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {job.title}
                </Link>
              </TableCell>
              {job.stages.map((stage) => (
                <TableCell key={stage.status} className={NUMBER_CELL}>
                  {stage.count}
                </TableCell>
              ))}
              <TableCell className={`${NUMBER_CELL} font-semibold`}>{job.total}</TableCell>
            </TableRow>
          ))}
        </TableBody>
        <TableFooter className="bg-secondary">
          <TableRow className="hover:bg-transparent">
            <TableHead scope="row" className="h-auto px-3 py-3 normal-case">
              All jobs
            </TableHead>
            {summary.totals.map((stage) => (
              <TableCell key={stage.status} className={`${NUMBER_CELL} font-semibold`}>
                {stage.count}
              </TableCell>
            ))}
            <TableCell className={`${NUMBER_CELL} font-semibold`}>{summary.total}</TableCell>
          </TableRow>
        </TableFooter>
      </table>
    </div>
  );
}

/** One job, stage by stage. */
function OneJobTable({ summary }: { summary: DashboardSummary }) {
  const job = summary.jobs[0];
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h4 className="text-body font-semibold">{job.title}</h4>
        <Link
          href={`/org/candidates?job=${job.job_id}`}
          className="text-sm font-semibold underline underline-offset-4"
        >
          See these candidates
        </Link>
      </div>
      <div className="overflow-hidden rounded-2xl border border-border bg-surface">
        <table
          aria-label={`People per stage, ${job.title}`}
          className="w-full table-fixed text-table [font-variant-numeric:tabular-nums]"
        >
          <colgroup>
            <col />
            <col className="w-32" />
          </colgroup>
          <TableHeader className="bg-secondary">
            <TableRow className="hover:bg-transparent">
              <TableHead className="px-4">Stage</TableHead>
              <TableHead className="px-4 text-right">People</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {job.stages.map((stage) => (
              <TableRow key={stage.status}>
                <TableCell className="break-words px-4">{stage.label}</TableCell>
                <TableCell className="px-4 text-right tabular-nums">{stage.count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
          <TableFooter className="bg-secondary">
            <TableRow className="hover:bg-transparent">
              <TableHead scope="row" className="px-4 normal-case">
                Total
              </TableHead>
              <TableCell className="px-4 text-right font-semibold tabular-nums">
                {job.total}
              </TableCell>
            </TableRow>
          </TableFooter>
        </table>
      </div>
    </div>
  );
}

export function StageCounts() {
  const { jobs: visible, error: jobsError } = useVisibleJobs();
  // A job that was never published has no start date, and no row here.
  const jobs = visible.filter((job) => job.posting_start_date);
  const [jobId, setJobId] = useJobParam();
  // One job answers for itself; every job together is the account's own right.
  const account = usePermissions();
  const access = useJobAccess(jobId);
  const canExport = (jobId ? access : account).can(CAP.exportRecords);
  const [summary, setSummary] = React.useState<DashboardSummary | null>(null);
  const [loading, setLoading] = React.useState(true);
  // GET /dashboard/summary is gated on `view_dashboard`. A 403 is "not yours
  // to see", which a reload will not fix, so it is said differently from a
  // server fault.
  const [forbidden, setForbidden] = React.useState(false);
  const [missing, setMissing] = React.useState(false);

  React.useEffect(() => {
    let active = true;
    setLoading(true);
    setForbidden(false);
    setMissing(false);
    apiGet<DashboardSummary>(
      jobId ? `/dashboard/summary?job_id=${encodeURIComponent(jobId)}` : "/dashboard/summary"
    )
      .then((result) => active && setSummary(result))
      .catch((error: unknown) => {
        if (!active) return;
        setSummary(null);
        if (error instanceof ApiError && error.status === 403) setForbidden(true);
        if (error instanceof ApiError && error.status === 404) setMissing(true);
      })
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [jobId]);

  return (
    <div className="space-y-5" aria-labelledby="stage-counts-title" role="group">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 id="stage-counts-title" className="text-subheading font-semibold">People in each stage</h3>
          <p className="mt-1 text-body">How many people are in each stage of your hiring, across every job or for one job.</p>
        </div>
        {canExport && summary && summary.jobs.length > 0 ? (
          <ExportXlsxButton
            fileName={jobId ? `vivekium-stages-${summary.jobs[0].title}` : "vivekium-stages"}
            rows={exportRows(summary)}
          />
        ) : null}
      </div>

      {jobsError ? (
        <InlineError>
          The list of jobs could not be loaded. Reload the page to try again. {jobsError}
        </InlineError>
      ) : null}

      {jobs.length > 0 ? (
        <JobSelector
          jobs={jobs}
          value={jobId}
          onChange={setJobId}
          allLabel="All jobs"
          className="max-w-xl"
        />
      ) : null}

      {loading ? (
        <LoadingRows rows={4} label="Loading the stage counts" />
      ) : forbidden ? (
        <ErrorState
          title="The stage counts are not part of your access"
          description="Ask your Company Admin to grant you dashboard visibility."
        />
      ) : missing ? (
        <ErrorState
          title="This job is not available"
          description="It may have been removed, or you are not on its team. Choose another job above."
        />
      ) : !summary ? (
        <ErrorState
          title="Stage counts unavailable"
          description="These figures could not be loaded. Reload the page to try again."
        />
      ) : summary.jobs.length === 0 ? (
        <EmptyState
          icon={LayoutDashboard}
          title="No published jobs yet"
          description="Once a job is published, its candidates are counted here stage by stage."
        />
      ) : jobId ? (
        <OneJobTable summary={summary} />
      ) : (
        <AllJobsTable summary={summary} />
      )}
    </div>
  );
}
