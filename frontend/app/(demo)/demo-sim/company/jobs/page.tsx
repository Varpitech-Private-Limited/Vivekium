"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Archive, Briefcase, Copy, Plus, RotateCcw, Search } from "lucide-react";

import { EmptyState, InlineError } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { day } from "@/lib/demo-sim/format";
import { duplicateJob, jobStatus, publishBlockers, setArchived, setupOf, workspace, type JobStatus } from "@/lib/demo-sim/hiring";
import { useDemo } from "@/lib/demo-sim/store";
import type { Job } from "@/lib/demo-sim/types";
import { holds } from "@/lib/demo-sim/workspace";
import { DemoPage } from "../../_components/demo-shell";
import { SELECT, useAction } from "./_parts/use-action";

const FILTERS = ["All current", "Draft", "Published", "Closed", "Archived"] as const;
const BADGES: Record<JobStatus, "default" | "brand" | "outline"> = { Published: "default", Draft: "brand", Closed: "outline", Archived: "outline" };

export default function JobsPage() {
  const state = useDemo();
  const router = useRouter();
  const { busy, error, run } = useAction();
  const { me, jobs } = workspace(state);
  const [query, setQuery] = React.useState("");
  const [filter, setFilter] = React.useState<(typeof FILTERS)[number]>("All current");
  const mayEdit = holds(me, "create_job");

  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = jobs.filter((job) => {
    const status = jobStatus(setupOf(state, job.id));
    const text = `${job.title} ${job.department} ${job.location}`.toLowerCase();
    return (filter === "All current" ? status !== "Archived" : status === filter) && words.every((word) => text.includes(word));
  });
  const create = mayEdit ? <Button asChild><Link href="/demo-sim/company/jobs/new"><Plus aria-hidden="true" /> Create JD</Link></Button> : null;

  const duplicate = async (job: Job) => {
    let id = "";
    if (await run(job.id, "Job duplicated", (draft) => { id = duplicateJob(draft, job.id); })) router.push(`/demo-sim/company/jobs/${id}`);
  };

  return (
    <DemoPage title="Jobs" description="Open a job to work on its details, skills and candidates." actions={create}>
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative sm:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
          <Input type="search" className="pl-9" aria-label="Search jobs" placeholder="Title, department or location" value={query} onChange={(event) => setQuery(event.target.value)} />
        </div>
        <select aria-label="Filter by status" className={`${SELECT} sm:w-44`} value={filter} onChange={(event) => setFilter(event.target.value as typeof filter)}>
          {FILTERS.map((item) => <option key={item}>{item}</option>)}
        </select>
        <p role="status" className="text-sm tabular-nums sm:ml-auto">{shown.length} job{shown.length === 1 ? "" : "s"}</p>
      </div>
      <ReadOnlyNotice className="mb-5" canEdit={mayEdit} resource="this company's jobs" />
      <InlineError className="mb-5">{error}</InlineError>
      {shown.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title={jobs.length ? "No jobs match" : "No jobs yet"}
          description={jobs.length ? "Change the search or the status filter." : "Every job you create appears here with its status and candidates."}
          action={jobs.length ? undefined : create}
        />
      ) : (
        <ul className="grid gap-4 lg:grid-cols-2">
          {shown.map((job) => {
            const setup = setupOf(state, job.id);
            const status = jobStatus(setup);
            const applicants = state.applications.filter((item) => item.jobId === job.id).length;
            return (
              <li key={job.id} className="flex flex-col gap-4 rounded-xl border border-border bg-surface p-5 text-sm">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="text-subheading font-semibold"><Link className="underline-offset-4 hover:underline" href={`/demo-sim/company/jobs/${job.id}`}>{job.title}</Link></h2>
                    <p>{job.department}, {job.location}, {job.mode.toLowerCase()}</p>
                  </div>
                  <Badge variant={BADGES[status]}>{status}</Badge>
                </div>
                <p>
                  {setup.grade}. {setup.period}. {setup.publishedAt ? `Published on ${day(setup.publishedAt)}. ` : publishBlockers(job, setup).length ? "Not ready to publish yet. " : "Ready to publish. "}
                  {applicants ? `${applicants} applicant${applicants === 1 ? "" : "s"}.` : "No applicants."}
                </p>
                {mayEdit ? (
                  <div className="mt-auto flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" disabled={busy !== null} aria-label={`Duplicate ${job.title}`} onClick={() => void duplicate(job)}><Copy aria-hidden="true" /> Duplicate</Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy !== null}
                      aria-label={`${status === "Archived" ? "Restore" : "Archive"} ${job.title}`}
                      onClick={() => void run(job.id, status === "Archived" ? "Job restored" : "Job archived", (draft) => setArchived(draft, job.id, status !== "Archived"))}
                    >
                      {status === "Archived" ? <><RotateCcw aria-hidden="true" /> Restore</> : <><Archive aria-hidden="true" /> Archive</>}
                    </Button>
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </DemoPage>
  );
}
