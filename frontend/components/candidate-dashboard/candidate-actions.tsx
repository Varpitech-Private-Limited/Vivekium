"use client";

/**
 * The job-level actions on the Candidates page: add resumes from the databank,
 * run AI matching, and invite the ticked candidates.
 *
 * Split in two on purpose. `CandidateToolbar` acts on the JOB (upload, match)
 * and sits above the filters; `InvitationBar` acts on the SELECTION and sits
 * directly above the table it reads from (owner, 2026-12-21: "Send assessment
 * invitation should be there just above the table").
 */

import * as React from "react";
import { Loader2, Send, Sparkles } from "lucide-react";

import { apiGet, apiPost } from "@/lib/api";
import type { MatchingTaskStatus, RankedCandidate } from "@/lib/types";
import type { AiTransportState, CarriesAiActivity } from "@/lib/ai-activity";
import { backoffDelay, pollFailure, whenVisible } from "@/lib/visible-poll";
import { VivekiumAiMark } from "@/components/brand";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { DatabankUpload } from "@/components/databank-upload";
import { AiActivityIndicator, useAiActivity } from "@/components/ai-activity";
import {
  MatchingReasoning,
  type MatchingProgress,
} from "@/components/matching-reasoning";

type MatchingState = "idle" | "running" | "done" | "error";

/** One poll period, longer after failures, then however long the tab stays hidden. */
async function pause(failures = 0) {
  await new Promise((resolve) => window.setTimeout(resolve, backoffDelay(1500, failures)));
  await whenVisible();
}

