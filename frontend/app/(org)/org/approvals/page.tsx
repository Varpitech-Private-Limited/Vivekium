"use client";

import { ApprovalsInbox } from "@/components/access/approvals-inbox";
import { PageHeader } from "@/components/app-shell";
import { approvalsClient } from "@/lib/job-access-client";

const jobHref = (jobId: string) => `/org/jobs/${jobId}`;

export default function ApprovalsPage() {
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Approvals"
        description="Requisitions, skills and outcomes, and hiring decisions that wait for you."
      />
      <ApprovalsInbox client={approvalsClient} jobHref={jobHref} />
    </div>
  );
}
