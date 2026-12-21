"use client";

// One job: its description and publishing, and its candidates.
import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { JobApprovalsCard } from "@/components/access/job-approvals";
import { JobTeamCard } from "@/components/access/job-team";
import { LoadingRows } from "@/components/page-primitives";
import { demoJobApprovals, demoTeam } from "@/lib/demo-sim/access";
import { holds, type StaffMember } from "@/lib/demo-sim/workspace";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { frozenReason, jobStatus } from "@/lib/demo-sim/hiring";
import { DemoPage } from "../../../_components/demo-shell";
import { JdTab } from "../_parts/jd-tab";
import { Funnel, Pipeline } from "../_parts/pipeline";
import { JobNotFound, useJob } from "../_parts/use-job";

const TABS = { jd: "Job description", team: "Team", candidates: "Candidates" };
const JOB_WORKFLOWS = ["requisition", "framework"] as const;

export default function JobPage() {
  return (
    <React.Suspense fallback={<LoadingRows label="Loading the job" />}>
      <JobDetail />
    </React.Suspense>
  );
}

function JobDetail() {
  const found = useJob();
  const wanted = useSearchParams().get("tab") ?? "";
  const [tab, setTab] = React.useState(wanted in TABS ? wanted : "jd");
  if (!found) return <JobNotFound />;

  const { state, me, company, job, setup } = found;
  const applications = state.applications.filter((item) => item.jobId === job.id);
  return (
    <DemoPage title={job.title} description={`${job.department}, ${job.location}, ${job.mode.toLowerCase()}. ${setup.grade}.`} actions={<Badge variant="brand">{jobStatus(setup)}</Badge>}>
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label="Job sections" className="mb-6 h-auto">
          {Object.entries(TABS).map(([value, label]) => <TabsTrigger key={value} value={value} className="min-h-10">{label}</TabsTrigger>)}
        </TabsList>
        {/* Kept mounted, so changing tabs never loses a half-written edit. */}
        <TabsContent value="jd" forceMount className="data-[state=inactive]:hidden">
          <JdTab job={job} setup={setup} company={company} me={me} frozen={frozenReason(state, job.id)} />
        </TabsContent>
        <TabsContent value="team">
          <TeamTab key={me?.id} jobId={job.id} me={me} />
        </TabsContent>
        <TabsContent value="candidates" forceMount className="space-y-6 data-[state=inactive]:hidden">
          <Funnel applications={applications} />
          <p className="text-sm"><Link className="font-medium underline underline-offset-4" href={`/demo-sim/company/jobs/${job.id}/vhint`}>V-HINT Analysis: job settings and candidates</Link></p>
          <Pipeline
            applications={applications}
            empty={{ title: "No applicants yet", description: setup.publishedAt ? "Share the application link on the Job description tab. People who apply appear here." : "Candidates appear here after the job is published and shared." }}
          />
        </TabsContent>
      </Tabs>
    </DemoPage>
  );
}

/** The product's own screens over the demo's data. Keyed by person: each reads their own answer. */
function TeamTab({ jobId, me }: { jobId: string; me: StaffMember | undefined }) {
  const team = React.useMemo(() => demoTeam(jobId), [jobId]);
  const approvals = React.useMemo(() => demoJobApprovals(jobId), [jobId]);
  return (
    <>
      <JobTeamCard client={team} />
      <JobApprovalsCard client={approvals} workflows={JOB_WORKFLOWS} can={(capability) => holds(me, capability)} />
    </>
  );
}
