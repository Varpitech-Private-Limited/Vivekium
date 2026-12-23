"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { JobApprovalsCard } from "@/components/access/job-approvals";
import { VHintReportScreen } from "@/components/vhint/report-screen";
import { jobApprovalsClient } from "@/lib/job-access-client";
import { useJobAccess } from "@/lib/use-job-access";

const DECISION = ["hiring_decision"] as const;

export default function VHintReportPage() {
  const { id, linkId } = useParams<{ id: string; linkId: string }>();
  const { can } = useJobAccess(id);
  const approvals = React.useMemo(() => jobApprovalsClient(id, linkId), [id, linkId]);

  return (
    <div className="mx-auto max-w-6xl">
      <p className="mb-4 text-body">
        <Link className="underline" href={`/org/jobs/${id}/vhint`}>
          Back to the candidate list
        </Link>
      </p>
      <VHintReportScreen linkId={linkId} can={can}>
        <JobApprovalsCard client={approvals} workflows={DECISION} can={can} />
      </VHintReportScreen>
    </div>
  );
}
