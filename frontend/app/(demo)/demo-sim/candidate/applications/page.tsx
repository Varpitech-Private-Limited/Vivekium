"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FastForward, ListChecks, SkipForward } from "lucide-react";

import { EmptyState, InlineError, LoadingRows } from "@/components/page-primitives";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useToast } from "@/components/ui/toast";
import { advance, findCompany, findJob, moveStage, openThread } from "@/lib/demo-sim/actions";
import { day, moment } from "@/lib/demo-sim/format";
import { act } from "@/lib/demo-sim/store";
import { PARAMETERS, type Application, type Outcome } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";
import { DemoPage } from "../../_components/demo-shell";
import { StageTrack } from "../../_components/stage-track";
import { useCandidate } from "../../_components/use-candidate";

export default function ApplicationsPage() {
  return (
    <React.Suspense fallback={<LoadingRows label="Loading your applications" />}>
      <Applications />
    </React.Suspense>
  );
}

function Applications() {
  const { candidate, state } = useCandidate();
  const focus = useSearchParams().get("application");
  const [withdrawing, setWithdrawing] = React.useState<Application | null>(null);
  const { toast } = useToast();
  const mine = state.applications.filter((a) => a.candidateId === candidate.id);

  return (
    <DemoPage title="Applied Jobs" description="Every role you have applied to, and where each one stands.">
      {focus && !mine.some((a) => a.id === focus) ? (
        <InlineError className="mb-6">The application in your link is not in this list. The demo data may have been reset.</InlineError>
      ) : null}
      {mine.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title="No applications yet"
          description="Roles you apply to appear here with their stage and next step."
          action={<Button asChild><Link href="/demo-sim/candidate">Browse New Jobs</Link></Button>}
        />
      ) : (
        <ul className="grid gap-5 xl:grid-cols-2">
          {mine.map((application) => (
            <li key={application.id}>
              <ApplicationCard application={application} focused={application.id === focus} onWithdraw={() => setWithdrawing(application)} />
            </li>
          ))}
        </ul>
      )}

      <AlertDialog open={withdrawing !== null} onOpenChange={(open) => !open && setWithdrawing(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Withdraw this application?</AlertDialogTitle>
            <AlertDialogDescription>
              The company is told and the application closes. You cannot apply to the same job again.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                const target = withdrawing;
                if (target) void act((draft) => moveStage(draft, target.id, "Closed", "Withdrawn")).then(() => toast({ title: "Application withdrawn" }));
              }}
            >
              Withdraw application
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </DemoPage>
  );
}

function ApplicationCard({ application, focused, onWithdraw }: { application: Application; focused: boolean; onWithdraw: () => void }) {
  const { candidate, state } = useCandidate();
  const router = useRouter();
  const { toast } = useToast();
  const [busy, setBusy] = React.useState(false);
  const card = React.useRef<HTMLDivElement>(null);
  const job = findJob(state, application.jobId);
  const company = findCompany(state, job?.companyId);
  const { stage, outcome, assessment } = application;

  React.useEffect(() => {
    if (focused) card.current?.scrollIntoView?.({ block: "center" });
  }, [focused]);

  const move = async (result?: Outcome) => {
    setBusy(true);
    try {
      await act((draft) => advance(draft, application.id, result));
      toast({ title: "Status moved forward", description: "See Updates and Emails for what the candidate receives." });
    } catch (refused) {
      toast({ title: "The status did not change", description: refused instanceof Error ? refused.message : undefined, variant: "destructive" });
    } finally {
      setBusy(false);
    }
  };

  const assessmentHref = `/demo-sim/candidate/assessment/${application.id}`;
  const write = async () => {
    let thread: string | null = null;
    await act((draft) => {
      thread = openThread(draft, candidate.id, application.jobId);
    });
    router.push(`/demo-sim/candidate/messages?thread=${thread}`);
  };

  return (
    <Card ref={card} className={cn("h-full", focused && "ring-2 ring-ring")}>
      <CardContent className="space-y-5 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-subheading font-semibold">
              <Link className="underline-offset-4 hover:underline" href={`/demo-sim/candidate/jobs/${application.jobId}`}>{job?.title}</Link>
            </h2>
            <p className="text-sm">{company?.name}. Applied {day(application.appliedAt)}</p>
          </div>
          <Badge variant={stage === "Action needed" ? "default" : "brand"}>{outcome ?? stage}</Badge>
        </div>

        <StageTrack application={application} />

        <details className="text-sm">
          <summary className="cursor-pointer rounded font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">History</summary>
          <ol className="mt-3 space-y-2">
            {application.history.map((event, index) => (
              <li key={index}>
                <span className="font-medium">{event.stage}</span>, {moment(event.at)}. {event.note}
              </li>
            ))}
          </ol>
        </details>

        {assessment.report && stage === "Closed" ? (
          assessment.reportDownload ? (
            <section className="rounded-lg border border-border p-4 text-sm" aria-label="Your V-HINT Analysis">
              <h3 className="font-semibold">Your V-HINT Analysis</h3>
              <p className="mt-1">Overall analysis: <strong>{assessment.report.overall}</strong>. {assessment.report.summary}</p>
              <dl className="mt-3 space-y-1.5">
                {PARAMETERS.map((name) => (
                  <div key={name}>
                    <dt className="inline">{name}: </dt>
                    <dd className="inline font-semibold">{assessment.report?.parameters[name].grade}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ) : (
            <p className="text-sm">You chose not to receive a copy of your analysis for this role.</p>
          )
        ) : null}

        <div className="flex flex-wrap gap-2">
          {stage === "Action needed" ? (
            <Button asChild size="sm">
              <Link href={assessmentHref}>{assessment.status === "in progress" ? "Continue assessment" : "Start assessment"}</Link>
            </Button>
          ) : null}
          <Button size="sm" variant="outline" onClick={() => void write()}>Message the company</Button>
          {stage === "Closed" ? null : (
            <Button size="sm" variant="ghost" onClick={onWithdraw}>Withdraw</Button>
          )}
        </div>

        {stage === "Closed" ? null : (
          <fieldset disabled={busy} className="rounded-lg border border-dashed border-input p-4">
            <legend className="px-1 text-sm font-medium">Demo controls</legend>
            <div className="flex flex-wrap gap-2">
              {stage === "Decision" ? (
                <>
                  <Button size="sm" variant="outline" onClick={() => void move("Selected")}><FastForward aria-hidden="true" /> Close as selected</Button>
                  <Button size="sm" variant="outline" onClick={() => void move("Not proceeding")}><FastForward aria-hidden="true" /> Close as not proceeding</Button>
                </>
              ) : (
                <>
                  <Button size="sm" variant="outline" onClick={() => void move()}><FastForward aria-hidden="true" /> Advance status</Button>
                  <Button size="sm" variant="outline" onClick={() => (stage === "Action needed" ? router.push(assessmentHref) : void move())}>
                    <SkipForward aria-hidden="true" /> Next step: {stage === "Action needed" ? "take the assessment" : stage === "Applied" ? "the team reads it" : "get invited"}
                  </Button>
                </>
              )}
            </div>
            <p className="mt-3 text-sm">These act for the hiring team, so you do not have to wait.</p>
          </fieldset>
        )}
      </CardContent>
    </Card>
  );
}
