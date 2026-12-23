"use client";

/** The job's team and its approvals, for the person looking at it. */
import * as React from "react";

import { JobApprovalsCard } from "@/components/access/job-approvals";
import { JobTeamCard } from "@/components/access/job-team";
import { jobApprovalsClient, jobTeamClient } from "@/lib/job-access-client";
import type { JobAccessState } from "@/lib/use-job-access";

const JOB_WORKFLOWS = ["requisition", "framework"] as const;

export function JobPeople({
  jobId,
  access,
  onChanged,
}: {
  jobId: string;
  access: JobAccessState;
  /** After the team changed: AI Matching asks who is on it. */
  onChanged: () => void;
}) {
  const team = React.useMemo(() => jobTeamClient(jobId), [jobId]);
  const approvals = React.useMemo(() => jobApprovalsClient(jobId), [jobId]);
  return (
    <>
      <JobTeamCard
        client={team}
        onChanged={() => {
          access.reload();
          onChanged();
        }}
      />
      <JobApprovalsCard
        client={approvals}
        workflows={JOB_WORKFLOWS}
        can={access.can}
      />
    </>
  );
}
