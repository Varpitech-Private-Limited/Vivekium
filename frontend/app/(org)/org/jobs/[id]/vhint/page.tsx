"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { PageHeader } from "@/components/app-shell";
import { VHintJobPanel } from "@/components/vhint/job-panel";

export default function VHintJobPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="V-HINT Analysis"
        description="Set and lock the job's grade and outcomes, then read each candidate's analysis."
        actions={
          <Link className="text-sm underline" href={`/org/jobs/${id}`}>
            Back to the job
          </Link>
        }
      />
      <VHintJobPanel jobId={id} />
    </div>
  );
}
