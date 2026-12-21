"use client";

// One candidate's V-HINT Analysis, drawn by the product's own report view,
// with the evidence, the suggested next step and the employer checks.
import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Download } from "lucide-react";

import { JobApprovalsCard } from "@/components/access/job-approvals";
import { EmptyState, InlineError, LoadingRows, Section } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { VHintReportView } from "@/components/vhint/report";
import { demoJobApprovals } from "@/lib/demo-sim/access";
import { findCandidate } from "@/lib/demo-sim/actions";
import { day } from "@/lib/demo-sim/format";
import { advanceForCompany, employersToAsk, NEXT_STEP, recordDecision, sendCheck } from "@/lib/demo-sim/hiring";
import { buildReport, evidenceOf, reportText } from "@/lib/demo-sim/hiring-report";
import { CHECK_ITEMS } from "@/lib/demo-sim/seed-hiring";
import { act, useDemo, useLoaded } from "@/lib/demo-sim/store";
import type { Application, Candidate } from "@/lib/demo-sim/types";
import { holds } from "@/lib/demo-sim/workspace";
import { DemoPage } from "../../../../../_components/demo-shell";
import { downloadText } from "../../../../../_components/use-candidate";
import { useAction } from "../../../_parts/use-action";
import { JobNotFound, useJob } from "../../../_parts/use-job";

const DECISION = ["hiring_decision"] as const;
const GROUPS = [
  { key: "said", title: "Said by the candidate", empty: "The candidate's own words are not held for this sample." },
  { key: "confirmed", title: "Confirmed by someone else", empty: "Nothing has been confirmed by anybody else yet." },
  { key: "interpreted", title: "Our interpretation", empty: "There is nothing to interpret yet." },
] as const;

export default function VHintReportPage() {
  const { id, applicationId } = useParams<{ id: string; applicationId: string }>();
  const approvals = React.useMemo(() => demoJobApprovals(id, applicationId), [id, applicationId]);
  const found = useJob();
  const loaded = useLoaded();
  const { busy, error, run } = useAction();
  if (!found) return <JobNotFound />;
  const { state, me, job } = found;
  const application = state.applications.find((item) => item.id === applicationId && item.jobId === job.id);
  const candidate = findCandidate(state, application?.candidateId ?? null);
  const report = application && buildReport(state, application);
  const grade = application?.assessment.report?.overall;

  if (!application || !candidate || !report || !grade) {
    const waiting = application?.stage === "Action needed" && holds(me, "update_pipeline_status");
    return (
      <DemoPage title="V-HINT Analysis">
        <EmptyState
          title={application ? "No analysis yet" : "This candidate is not on this job"}
          description={application ? `${candidate?.profile.name} has not finished the assessment. The analysis appears here when they do.` : "The demo data may have been reset."}
          action={
            waiting ? (
              <Button disabled={busy !== null} onClick={() => void run("finish", "The assessment is complete", (draft) => advanceForCompany(draft, application.id))}>Demo control: take the assessment for them</Button>
            ) : (
              <Button asChild><Link href={`/demo-sim/company/jobs/${job.id}?tab=candidates`}>Back to the candidates</Link></Button>
            )
          }
        />
        <InlineError className="mt-4">{error}</InlineError>
      </DemoPage>
    );
  }
  if (!loaded) return <LoadingRows rows={5} label="Loading the analysis" />;

  const evidence = evidenceOf(state, application);
  const step = NEXT_STEP[grade];
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link className="text-sm font-medium underline underline-offset-4" href={`/demo-sim/company/jobs/${job.id}/vhint`}>Back to the candidate list</Link>
        <Button size="sm" variant="outline" onClick={() => downloadText("v-hint-analysis.txt", reportText(report))}><Download aria-hidden="true" /> Download</Button>
      </div>
      {/* The decision panel shows the sentence when one is refused. */}
      <VHintReportView report={report} onDecide={(choice, reason) => act((draft) => recordDecision(draft, application.id, choice, reason))} />
      <Section title="Suggested next step">
        <p className="text-sm"><strong>{step.words}.</strong> {step.why} A person makes the decision.</p>
      </Section>
      <Section title="What this rests on" description="Each line is kept with its source, so you can see what was said, what was confirmed and what we read into it.">
        <div className="space-y-6">
          {GROUPS.map(({ key, title, empty }) => (
            <section key={key} aria-labelledby={`evidence-${key}`} className="text-sm">
              <h3 id={`evidence-${key}`} className="font-semibold">{title}</h3>
              {evidence[key].length ? (
                <ul className="mt-2 space-y-2">
                  {evidence[key].map((line, index) => <li key={index} className="rounded-lg bg-secondary p-3"><p>{line.text}</p><p className="mt-1 font-medium">{line.source}</p></li>)}
                </ul>
              ) : <p className="mt-1">{empty}</p>}
            </section>
          ))}
        </div>
      </Section>
      <JobApprovalsCard key={me?.id} client={approvals} workflows={DECISION} can={(capability) => holds(me, capability)} />
      <ChecksCard application={application} candidate={candidate} mayAsk={holds(me, "manage_bgv")} />
    </div>
  );
}

function ChecksCard({ application, candidate, mayAsk }: { application: Application; candidate: Candidate; mayAsk: boolean }) {
  const state = useDemo();
  const { busy, error, run } = useAction();
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId);
  const toAsk = employersToAsk(state, candidate);
  return (
    <Section title="Background verification" description="What previous employers confirmed, in their own answers. Only the last two employers are asked." contentClassName="space-y-5 text-sm">
      {checks.length + toAsk.length === 0 ? <p>The candidate has not listed a previous employer.</p> : null}
      {checks.map((check) => (
        <section key={check.id} aria-label={check.employer} className="space-y-3 rounded-lg border border-border p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div><h3 className="font-semibold">{check.employer}</h3><p>{check.title}, {check.from} to {check.to}</p></div>
            <Badge variant={check.answeredAt ? "default" : "outline"}>{check.answeredAt ? "Reply received" : "Waiting for a reply"}</Badge>
          </div>
          {check.answeredAt ? (
            <>
              <p>Answered on {day(check.answeredAt)}.</p>
              <dl className="space-y-2">
                {CHECK_ITEMS.map((item) => (
                  <div key={item.key}><dt>{item.label}</dt><dd className="font-semibold">{check.answers[item.key] === undefined ? "Not answered" : check.answers[item.key] ? "Confirmed" : "Cannot confirm"}</dd></div>
                ))}
              </dl>
            </>
          ) : (
            <>
              <p className="break-words">Asked on {day(check.sentAt)} at {check.hrEmail}.</p>
              <Button asChild size="sm" variant="outline"><Link href={`/demo-sim/verify-employment/${check.token}`}>Demo control: answer as {check.employer}</Link></Button>
            </>
          )}
        </section>
      ))}
      {toAsk.map((employer) => (
        <section key={employer.company} aria-label={employer.company} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-4">
          <div><h3 className="font-semibold">{employer.company}</h3><p>{employer.title}, {employer.from} to {employer.to}. Not asked yet.</p></div>
          {mayAsk ? (
            <Button size="sm" variant="outline" disabled={busy !== null} aria-label={`Send the inquiry to ${employer.company}`} onClick={() => void run(employer.company, "Inquiry sent", (draft) => sendCheck(draft, candidate.id, employer.company))}>
              {busy === employer.company ? "Sending" : "Send inquiry"}
            </Button>
          ) : null}
        </section>
      ))}
      <InlineError>{error}</InlineError>
    </Section>
  );
}