/** Upload and AI matching for one job. */
export function CandidateToolbar({
  jobId,
  canUpload,
  canMatch,
  onChanged,
}: {
  jobId: string;
  canUpload: boolean;
  canMatch: boolean;
  /** Called when the candidate list may have changed. */
  onChanged: () => void;
}) {
  const { toast } = useToast();
  const [state, setState] = React.useState<MatchingState>("idle");
  const [message, setMessage] = React.useState("");
  const [progress, setProgress] = React.useState<MatchingProgress | null>(null);
  // The dispatched run id, which is also this AI operation's activity id, so
  // a second run started from another tab cannot repaint this one.
  const [runId, setRunId] = React.useState("");
  const activity = useAiActivity(runId);
  // The poll loop closes over the render it started in; the ref always holds
  // the current run's view so payloads are never filed under the previous run.
  const activityRef = React.useRef(activity);
  activityRef.current = activity;

  // Which watch is current; one left behind stops asking and says nothing.
  const watch = React.useRef(0);

  // A different job is a different run: never show one job's progress under
  // another's title.
  React.useEffect(() => {
    setState("idle");
    setMessage("");
    setProgress(null);
    setRunId("");
    return () => {
      watch.current += 1;
    };
  }, [jobId]);

  const runMatching = async () => {
    const ticket = ++watch.current;
    let started = false;
    setState("running");
    setProgress(null);
    setRunId("");
    setMessage("Starting the run.");
    try {
      const res = await apiPost<{ candidate_count: number; task_id: string }>(
        `/matching/jobs/${jobId}/run`
      );
      if (ticket !== watch.current) return;
      started = true;
      setRunId(res.task_id);
      let failures = 0;
      let finished = false;
      let finalState = "PENDING";
      // A degradation never un-happens within a run, and the terminal poll
      // does not carry the stage payload, so a reason seen once is kept.
      let degraded = false;
      let degradedReasons: string[] = [];
      let latest = null as MatchingProgress | null;
      for (let attempt = 0; attempt < 240; attempt += 1) {
        let status: MatchingTaskStatus & CarriesAiActivity;
        try {
          status = await apiGet<MatchingTaskStatus & CarriesAiActivity>(
            `/matching/jobs/${jobId}/tasks/${res.task_id}`
          );
          failures = 0;
        } catch (error) {
          if (pollFailure(error) === "stop") throw error;
          if (ticket !== watch.current) return;
          // The run goes on without us: one unanswered read is not its end.
          failures += 1;
          setMessage("Status is unavailable right now. Trying again.");
          await pause(failures);
          if (ticket !== watch.current) return;
          continue;
        }
        if (ticket !== watch.current) return;
        finalState = status.state;
        degraded = degraded || Boolean(status.degraded);
        for (const reason of status.degraded_reasons ?? []) {
          if (!degradedReasons.includes(reason)) {
            degradedReasons = [...degradedReasons, reason];
          }
        }
        activityRef.current.report(
          status.activity,
          status.state as AiTransportState
        );
        // A finished run whose list is all pending is the server saying it no
        // longer holds the stage record, so the last real list stays shown.
        const describesRun =
          !status.done ||
          (status.stages ?? []).some((stage) => stage.status !== "pending");
        if (status.stages?.length && describesRun) {
          latest = {
            stages: status.stages,
            candidate_count: status.candidate_count ?? 0,
            scored_count: status.scored_count ?? 0,
            degraded,
            degraded_reasons: degradedReasons,
          };
        } else if (latest) {
          latest = { ...latest, degraded, degraded_reasons: degradedReasons };
        }
        if (latest) setProgress(latest);
        setMessage(
          status.state === "PENDING"
            ? "Waiting for a worker to pick the run up."
            : ""
        );
        if (status.done) {
          finished = true;
          break;
        }
        await pause();
        if (ticket !== watch.current) return;
      }
      if (!finished) {
        throw new Error(
          "AI matching is taking longer than six minutes. The job is still running; refresh this page to check its results."
        );
      }
      if (finalState !== "SUCCESS") {
        throw new Error(
          `AI matching ended in ${finalState.toLowerCase()} state. No partial result is being presented as complete.`
        );
      }
      setState("done");
      const plural = res.candidate_count === 1 ? "" : "s";
      setMessage(
        degraded
          ? `${res.candidate_count} candidate${plural} in this run. Not everything could be checked; the notes above say what.`
          : `${res.candidate_count} candidate${plural} checked. Matching is complete.`
      );
      onChanged();
      toast({
        title: degraded
          ? "AI matching finished, but not everything was checked"
          : "AI matching complete",
        description: degraded
          ? "The table is updated. The matching panel lists what this run could not do."
          : `${res.candidate_count} candidate${plural} checked and ready to review.`,
      });
    } catch (e) {
      if (ticket !== watch.current) return;
      setState("error");
      // Ends the activity at once, so the last line of a failed run is not
      // left describing a step that is no longer running.
      activityRef.current.fail();
      setMessage(e instanceof Error ? e.message : "AI matching could not be started.");
      toast({
        title: started
          ? "AI matching is not confirmed as complete"
          : "Could not start matching",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    }
  };

  if (!canUpload && !canMatch) return null;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        {canMatch ? (
          <Button
            variant="secondary"
            disabled={state === "running"}
            onClick={() => void runMatching()}
          >
            {state === "running" ? (
              <VivekiumAiMark size={16} thinking />
            ) : (
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            )}
            {state === "running" ? "AI matching running" : "Run AI matching"}
          </Button>
        ) : null}
        {canUpload ? (
          <DatabankUpload jobId={jobId} onUploaded={onChanged} className="min-w-0 flex-1 basis-80" />
        ) : null}
      </div>
      {canMatch && state !== "idle" ? (
        <div className="space-y-3 rounded-xl border border-border p-4">
          <AiActivityIndicator
            activity={activity}
            errorMessage={state === "error" ? message : undefined}
          />
          <MatchingReasoning state={state} progress={progress} message={message} />
        </div>
      ) : null}
    </div>
  );
}

/** The selection's actions, directly above the table. */
export function InvitationBar({
  jobId,
  selectedRows,
  onSent,
}: {
  jobId: string;
  selectedRows: RankedCandidate[];
  onSent: () => void;
}) {
  const { toast } = useToast();
  const [inviting, setInviting] = React.useState(false);
  const [invitingToApply, setInvitingToApply] = React.useState(false);

  // Only applicants still at `applied` can be invited to the assessment; the
  // server refuses the rest, and counting them here would overstate the send.
  const invitable = selectedRows.filter((r) => r.status === "applied");
  // Gate 5: a sourced person has not applied, so what they get is an
  // invitation to APPLY, a different email to a different endpoint.
  const sourced = selectedRows.filter((r) => r.status === "sourced");

  const sendInvitations = async () => {
    setInviting(true);
    try {
      const res = await apiPost<{ invited: number; skipped: unknown[] }>(
        `/pipeline/jobs/${jobId}/select-candidates`,
        { link_ids: invitable.map((r) => r.link_id) }
      );
      toast({
        title: `${res.invited} assessment invitation${res.invited === 1 ? "" : "s"} sent`,
        description:
          res.skipped.length > 0
            ? `${res.skipped.length} skipped, already past this stage.`
            : "Only invited candidates can take the assessment.",
      });
      onSent();
    } catch (e) {
      toast({
        title: "Couldn't send the invitations",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setInviting(false);
    }
  };

  const inviteToApply = async () => {
    setInvitingToApply(true);
    try {
      const res = await apiPost<{
        invited: number;
        skipped: number;
        results: { invited: boolean; reason?: string | null }[];
      }>(`/jobs/${jobId}/candidates/databank/invite`, {
        link_ids: sourced.map((r) => r.link_id),
      });
      const firstReason = res.results.find((r) => !r.invited)?.reason;
      toast({
        title: `${res.invited} invitation${res.invited === 1 ? "" : "s"} sent`,
        description:
          res.skipped > 0
            ? `${res.skipped} skipped. ${firstReason ?? ""}`.trim()
            : "They stay out of your pipeline until they apply themselves.",
      });
      onSent();
    } catch (e) {
      toast({
        title: "Couldn't send the invitations",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setInvitingToApply(false);
    }
  };

  return (
    <div
      className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-secondary px-4 py-3"
      aria-label="Selected candidates"
      role="group"
    >
      <p className="text-sm font-medium">
        {selectedRows.length === 0
          ? "No candidates selected"
          : `${selectedRows.length} selected`}
      </p>
      <Button
        className="ml-auto"
        disabled={inviting || invitable.length === 0}
        onClick={() => void sendInvitations()}
      >
        {inviting ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : (
          <Send className="h-4 w-4" aria-hidden="true" />
        )}
        Send assessment invitations
        {invitable.length > 0 ? ` (${invitable.length})` : ""}
      </Button>
      {sourced.length > 0 ? (
        <Button
          variant="outline"
          disabled={invitingToApply}
          onClick={() => void inviteToApply()}
          title="These people came from your databank and have not applied. Nothing enters your pipeline until they do."
        >
          {invitingToApply ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Send className="h-4 w-4" aria-hidden="true" />
          )}
          Invite to apply ({sourced.length})
        </Button>
      ) : null}
      {selectedRows.length > 0 && invitable.length < selectedRows.length - sourced.length ? (
        <p className="w-full text-xs">
          Only candidates at Applied can be invited to the assessment; the rest
          are already past that stage.
        </p>
      ) : null}
    </div>
  );
}
