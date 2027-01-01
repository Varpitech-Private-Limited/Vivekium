"use client";

/**
 * The cells of one Candidates list row that do something: the grade chip, the
 * exact words of where an unfinished candidate stands (with Try again and the
 * corrected address), the Action control, and the row's menu.
 *
 * Build document 2026-12-27, section 10. The browser decides nothing: every
 * word, every option and whether a candidate is finished come from the server.
 */

import * as React from "react";
import Link from "next/link";
import { ChevronDown, MoreHorizontal, type LucideIcon } from "lucide-react";

import { apiPost } from "@/lib/api";
import type { RankedCandidate } from "@/lib/types";
import { cn } from "@/lib/utils";
import { bandClassName } from "@/components/rating-label";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";

type OnRow = (row: RankedCandidate) => void;

/** The V-HINT grade words on the product's one violet ramp. */
const GRADE_BAND: Record<string, string> = {
  "Very High": "Highly Matching",
  High: "Matching",
  Medium: "Partly Matching",
  Low: "Not Matching",
};

/** A V-HINT or Join grade: the word, always printed, on the rating ramp. */
export function GradeChip({ grade }: { grade: string }) {
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap rounded-full border px-2 py-0.5 text-chip font-bold leading-tight",
        bandClassName(GRADE_BAND[grade] ?? null),
      )}
    >
      {grade}
    </span>
  );
}

/** The Not shortlisted reasons, owner copy (section 10). The codes are the
 *  server's `hiring_pipeline.NOT_SHORTLISTED_REASONS`. */
export const NOT_SHORTLISTED_REASONS: ReadonlyArray<readonly [string, string]> = [
  ["must_have_not_proven", "Must-have not proven"],
  ["overall_not_suitable", "Overall grade not suitable for this job"],
  ["compensation_not_matching", "Compensation not matching"],
  ["joining_date_not_suitable", "Joining date not suitable"],
  ["another_candidate_selected", "Another candidate selected"],
  ["candidate_withdrew", "Candidate withdrew"],
  ["other", "Other"],
];

const errorText = (e: unknown) => (e instanceof Error ? e.message : undefined);

/** Not shortlisted needs one reason; Other needs its box filled. The reason
 *  is the company's and is never sent to the candidate. */
