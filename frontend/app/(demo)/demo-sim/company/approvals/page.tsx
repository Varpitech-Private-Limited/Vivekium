"use client";

import { ApprovalsInbox } from "@/components/access/approvals-inbox";
import { demoApprovals } from "@/lib/demo-sim/access";
import { useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";

const jobHref = (jobId: string) => `/demo-sim/company/jobs/${jobId}`;

export default function ApprovalsPage() {
  const { session } = useDemo();
  return (
    <DemoPage title="Approvals" description="Requisitions, skills and outcomes, and hiring decisions that wait for you.">
      {/* Keyed, so another person's list is read again. */}
      <ApprovalsInbox key={session.company} client={demoApprovals} jobHref={jobHref} />
    </DemoPage>
  );
}
