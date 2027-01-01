"use client";

// The jobs this person may open: the ones they are on the team of, or every job
// for somebody with company-wide access. The server decides which.

import * as React from "react";
import Link from "next/link";
import { Archive, Briefcase, Plus, RotateCcw } from "lucide-react";

import { fetchAllJobs } from "@/lib/all-jobs";
import { apiPost } from "@/lib/api";
import type { Job } from "@/lib/types";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";
import { useToast } from "@/components/ui/toast";
import { PageHeader } from "@/components/app-shell";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
  RowCard,
} from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { reportCostLabel } from "@/components/role-type-badge";
import { StatusBadge } from "@/components/status-badge";
import { PostingWindowChip } from "@/components/posting-window";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export default function OrgJobsPage() {
  const { toast } = useToast();
  const { can } = usePermissions();
  const canCreate = can(CAP.createJob);
  const canArchive = can(CAP.deleteJob);

  const [jobs, setJobs] = React.useState<Job[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [workingId, setWorkingId] = React.useState<string | null>(null);

  const load = React.useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    try {
      setJobs(await fetchAllJobs(signal));
    } catch (e) {
      if (signal?.aborted) return;
      setLoadError(
        e instanceof Error
          ? e.message
          : "The request did not complete. Try again in a moment."
      );
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    const leaving = new AbortController();
    void load(leaving.signal);
    return () => leaving.abort();
  }, [load]);

  const toggleArchive = async (job: Job) => {
    setWorkingId(job.id);
    try {
      const action = job.archived_at ? "restore" : "archive";
      const updated = await apiPost<Job>(`/jobs/${job.id}/${action}`);
      setJobs((current) =>
        current.map((item) => (item.id === updated.id ? updated : item))
      );
      toast({ title: job.archived_at ? "Job restored" : "Job archived" });
    } catch (error) {
      toast({
        title: "Could not update the job",
        description: error instanceof Error ? error.message : undefined,
        variant: "destructive",
      });
    } finally {
      setWorkingId(null);
    }
  };

  const createButton = canCreate ? (
    <Button asChild>
      <Link href="/org/jobs/new">
        <Plus className="h-4 w-4" aria-hidden="true" /> Create JD
      </Link>
    </Button>
  ) : undefined;

  const archiveButton = (job: Job) => canArchive ? (
    <Button
      variant="ghost"
      size="sm"
      disabled={workingId === job.id}
      onClick={() => void toggleArchive(job)}
    >
      {job.archived_at ? (
        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
      ) : (
        <Archive className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {job.archived_at ? "Restore" : "Archive"}
    </Button>
  ) : null;

  return (
    <div>
      <PageHeader
        title="Jobs"
        description="Open a job to work on its details, skills and posting."
        actions={createButton}
      />

      {loading ? (
        <LoadingRows rows={5} label="Loading jobs" />
      ) : loadError ? (
        <ErrorState
          title="Could not load your jobs"
          description={loadError}
          action={
            <Button variant="outline" onClick={() => void load()}>
              Try again
            </Button>
          }
        />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No jobs yet"
          description="Jobs appear here when you are added to the team."
          action={createButton}
        />
      ) : (
        <>
          {/* Desktop: full table. Hidden under md so the page never scrolls sideways. */}
          <div className="hidden md:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Department</TableHead>
                  <TableHead>Level</TableHead>
                  <TableHead>Requirement period</TableHead>
                  {/* Directive Part 3 §7.2: role type + reports used per analysis on
                      every job row. Typography, not a coloured pill (Part 1
                      §24). */}
                  <TableHead>Role type</TableHead>
                  <TableHead>Posting</TableHead>
                  <TableHead>Status</TableHead>
                  {canArchive ? <TableHead className="text-right">Actions</TableHead> : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {jobs.map((job) => (
                  <TableRow key={job.id}>
                    <TableCell className="font-semibold">
                      <Link
                        href={`/org/jobs/${job.id}`}
                        // A list of jobs is not a list of likely next pages.
                        prefetch={false}
                        className="underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {job.title}
                      </Link>
                    </TableCell>
                    <TableCell>{job.department}</TableCell>
                    <TableCell>{job.grade ?? "Not set"}</TableCell>
                    <TableCell>{job.requirement_period}</TableCell>
                    <TableCell>
                      {job.role_classification === "STEM" ? "STEM" : "Non-STEM"}
                      {" · "}
                      {reportCostLabel(job.credit_cost_per_report)}
                    </TableCell>
                    <TableCell>
                      <PostingWindowChip job={job} />
                    </TableCell>
                    <TableCell>
                      {job.archived_at ? (
                        "Archived"
                      ) : (
                        <StatusBadge status={job.status} />
                      )}
                    </TableCell>
                    {canArchive ? (
                      <TableCell className="text-right">{archiveButton(job)}</TableCell>
                    ) : null}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          {/* Mobile: the same rows, stacked as cards. */}
          <ul className="space-y-3 md:hidden">
            {jobs.map((job) => (
              <li key={job.id}>
                <RowCard
                  title={
                    <Link
                      href={`/org/jobs/${job.id}`}
                      prefetch={false}
                      className="underline-offset-4 hover:underline"
                    >
                      {job.title}
                    </Link>
                  }
                  meta={
                    <>
                      {job.department}, {job.grade ?? "Not set"}
                    </>
                  }
                  actions={archiveButton(job)}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    {job.archived_at ? (
                      <span className="text-xs font-medium">Archived</span>
                    ) : (
                      <StatusBadge status={job.status} />
                    )}
                    <PostingWindowChip job={job} />
                  </div>
                  <p className="text-xs">
                    Requirement period: {job.requirement_period}
                  </p>
                  <p className="text-xs">
                    {job.role_classification === "STEM" ? "STEM" : "Non-STEM"} role
                    {" · "}
                    {reportCostLabel(job.credit_cost_per_report)}
                  </p>
                </RowCard>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