function NotShortlistedDialog({
  row,
  onClose,
  onDone,
}: {
  row: RankedCandidate | null;
  onClose: () => void;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const [reason, setReason] = React.useState("");
  const [other, setOther] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const name = React.useId();
  React.useEffect(() => {
    setReason("");
    setOther("");
  }, [row?.link_id]);
  const ready = reason !== "" && (reason !== "other" || other.trim() !== "");

  const save = async () => {
    if (!row || !ready) return;
    setBusy(true);
    try {
      await apiPost(`/pipeline/applications/${row.link_id}/change-status`, {
        status: "rejected",
        reason,
        remarks: reason === "other" ? other.trim() : null,
      });
      toast({ title: `${row.full_name}: Not shortlisted` });
      onDone();
      onClose();
    } catch (e) {
      toast({ title: "The decision was not saved", description: errorText(e), variant: "destructive" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Not shortlisted: {row?.full_name}</DialogTitle>
          <DialogDescription>
            Choose one reason. It is kept for your company and never sent to the candidate.
          </DialogDescription>
        </DialogHeader>
        <fieldset className="space-y-2">
          <legend className="sr-only">Reason</legend>
          {NOT_SHORTLISTED_REASONS.map(([code, label]) => (
            <label key={code} className="flex items-center gap-2 text-sm">
              <input
                type="radio"
                name={name}
                value={code}
                checked={reason === code}
                onChange={() => setReason(code)}
                className="h-4 w-4 accent-foreground"
              />
              {label}
            </label>
          ))}
        </fieldset>
        {reason === "other" ? (
          <div className="space-y-1.5">
            <Label htmlFor={`${name}-other`}>The reason</Label>
            <Textarea
              id={`${name}-other`}
              rows={3}
              value={other}
              onChange={(e) => setOther(e.target.value)}
              required
            />
          </div>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={!ready || busy} onClick={() => void save()}>
            Save
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Action: Shortlist, Hold, Not shortlisted; after Shortlist the same control
 *  offers Interview, Offer and Joined. An unfinished candidate cannot be
 *  acted on, and the server refuses it too. */
export function DecisionCell({
  row,
  canMoveTo,
  onChanged,
}: {
  row: RankedCandidate;
  canMoveTo?: (stage: string) => boolean;
  onChanged: () => void;
}) {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState(false);
  const [rejecting, setRejecting] = React.useState<RankedCandidate | null>(null);
  const options = row.decision_options.filter((o) => canMoveTo?.(o.status));

  const move = async (status: string, label: string) => {
    if (status === "rejected") {
      setRejecting(row);
      return;
    }
    setBusy(true);
    try {
      await apiPost(`/pipeline/applications/${row.link_id}/change-status`, { status });
      toast({ title: `${row.full_name}: ${label}` });
      onChanged();
    } catch (e) {
      toast({ title: "The decision was not saved", description: errorText(e), variant: "destructive" });
    } finally {
      setBusy(false);
    }
  };

  let control: React.ReactNode;
  if (row.progress_state !== "finished" || !canMoveTo) {
    control = <span className="text-xs">{row.progress_state === "finished" ? row.decision_label ?? "" : "Inactive"}</span>;
  } else if (!row.decision_label) {
    // No decision yet: the three decisions side by side.
    control = (
      <div className="flex items-center gap-1">
        {options.map((o) => (
          <Button
            key={o.status}
            size="sm"
            variant={o.status === "shortlisted" ? "default" : "outline"}
            className="h-8 px-2"
            disabled={busy}
            onClick={() => void move(o.status, o.label)}
          >
            {o.label}
          </Button>
        ))}
      </div>
    );
  } else if (options.length === 0) {
    control = <span className="text-xs font-semibold">{row.decision_label}</span>;
  } else {
    control = (
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            size="sm"
            variant="outline"
            className="h-8 gap-1 px-2.5"
            disabled={busy}
            aria-label={`${row.decision_label}. Next step for ${row.full_name}`}
          >
            {row.decision_label}
            <ChevronDown aria-hidden="true" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          {options.map((o) => (
            <DropdownMenuItem key={o.status} onSelect={() => void move(o.status, o.label)}>
              {o.label}
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
    );
  }
  return (
    <div data-decision>
      {control}
      <NotShortlistedDialog row={rejecting} onClose={() => setRejecting(null)} onDone={onChanged} />
    </div>
  );
}

/** Send the assessment email again: to the same address when it was not
 *  delivered, or to a corrected one until the candidate has an account
 *  (prefilled with the current address). */
function SendAgainDialog({
  row,
  onClose,
  onDone,
}: {
  row: RankedCandidate | null;
  onClose: () => void;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const [email, setEmail] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const id = React.useId();
  React.useEffect(() => setEmail(row?.email ?? ""), [row?.link_id, row?.email]);

  const send = async () => {
    if (!row) return;
    setBusy(true);
    try {
      await apiPost(`/pipeline/applications/${row.link_id}/assessment-email`, { email: email.trim() });
      toast({ title: "The assessment email is being sent again" });
      onDone();
      onClose();
    } catch (e) {
      toast({ title: "The email was not sent", description: errorText(e), variant: "destructive" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>{row?.can_send_again ? "Send the assessment email again" : "Correct the email address"}</DialogTitle>
          <DialogDescription>
            {row?.progress_state === "not_delivered"
              ? `The assessment email to ${row.email ?? "this candidate"} was not delivered. `
              : null}
            {row?.can_correct_email
              ? "If the address is wrong, correct it here. The assessment email goes to the corrected address, and the link sent to the earlier one stops working."
              : "This candidate has a Vivekium account, so the email goes to the same address."}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-1.5">
          <Label htmlFor={id}>Email address</Label>
          <Input
            id={id}
            type="email"
            value={email}
            readOnly={!row?.can_correct_email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            // An email that arrived goes again only to another address.
            disabled={busy || !email.includes("@") || (!row?.can_send_again && email.trim().toLowerCase() === row?.email?.toLowerCase())}
            onClick={() => void send()}
          >
            Send
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** The V-HINT cell of an unfinished candidate: the exact words, Try again for
 *  a failed report, the billing link while it waits for credits, Send again
 *  for an assessment email that was not delivered, and Correct email while
 *  nobody has created an account with the address it went to. */
export function ProgressCell({
  row,
  canSend,
  onChanged,
}: {
  row: RankedCandidate;
  canSend: boolean;
  onChanged: () => void;
}) {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState(false);
  const [resending, setResending] = React.useState<RankedCandidate | null>(null);

  const retry = async () => {
    setBusy(true);
    try {
      await apiPost(`/api/v2/vhint/links/${row.link_id}/retry`);
      toast({ title: "The report is being prepared again" });
      onChanged();
    } catch (e) {
      toast({ title: "It could not be started again", description: errorText(e), variant: "destructive" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="flex min-w-0 items-center gap-2 text-xs">
      <span className="truncate" title={row.progress ?? undefined}>
        {row.progress}
      </span>
      {row.progress_state === "failed" ? (
        <button
          type="button"
          disabled={busy}
          onClick={() => void retry()}
          className="shrink-0 font-semibold underline underline-offset-4"
        >
          Try again
        </button>
      ) : null}
      {row.progress_state === "waiting_credits" ? (
        <Link href="/org/billing" className="shrink-0 font-semibold underline underline-offset-4">
          Plans
        </Link>
      ) : null}
      {(row.can_send_again || row.can_correct_email) && canSend ? (
        <button
          type="button"
          onClick={() => setResending(row)}
          className="shrink-0 font-semibold underline underline-offset-4"
        >
          {row.can_send_again ? "Send again" : "Correct email"}
        </button>
      ) : null}
      <SendAgainDialog row={resending} onClose={() => setResending(null)} onDone={onChanged} />
    </span>
  );
}

export interface MenuItem {
  label: string;
  icon: LucideIcon;
  open: OnRow;
  /** Offered only for the rows where what it opens exists. */
  shown?: (row: RankedCandidate) => boolean;
}

/** Everything else about a candidate, behind one small button. */
export function RowMenu({ row, items: all }: { row: RankedCandidate; items: MenuItem[] }) {
  const items = all.filter(({ shown }) => !shown || shown(row));
  if (!items.length) return null;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="h-7 w-7 shrink-0 px-0 max-md:h-11 max-md:w-11"
          aria-label={`More for ${row.full_name}`}
        >
          <MoreHorizontal aria-hidden="true" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start">
        {items.map(({ label, icon: Icon, open }) => (
          <DropdownMenuItem key={label} className="gap-2" onSelect={() => open(row)}>
            <Icon className="h-4 w-4" aria-hidden="true" />
            {label}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
