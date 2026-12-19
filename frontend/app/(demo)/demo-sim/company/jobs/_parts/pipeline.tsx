"use client";

// Candidates and what the hiring team does with them. Used by one job's
// Candidates tab and by the Candidates page across every job.
import * as React from "react";
import Link from "next/link";
import { FastForward, MessageSquare, Send, UserRound } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { EmptyState, InlineError } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { findCandidate, findJob, moveStage } from "@/lib/demo-sim/actions";
import { day, moment } from "@/lib/demo-sim/format";
import { advanceForCompany, aiMatch, canInvite, inviteToAssessment, setupOf, workspace, writeToCandidate } from "@/lib/demo-sim/hiring";
import { update, useDemo } from "@/lib/demo-sim/store";
import { STAGES, type Application, type DemoState, type Stage } from "@/lib/demo-sim/types";
import { holds } from "@/lib/demo-sim/workspace";
import { StageTrack } from "../../../_components/stage-track";
import { SELECT, useAction } from "./use-action";

const OPEN_STAGES = STAGES.filter((stage) => stage !== "Closed");

/** The conversation about this application, if anybody has written. */
function threadOf(state: DemoState, application: Application) {
  const job = findJob(state, application.jobId);
  return state.threads.find((thread) => thread.candidateId === application.candidateId && thread.companyId === job?.companyId && thread.subject === job?.title);
}

