"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowUpDown, LayoutDashboard } from "lucide-react";

import { ExportXlsxButton } from "@/components/export-xlsx-button";
import { EmptyState } from "@/components/page-primitives";
import { jobVolumes, type JobVolumes } from "@/lib/demo-sim/dashboard";
import { DataTable } from "../../_components/data-table";
import { SELECT } from "../jobs/_parts/use-action";
import { CompanyPage, useWorkspace } from "../../_components/workspace";

const STAGES: { key: "applied" | "invited" | "deciding" | "selected"; label: string }[] = [
  { key: "applied", label: "Applied" },
  { key: "invited", label: "Invited" },
  { key: "deciding", label: "Awaiting decision" },
  { key: "selected", label: "Selected" },
];

export default function CompanyDashboardPage() {
  const { state } = useWorkspace();
  const [sort, setSort] = React.useState<{ key: keyof JobVolumes; desc: boolean }>({ key: "applied", desc: true });
  const jobs = jobVolumes(state);
  const sorted = [...jobs].sort((a, b) => {
    const [left, right] = [a[sort.key], b[sort.key]];
    const order = typeof left === "string" ? left.localeCompare(String(right)) : left - Number(right);
    return sort.desc ? -order : order;
  });
  const [only, setOnly] = React.useState("");
  const shown = only ? sorted.filter((job) => job.id === only) : sorted;
  const total = (key: (typeof STAGES)[number]["key"]) => shown.reduce((sum, job) => sum + job[key], 0);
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
      actions={<ExportXlsxButton fileName="demo-dashboard" rows={shown.map(({ id: _id, ...row }) => row)} />}
    >
      {jobs.length === 0 ? (
        <EmptyState icon={LayoutDashboard} title="No jobs yet" description="Once this company posts a job, its counts appear here." />
      ) : (
        <div className="space-y-6">
          <label className="flex max-w-xl flex-col gap-1.5 text-sm font-semibold">
            Job
            <select className={SELECT} value={only} onChange={(event) => setOnly(event.target.value)}>
              <option value="">All jobs</option>
              {jobs.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}
            </select>
          </label>
          <DataTable
            label="People per stage"
            columns={[header("title", "Job"), ...STAGES.map((stage) => header(stage.key, stage.label))]}
            rows={[
              ...shown.map((job) => ({ key: job.id, cells: [open(job), ...STAGES.map((stage) => job[stage.key])] })),
              ...(only ? [] : [{ key: "total", cells: [<strong key="t">All jobs</strong>, ...STAGES.map((stage) => <strong key={stage.key}>{total(stage.key)}</strong>)] }]),
            ]}
          />
        </div>
      )}
    </CompanyPage>
  );
}
