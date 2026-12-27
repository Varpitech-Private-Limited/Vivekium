import { CalendarClock, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";

import { cn } from "@/lib/utils";
import {
  POSTING_STATUS_LABELS,
  type Job,
  type PostingStatus,
} from "@/lib/types";

/**
 * The job's 30 days, shown on the job page (build document section 9). A job
 * is valid for 30 days from publishing; there is no Extend, and Hold and
 * Close never stop the count. The days-left line is the server's
 * (`validity_sentence`), shown verbatim: the browser decides nothing about
 * time. Every action is offered only when the server's state allows it, and
 * the page confirms the ones that need words of their own.
 */

const STATUS_STYLES: Record<PostingStatus, string> = {
  // Colour is used sparingly, so these lean on border and weight rather than fills.
  active: "border-violet-600",
  grace_period: "border-border",
  expired: "border-border",
  scheduled: "border-border",
  closed: "border-foreground",
};

function formatDate(value?: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function PostingWindowBanner({
  job,
  className,
  busy = false,
  onHold,
  onRemoveHold,
  onClose,
  onRemoveClose,
  onActivate,
}: {
  job: Job;
  className?: string;
  /** A lifecycle request is in flight: every action waits. */
  busy?: boolean;
  /** Each omitted callback hides its action (the caller lacks the capability). */
  onHold?: () => void;
  onRemoveHold?: () => void;
  onClose?: () => void;
  onRemoveClose?: () => void;
  onActivate?: () => void;
}) {
  const status = (job.posting_status ?? "expired") as PostingStatus;
  if (!job.posting_start_date || !job.ratified_at) return null;
  const state = job.validity_state;
  const label = state === "on_hold" ? "On hold" : POSTING_STATUS_LABELS[status];

  const action = (text: string, run?: () => void) =>
    run ? (
      <Button size="sm" variant="outline" onClick={run} disabled={busy}>
        {busy ? <Loader2 className="h-4 w-4 motion-safe:animate-spin" aria-hidden="true" /> : null}
        {text}
      </Button>
    ) : null;

  return (
    <section
      aria-label="Job validity"
      className={cn(
        // SEMANTIC left rule, and a documented Impeccable `side-tab`
        // exception (.impeccable-exceptions.md). Its colour carries the
        // state, so the rule IS the information rather than a decoration.
        "flex flex-wrap items-start gap-x-6 gap-y-2 rounded-lg border-l-4 bg-muted/40 px-4 py-3 text-sm",
        STATUS_STYLES[status],
        className
      )}
    >
      <div className="flex flex-wrap items-center gap-2 font-semibold">
        <CalendarClock className="h-4 w-4" aria-hidden />
        <span>{label}</span>
        {job.validity_sentence ? (
          <span role="status" className="font-medium">
            {job.validity_sentence}
          </span>
        ) : null}
      </div>
      <dl className="flex flex-wrap gap-x-6 gap-y-1">
        <div className="flex gap-1.5">
          <dt>Published</dt>
          <dd className="font-medium">{formatDate(job.posting_start_date)}</dd>
        </div>
        <div className="flex gap-1.5">
          <dt>Valid until</dt>
          <dd className="font-medium">{formatDate(job.posting_end_date)}</dd>
        </div>
      </dl>
      {job.closed_reason ? (
        <p className="w-full text-xs">Your note: {job.closed_reason}</p>
      ) : null}
      <p className="w-full text-xs">
        A job is valid for 30 days from publishing. There is no extension, and
        Hold and Close do not stop the count. On Hold or Close, a candidate who
        has not started cannot start; one already taking the assessment can
        finish.
      </p>
      <div className="flex w-full flex-wrap items-center gap-2 pt-1">
        {state === "active" ? action("Put on hold", onHold) : null}
        {state === "on_hold" ? action("Remove hold", onRemoveHold) : null}
        {state === "active" || state === "on_hold"
          ? action("Close, requirement met", onClose)
          : null}
        {state === "closed" ? action("Remove close", onRemoveClose) : null}
        {state === "over" ? action("Activate as new job", onActivate) : null}
      </div>
    </section>
  );
}

/** Compact variant for a job list row: the state and the server's days-left line. */
export function PostingWindowChip({ job }: { job: Job }) {
  const status = (job.posting_status ?? "expired") as PostingStatus;
  if (!job.posting_start_date || !job.ratified_at) return null;
  const label = job.validity_state === "on_hold" ? "On hold" : POSTING_STATUS_LABELS[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-chip font-medium",
        STATUS_STYLES[status]
      )}
    >
      {label}
      {job.validity_sentence ? (
        <span className="font-normal">· {job.validity_sentence}</span>
      ) : null}
    </span>
  );
}
