"use client";

/**
 * AI Matching for one job: what it needs, whether it can run, and the run.
 *
 * One panel, on the job page and beside the candidates table. The checklist is
 * the server's (`GET /jobs/{id}/evaluation-readiness`): every line is read from
 * the tables when it is asked, and pressing Run asks again on the server. A
 * refused run answers with the same checklist, so the panel shows what the
 * server found and never decides for itself that a job is ready.
 *
 * A run freezes the inputs as an evaluation cycle. When an input changes after
 * that, the panel names it and offers a new cycle; nothing starts one by itself.
 */

import * as React from "react";
import Link from "next/link";
import { Check, CircleDashed, RefreshCw, Sparkles } from "lucide-react";

import { ApiError, apiGet, apiPost } from "@/lib/api";
import type { EvaluationReadiness, MatchingTaskStatus, ReadinessItem } from "@/lib/types";
import type { AiTransportState, CarriesAiActivity } from "@/lib/ai-activity";
import { backoffDelay, pollFailure, whenVisible } from "@/lib/visible-poll";
import { VivekiumAiMark } from "@/components/brand";
import { ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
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

/** The checklist inside a refused run, if that is what the error is. */
function readinessIn(error: unknown): EvaluationReadiness | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null;
  const body = error.detail as { readiness?: EvaluationReadiness } | null;
  return body?.readiness ?? null;
}

const listed = (words: string[]) =>
  words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;

export function AiMatchingPanel({
  jobId,
  canRun,
  onChanged,
  reloadKey = 0,
}: {
  jobId: string;
  /** Whether this person may start a run on THIS job. */
  canRun: boolean;
  /** Called when the candidate list may have changed. */
  onChanged: () => void;
  /** Bump to check again after an input on this page was saved. */
  reloadKey?: number;
}) {
  const [readiness, setReadiness] = React.useState<EvaluationReadiness | null>(null);
  const [checkError, setCheckError] = React.useState<string | null>(null);
  const [checking, setChecking] = React.useState(true);
  const [refusal, setRefusal] = React.useState<string | null>(null);
  const reasonId = React.useId();

  // Only the latest question's answer is shown: a slow one for the job just
  // left must not land under the next.
  const asked = React.useRef(0);
  const check = React.useCallback(async () => {
    const ticket = ++asked.current;
    setChecking(true);
    setCheckError(null);
    try {
      const found = await apiGet<EvaluationReadiness>(`/jobs/${jobId}/evaluation-readiness`);
      if (ticket !== asked.current) return;
      setReadiness(found);
      setRefusal(null);
    } catch (error) {
      if (ticket !== asked.current) return;
      setCheckError(error instanceof Error ? error.message : "The checklist could not be loaded.");
    } finally {
      if (ticket === asked.current) setChecking(false);
    }
  }, [jobId]);

  React.useEffect(() => {
    setReadiness(null);
  }, [jobId]);
  React.useEffect(() => {
    void check();
    return () => {
      asked.current += 1;
    };
  }, [check, reloadKey]);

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
    setRefusal(null);
    return () => {
      watch.current += 1;
    };
  }, [jobId]);

  const runMatching = async (newCycle = false) => {
    const ticket = ++watch.current;
    let started = false;
    setState("running");
    setProgress(null);
    setRunId("");
    setMessage("Starting the run.");
    setRefusal(null);
    try {
      const res = await apiPost<{ candidate_count: number; task_id: string }>(
        `/matching/jobs/${jobId}/run`,
        newCycle ? { new_cycle: true } : undefined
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
      void check();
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
      const refused = readinessIn(e);
      if (refused) {
        // The server checked again and an input is missing. The list now shows
        // what it found; nothing was started, so there is no failed run.
        setReadiness(refused);
        setState("idle");
        setRefusal(e instanceof Error ? e.message : null);
        return;
      }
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

  const missing = readiness?.groups.flatMap((group) => group.items).filter((item) => !item.complete) ?? [];
  const blocked = readiness !== null && !readiness.ready;
  const running = state === "running";

  return (
    <section aria-label="AI Matching" className="space-y-4 rounded-xl border border-border p-4 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        {canRun ? (
          <Button
            variant="secondary"
            disabled={running || blocked || (readiness === null && !checkError)}
            aria-describedby={blocked ? reasonId : undefined}
            onClick={() => void runMatching()}
          >
            {running ? (
              <VivekiumAiMark size={16} thinking />
            ) : (
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            )}
            {running ? "AI matching running" : "Run AI matching"}
          </Button>
        ) : (
          <h3 className="font-semibold">AI Matching</h3>
        )}
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto"
          disabled={checking}
          onClick={() => void check()}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          {checking ? "Checking" : "Check again"}
        </Button>
      </div>

      {readiness === null ? (
        checkError ? (
          <ErrorState
            title="The AI Matching checklist did not load"
            description={checkError}
            action={
              <Button variant="outline" onClick={() => void check()}>
                Try again
              </Button>
            }
          />
        ) : (
          <LoadingRows rows={3} label="Checking what AI Matching needs" />
        )
      ) : (
        <>
          <p id={reasonId} role="status">
            {blocked
              ? `AI Matching cannot start yet. ${missing.length === 1 ? "One input is" : `${missing.length} inputs are`} missing.`
              : "Everything AI Matching needs is complete."}{" "}
            <span>
              Last checked at{" "}
              {new Date(readiness.checked_at).toLocaleTimeString(undefined, {
                hour: "2-digit",
                minute: "2-digit",
              })}
              .
            </span>
          </p>
          {checkError ? <InlineError>{checkError}</InlineError> : null}
          {refusal ? <InlineError>{refusal}</InlineError> : null}

          {readiness.waiting ? <p className="font-medium">{readiness.waiting}</p> : null}
          {readiness.inputs_changed ? (
            <div role="status" className="space-y-2 rounded-lg border border-border bg-secondary p-3">
              <p className="font-medium">
                Changed since the last evaluation cycle: {listed(readiness.changed)}.
              </p>
              <p>
                Candidates already matched keep the inputs and results of their own cycle. A new
                cycle uses the inputs as they are now, for candidates not matched yet.
              </p>
              {canRun ? (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={running || blocked}
                  onClick={() => void runMatching(true)}
                >
                  Start a new cycle
                </Button>
              ) : null}
            </div>
          ) : null}
          {readiness.cycle ? (
            <p>
              Evaluation cycle {readiness.cycle.version}, frozen on{" "}
              {new Date(readiness.cycle.created_at).toLocaleDateString(undefined, {
                day: "numeric",
                month: "short",
                year: "numeric",
              })}
              .
            </p>
          ) : null}

          {blocked ? (
            <Checklist readiness={readiness} />
          ) : (
            <details>
              <summary className="cursor-pointer font-medium">What was checked</summary>
              <div className="mt-3">
                <Checklist readiness={readiness} />
              </div>
            </details>
          )}
        </>
      )}

      {canRun && state !== "idle" ? (
        <div className="space-y-3 border-t border-border pt-4">
          <AiActivityIndicator
            activity={activity}
            errorMessage={state === "error" ? message : undefined}
          />
          <MatchingReasoning state={state} progress={progress} message={message} />
        </div>
      ) : null}
    </section>
  );
}

