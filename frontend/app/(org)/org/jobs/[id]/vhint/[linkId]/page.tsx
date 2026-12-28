"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";

import { JobApprovalsCard } from "@/components/access/job-approvals";
import { LoadingText } from "@/components/page-primitives";
import { VHintReportScreen } from "@/components/vhint/report-screen";
import { jobApprovalsClient } from "@/lib/job-access-client";
import { useJobAccess } from "@/lib/use-job-access";

const DECISION = ["hiring_decision"] as const;
/** `?report=` is an application id or nothing: it is put into API paths. */
const APPLICATION_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// The hiring team opens this page in a new tab from the Candidates list, like
// the resume (owner, 2026-12-28).
export default function VHintReportPage() {
  // useSearchParams (a report carried from the earlier job) needs a Suspense boundary.
  return (
    <React.Suspense fallback={<LoadingText lines={12} label="Loading the report" />}>
      <ReportPage />
    </React.Suspense>
  );
}

function ReportPage() {
  const { id, linkId } = useParams<{ id: string; linkId: string }>();
  const asked = useSearchParams().get("report");
  const report = asked && APPLICATION_ID.test(asked) ? asked : linkId;
  const { can } = useJobAccess(id);
  const approvals = React.useMemo(() => jobApprovalsClient(id, linkId), [id, linkId]);

  return (
    <div className="mx-auto max-w-6xl">
      <VHintReportScreen
        linkId={report}
        can={can}
        back={
          <Link className="underline" href={`/org/candidates?job=${id}`}>
            Back to the candidate list
          </Link>
        }
      >
        <JobApprovalsCard client={approvals} workflows={DECISION} can={can} />
      </VHintReportScreen>
    </div>
  );
}
