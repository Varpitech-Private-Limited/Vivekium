"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowUpDown, LayoutDashboard } from "lucide-react";

import { ExportXlsxButton } from "@/components/export-xlsx-button";
import { EmptyState, Section } from "@/components/page-primitives";
import { jobVolumes, type JobVolumes } from "@/lib/demo-sim/dashboard";
import { DataTable } from "../../_components/data-table";
import { CompanyPage, useWorkspace } from "../../_components/workspace";

const STAGES: { key: "applied" | "invited" | "deciding" | "selected"; label: string; hint: string }[] = [
  { key: "applied", label: "Applied", hint: "Everyone who applied, whatever happened next" },
  { key: "invited", label: "Taken forward", hint: "Invited to the assessment" },
  { key: "deciding", label: "With the hiring team", hint: "Assessment finished, waiting for a decision" },
  { key: "selected", label: "Selected", hint: "Chosen for the role" },
];

/** Facts about a row of counts. Nothing here is a judgement about a candidate. */
function reason(job: JobVolumes): string | null {
  if (job.deciding) return job.deciding === 1 ? "One candidate is waiting for a decision" : `${job.deciding} candidates are waiting for a decision`;
  if (job.applied && !job.invited) return "Candidates are waiting and none have been taken forward yet";
  return null;
}

export default function CompanyDashboardPage() {
  const { state, company } = useWorkspace();
  const [sort, setSort] = React.useState<{ key: keyof JobVolumes; desc: boolean }>({ key: "applied", desc: true });
  const jobs = company ? jobVolumes(state, company.id) : [];
  const sorted = [...jobs].sort((a, b) => {
    const [left, right] = [a[sort.key], b[sort.key]];
    const order = typeof left === "string" ? left.localeCompare(String(right)) : left - Number(right);
    return sort.desc ? -order : order;
  });
  const attention = jobs.flatMap((job) => {
    const why = reason(job);
    return why ? [{ job, why }] : [];
  });
  const open = (job: JobVolumes) => (
    <Link href={`/demo-sim/company/jobs/${job.id}`} className="underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">{job.title}</Link>
  );
  const header = (key: keyof JobVolumes, label: string) => (
    <button
      key={key}
      type="button"
      className="inline-flex items-center gap-1.5 font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      onClick={() => setSort((now) => ({ key, desc: now.key === key ? !now.desc : key !== "title" }))}
    >
      {label}
      <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
      <span className="sr-only">{sort.key === key ? (sort.desc ? ", sorted descending" : ", sorted ascending") : ", not sorted"}</span>
    </button>
  );

  return (
    <CompanyPage
      title="Dashboard"
      description="Counts from the sample jobs in this demo. They change as you work."
      needs={["view_dashboard"]}
      actions={<ExportXlsxButton fileName="demo-dashboard" rows={jobs.map(({ id: _id, ...row }) => row)} />}
    >
      {jobs.length === 0 ? (
        <EmptyState icon={LayoutDashboard} title="No jobs yet" description="Once this company posts a job, its counts appear here." />
      ) : (
        <div className="space-y-6">
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Section title="Where your candidates are" description="Everyone in the pipeline across this company's jobs.">
              <ol className="divide-y divide-border">
                {STAGES.map((stage) => (
                  <li key={stage.key} className="flex items-baseline justify-between gap-4 py-3">
                    <span><span className="block text-sm font-semibold">{stage.label}</span><span className="text-xs">{stage.hint}</span></span>
                    <span className="text-2xl font-semibold tabular-nums">{jobs.reduce((sum, job) => sum + job[stage.key], 0)}</span>
                  </li>
                ))}
              </ol>
            </Section>
            <Section title="Worth a look first" description="Drawn from the same counts. Nothing here is a judgement about a candidate.">
              {attention.length === 0 ? <p className="text-sm">Nothing is waiting on your team.</p> : null}
              <ul className="divide-y divide-border">
                {attention.map(({ job, why }) => (
                  <li key={job.id} className="py-3 text-sm"><span className="block font-semibold">{open(job)}</span>{why}</li>
                ))}
              </ul>
              <p className="mt-4 border-t border-border pt-4 text-sm">Jobs in this workspace: <strong>{jobs.length}</strong></p>
            </Section>
          </div>
          <section className="space-y-3">
            <h2 className="text-subheading font-semibold">Every job, stage by stage</h2>
            <DataTable
              label="Counts for each job"
              columns={[header("title", "Job"), ...STAGES.map((stage) => header(stage.key, stage.label))]}
              rows={sorted.map((job) => ({ key: job.id, cells: [open(job), ...STAGES.map((stage) => job[stage.key])] }))}
            />
          </section>
        </div>
      )}
    </CompanyPage>
  );
}