function Checklist({ readiness }: { readiness: EvaluationReadiness }) {
  return (
    <ul aria-label="What AI Matching needs" className="grid gap-x-8 gap-y-5 md:grid-cols-2">
      {readiness.groups.map((group) => (
        <li key={group.key} className="min-w-0">
          <p className="font-semibold">{group.label}</p>
          <ul className="mt-2 space-y-3">
            {group.items.map((item) => (
              <Item key={item.key} item={item} />
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function Item({ item }: { item: ReadinessItem }) {
  return (
    <li className="flex gap-2">
      {item.complete ? (
        <Check className="mt-0.5 h-4 w-4 shrink-0 text-violet-700" aria-hidden="true" />
      ) : (
        <CircleDashed className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      )}
      <div className="min-w-0 space-y-0.5">
        <p>
          <span className="font-medium">{item.label}</span>: {item.complete ? "complete" : "missing"}
        </p>
        {item.detail ? <p>{item.detail}</p> : null}
        {item.completed_by ? (
          <p>
            {item.on_behalf_of
              ? `Completed by ${item.completed_by} on behalf of: ${item.on_behalf_of}.`
              : `Completed by ${item.completed_by}.`}
          </p>
        ) : null}
        {!item.complete && (item.owner || item.owner_role) ? (
          <p>With: {[item.owner, item.owner_role].filter(Boolean).join(", ")}.</p>
        ) : null}
        {!item.complete && item.href ? (
          <Link className="font-medium underline" href={item.href}>
            Complete: {item.label}
          </Link>
        ) : null}
      </div>
    </li>
  );
}