/** How many people are in each stage. */
export function Funnel({ applications }: { applications: Application[] }) {
  return (
    <dl aria-label="Candidates in each stage" className="grid grid-cols-2 gap-3 sm:grid-cols-5">
      {STAGES.map((stage) => (
        <div key={stage} className="rounded-lg border border-border bg-surface p-3 text-sm">
          <dt>{stage}</dt>
          <dd className="text-heading font-semibold tabular-nums">{applications.filter((item) => item.stage === stage).length}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Pipeline({ applications, showJob = false, empty }: { applications: Application[]; showJob?: boolean; empty: { title: string; description: string } }) {
  const { me } = workspace(useDemo());
  const { busy, error, run } = useAction();
  const [picked, setPicked] = React.useState<string[]>([]);
  const mayMove = holds(me, "update_pipeline_status");
  const ready = applications.filter((item) => picked.includes(item.id) && canInvite(item)).map((item) => item.id);

  if (applications.length === 0) return <EmptyState icon={UserRound} {...empty} />;
  return (
    <div className="space-y-4">
      <ReadOnlyNotice canEdit={mayMove} resource="where each candidate stands" />
      {mayMove ? (
        <div className="flex flex-wrap items-center gap-3">
          <Button
            disabled={busy !== null || ready.length === 0}
            onClick={() => void run("invite", "Assessment invitations sent", (draft) => inviteToAssessment(draft, ready)).then((sent) => sent && setPicked([]))}
          >
            <Send aria-hidden="true" /> {busy ? "Sending" : "Send assessment invitations"}
          </Button>
          <p className="text-sm" role="status">{ready.length ? `${ready.length} selected.` : "Tick candidates below, then send their assessment invitations."}</p>
        </div>
      ) : null}
      <InlineError>{error}</InlineError>
      <ul className="space-y-4">
        {applications.map((application) => (
          <Row
            key={application.id}
            application={application}
            showJob={showJob}
            mayMove={mayMove}
            picked={picked.includes(application.id)}
            onPick={(on) => setPicked((all) => (on ? [...all, application.id] : all.filter((id) => id !== application.id)))}
          />
        ))}
      </ul>
    </div>
  );
}

function Row({ application, showJob, mayMove, picked, onPick }: { application: Application; showJob: boolean; mayMove: boolean; picked: boolean; onPick: (on: boolean) => void }) {
  const state = useDemo();
  const { busy, error, run } = useAction();
  const [writing, setWriting] = React.useState(false);
  const candidate = findCandidate(state, application.candidateId);
  const job = findJob(state, application.jobId);
  if (!candidate || !job) return null;

  const { name, headline, city, preferences } = candidate.profile;
  const { grade, shown } = aiMatch(setupOf(state, job.id), candidate);
  const { id, stage, outcome, assessment } = application;
  const invitable = mayMove && canInvite(application);
  const mayWrite = holds(workspace(state).me, "use_conversations");

  return (
    <li className="space-y-5 rounded-xl border border-border bg-surface p-4 text-sm sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          {invitable ? (
            <input type="checkbox" className="mt-1 h-4 w-4 shrink-0" aria-label={`Select ${name} for the assessment`} checked={picked} onChange={(event) => onPick(event.target.checked)} />
          ) : null}
          <div className="min-w-0">
            <p className="text-subheading font-semibold">{name}</p>
            <p>{[headline || "Profile not finished", city].filter(Boolean).join(", ")}</p>
            {showJob ? <Link className="font-medium underline underline-offset-4" href={`/demo-sim/company/jobs/${job.id}?tab=candidates`}>{job.title}</Link> : null}
            <p>Applied {day(application.appliedAt)}. Notice period: {preferences.noticePeriod || "not given"}.</p>
          </div>
        </div>
        <Badge variant={stage === "Action needed" ? "default" : "brand"}>{outcome ?? stage}</Badge>
      </div>

      <StageTrack application={application} />

      <dl className="grid gap-3 sm:grid-cols-3">
        <div>
          <dt className="font-semibold">AI Match</dt>
          <dd>{grade}. {shown.length ? `Names ${shown.join(", ")}.` : "No must-have skill is named in the profile."}</dd>
        </div>
        <div>
          <dt className="font-semibold">V-HINT Analysis</dt>
          <dd>
            {assessment.report ? (
              <Link className="font-medium underline underline-offset-4" href={`/demo-sim/company/jobs/${job.id}/vhint/${id}`}>
                Overall analysis: {assessment.report.overall}<span className="sr-only"> for {name}</span>
              </Link>
            ) : stage === "Action needed" ? "Waiting for the candidate" : "Not assessed"}
          </dd>
        </div>
        <div>
          <dt className="font-semibold">Hiring manager&apos;s decision</dt>
          <dd>{state.hiring.decisions[id]?.choice ?? "Not recorded"}</dd>
        </div>
      </dl>

      <InlineError>{error}</InlineError>
      {mayMove || mayWrite ? (
        <div className="flex flex-wrap items-center gap-2">
          {!mayMove || stage === "Closed" ? null : (
            <>
              <select
                aria-label={`Move ${name} to a stage`}
                className={`${SELECT} sm:w-44`}
                disabled={busy !== null}
                value={stage}
                onChange={(event) => {
                  const next = event.target.value as Stage;
                  void run("move", `${name} moved to ${next}`, (draft) => (next === "Action needed" ? inviteToAssessment(draft, [id]) : moveStage(draft, id, next)));
                }}
              >
                {OPEN_STAGES.map((item) => <option key={item}>{item}</option>)}
              </select>
              {invitable ? (
                <Button size="sm" variant="outline" disabled={busy !== null} aria-label={`Invite ${name} to the assessment`} onClick={() => void run("assess", `${name} is invited to the assessment`, (draft) => inviteToAssessment(draft, [id]))}>
                  Invite to assessment
                </Button>
              ) : null}
              <ConfirmButton
                size="sm"
                variant="outline"
                destructive={false}
                disabled={busy !== null}
                aria-label={`Select ${name} for the job`}
                title={`Select ${name}?`}
                description={`${name} is told they were chosen for ${job.title}, and the application closes.`}
                confirmLabel="Select candidate"
                onConfirm={() => void run("select", `${name} is selected`, (draft) => moveStage(draft, id, "Closed", "Selected"))}
              >
                Select candidate
              </ConfirmButton>
              <ConfirmButton
                size="sm"
                variant="outline"
                disabled={busy !== null}
                aria-label={`Do not proceed with ${name}`}
                title={`Do not proceed with ${name}?`}
                description={`${name} is thanked and told the application for ${job.title} is closed.`}
                confirmLabel="Do not proceed"
                onConfirm={() => void run("reject", `${name} has been told`, (draft) => moveStage(draft, id, "Closed", "Not proceeding"))}
              >
                Do not proceed
              </ConfirmButton>
            </>
          )}
          {mayWrite ? (
            <Button size="sm" variant="outline" aria-label={`Message ${name}`} onClick={() => setWriting(true)}>
              <MessageSquare aria-hidden="true" /> {threadOf(state, application)?.unreadByCompany ? "Message (new reply)" : "Message"}
            </Button>
          ) : null}
        </div>
      ) : null}

      <details>
        <summary className="cursor-pointer rounded font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">History</summary>
        <ol className="mt-3 space-y-2">
          {application.history.map((event, index) => <li key={index}><span className="font-medium">{event.stage}</span>, {moment(event.at)}. {event.note}</li>)}
        </ol>
      </details>

      {stage === "Closed" || !mayMove ? null : (
        <fieldset disabled={busy !== null} className="rounded-lg border border-dashed border-input p-4">
          <legend className="px-1 font-medium">Demo controls</legend>
          <Button size="sm" variant="outline" aria-label={`Advance status for ${name}`} onClick={() => void run("advance", "Status moved forward", (draft) => advanceForCompany(draft, id))}>
            <FastForward aria-hidden="true" /> Advance status
          </Button>
          <p className="mt-3">{stage === "Action needed" ? "This takes the assessment for the candidate, with sample answers." : "This moves one stage forward, so you do not have to wait."}</p>
        </fieldset>
      )}
      {writing ? <MessageDialog application={application} name={name} onClose={() => setWriting(false)} /> : null}
    </li>
  );
}

function MessageDialog({ application, name, onClose }: { application: Application; name: string; onClose: () => void }) {
  const state = useDemo();
  const { busy, error, run } = useAction();
  const [body, setBody] = React.useState("");
  const [checked, setChecked] = React.useState(false);
  const thread = threadOf(state, application);
  const unreadId = thread?.unreadByCompany ? thread.id : null;

  React.useEffect(() => {
    if (!unreadId) return;
    update((draft) => {
      const row = draft.threads.find((item) => item.id === unreadId);
      if (row) row.unreadByCompany = false;
    });
  }, [unreadId]);

  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!body.trim()) return;
    if (!(await run("send", "Message sent", (draft) => writeToCandidate(draft, application, body.trim())))) return;
    setBody("");
    setChecked(false);
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[88vh] max-w-xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Message {name}</DialogTitle>
          <DialogDescription>About {findJob(state, application.jobId)?.title}. It appears in the candidate&apos;s Messages.</DialogDescription>
        </DialogHeader>
        {thread?.messages.length ? (
          <ol aria-label={`Conversation with ${name}`} className="space-y-3 text-sm">
            {thread.messages.map((message, index) => (
              <li key={index} className="rounded-lg bg-secondary p-3">
                <p className="font-medium">{message.name}, {moment(message.at)}</p>
                <p className="whitespace-pre-line break-words">{message.body}</p>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-sm">No messages yet.</p>
        )}
        <form onSubmit={send} noValidate className="space-y-4">
          <FormField label="Your message" htmlFor="candidate-message" required error={checked && !body.trim() ? "Write a message." : null}>
            <Textarea id="candidate-message" rows={4} maxLength={2000} value={body} onChange={(event) => setBody(event.target.value)} />
          </FormField>
          <InlineError>{error}</InlineError>
          <Button type="submit" disabled={busy !== null}>{busy ? "Sending" : "Send message"}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
