"use client";

/** What waits for this person's approval, what they asked for, and what is decided. */
import * as React from "react";
import Link from "next/link";
import { CheckCheck } from "lucide-react";

import { EmptyState, ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import {
  APPROVAL_STATUS,
  WORKFLOW_LABELS,
  errorText,
  type Approval,
  type ApprovalsClient,
} from "@/lib/job-access";

const day = (value: string) =>
  new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

function ApprovalRow({
  item,
  jobHref,
  busy,
  onDecide,
}: {
  item: Approval;
  jobHref: (jobId: string) => string;
  busy: boolean;
  onDecide: (decision: "approved" | "returned", reason?: string) => void;
}) {
  const [returning, setReturning] = React.useState(false);
  const [reason, setReason] = React.useState("");
  const label = WORKFLOW_LABELS[item.workflow_type];
  const subject = `${label}, ${item.job_title}`;
  return (
    <li className="space-y-3 p-4 text-sm sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-subheading font-semibold">{label}</h3>
          <p className="break-words">
            <Link className="font-medium underline underline-offset-4" href={jobHref(item.job_id)}>
              {item.job_title}
            </Link>
            {item.candidate_name ? `, for ${item.candidate_name}` : ""}
          </p>
          <p className="mt-1 text-xs">
            Asked {item.requested_by_name ? `by ${item.requested_by_name} ` : ""}on{" "}
            {day(item.requested_at)}
            {!item.mine && item.approver_name ? `. Approver: ${item.approver_name}` : ""}
            {item.status === "pending" && item.due_at ? `. Due ${day(item.due_at)}` : ""}
          </p>
          {item.reason ? <p className="mt-1 break-words">Reason: {item.reason}</p> : null}
        </div>
        <Badge variant="outline">{APPROVAL_STATUS[item.status]}</Badge>
      </div>
      {item.status !== "pending" || !item.mine ? null : !item.can_decide ? (
        <p>An earlier approval has to come first. This opens when it does.</p>
      ) : returning ? (
        <form
          className="max-w-xl space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            onDecide("returned", reason.trim());
          }}
        >
          <FormField
            label="What needs to change?"
            htmlFor={`return-${item.id}`}
            required
            hint="The person who asked reads this."
          >
            <Textarea
              id={`return-${item.id}`}
              autoFocus
              maxLength={1000}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
          </FormField>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={busy || !reason.trim()}>
              {busy ? "Returning" : "Return it"}
            </Button>
            <Button type="button" variant="outline" disabled={busy} onClick={() => setReturning(false)}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button disabled={busy} aria-label={`Approve: ${subject}`} onClick={() => onDecide("approved")}>
            {busy ? "Approving" : "Approve"}
          </Button>
          <Button
            variant="outline"
            disabled={busy}
            aria-label={`Return: ${subject}`}
            onClick={() => setReturning(true)}
          >
            Return
          </Button>
        </div>
      )}
    </li>
  );
}

export function ApprovalsInbox({
  client,
  jobHref,
}: {
  client: ApprovalsClient;
  jobHref: (jobId: string) => string;
}) {
  const [items, setItems] = React.useState<Approval[] | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      setItems(await client.mine());
      setLoadError(null);
    } catch (failure) {
      setLoadError(errorText(failure));
    }
  }, [client]);
  React.useEffect(() => {
    void load();
  }, [load]);

  const decide = async (item: Approval, decision: "approved" | "returned", reason?: string) => {
    setBusyId(item.id);
    setError(null);
    setNotice(null);
    try {
      await client.decide(item.id, decision, reason);
      setNotice(`${WORKFLOW_LABELS[item.workflow_type]}, ${item.job_title}: ${APPROVAL_STATUS[decision].toLowerCase()}.`);
    } catch (failure) {
      // Somebody else may have decided it first, so the list is read again too.
      setError(errorText(failure));
    }
    await load();
    setBusyId(null);
  };

  if (loadError) {
    return (
      <ErrorState
        title="Your approvals could not be loaded"
        description={loadError}
        action={
          <Button variant="outline" onClick={() => void load()}>
            Try again
          </Button>
        }
      />
    );
  }
  if (!items) return <LoadingRows rows={3} label="Loading approvals" />;

  const waiting = items.filter((item) => item.status === "pending" && item.mine);
  const asked = items.filter((item) => item.status === "pending" && !item.mine);
  const done = items.filter((item) => item.status !== "pending");
  const list = (title: string, rows: Approval[]) => (
    <section aria-label={title} className="space-y-3">
      <h2 className="text-heading">{title}</h2>
      <ul className="divide-y divide-border rounded-xl border border-border bg-surface">
        {rows.map((item) => (
          <ApprovalRow
            key={item.id}
            item={item}
            jobHref={jobHref}
            busy={busyId !== null}
            onDecide={(decision, reason) => void decide(item, decision, reason)}
          />
        ))}
      </ul>
    </section>
  );
  return (
    <div className="space-y-8">
      <p role="status" className={notice ? "text-sm" : "sr-only"}>
        {notice}
      </p>
      {error ? <InlineError>{error}</InlineError> : null}
      {waiting.length ? (
        list("Waiting for you", waiting)
      ) : (
        <EmptyState
          icon={CheckCheck}
          title="Nothing is waiting for you"
          description="When somebody asks for your approval, it appears here."
        />
      )}
      {asked.length ? list("Asked for by you", asked) : null}
      {done.length ? list("Decided", done) : null}
    </div>
  );
}
