"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { EmptyState } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { setupOf, workspace } from "@/lib/demo-sim/hiring";
import { useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../../_components/demo-shell";

/** The job in the address, only if it belongs to the workspace being viewed. */
export function useJob() {
  const { id } = useParams<{ id: string }>();
  const state = useDemo();
  const { me, company, jobs } = workspace(state);
  const job = jobs.find((item) => item.id === id);
  return job && company ? { state, me, company, job, setup: setupOf(state, job.id) } : null;
}

export function JobNotFound() {
  return (
    <DemoPage title="Job not found">
      <EmptyState
        title="This job is not in this workspace"
        description="It may belong to another company, or the demo data may have been reset."
        action={<Button asChild><Link href="/demo-sim/company/jobs">See all jobs</Link></Button>}
      />
    </DemoPage>
  );
}
