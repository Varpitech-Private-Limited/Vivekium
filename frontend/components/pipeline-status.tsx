"use client";

// Pipeline status display and actions (spec §3.3, §4.2, §8.2).
//
// The action menu is driven ENTIRELY by `allowed_transitions` from the API. The
// frontend does not know the transition rules and deliberately does not try to
//, rendering a button the backend would refuse is how a recruiter learns the
// rules by hitting 409s.

import * as React from "react";
import { ChevronDown, Loader2 } from "lucide-react";

import { apiGet, apiPost } from "@/lib/api";
import { errorStatus } from "@/lib/job-access";
import {
  PIPELINE_LABELS,
  PIPELINE_SHORT_LABELS,
  type ApplicationStatusResponse,
  type CandidatePipeline,
  type PipelineStage,
  type TransitionOption,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { JoinerExit, OfferDialog } from "@/components/offer-actions";
import { InlineError } from "@/components/page-primitives";
import { useToast } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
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

/** Neutral except the decided outcomes, which take the violet ramp `StatusBadge` uses. */
const STAGE_STYLES: Partial<Record<PipelineStage, string>> = {
  applied: "border-border bg-muted text-foreground",
  assessment_invited: "border-border bg-muted text-foreground",
  assessment_in_progress: "border-border bg-muted text-foreground",
  assessment_completed: "border-foreground bg-background text-foreground",
  shortlisted: "border-rating-2-bg bg-rating-2-bg text-rating-2",
  interview_scheduled: "border-foreground bg-foreground text-background",
  interview_completed: "border-foreground bg-foreground text-background",
  offer_extended: "border-rating-1-bg bg-rating-1-bg text-rating-1",
  joined: "border-rating-1-bg bg-rating-1-bg text-rating-1",
  hold: "border-rating-3-bg bg-rating-3-bg text-rating-3",
  rejected: "border-rating-5-bg bg-rating-5-bg text-rating-5",
};

export function StageBadge({
  status,
  short = false,
  className,
}: {
  status: PipelineStage | string;
  short?: boolean;
  className?: string;
}) {
  const stage = status as PipelineStage;
  const label = short
    ? PIPELINE_SHORT_LABELS[stage] ?? status
    : PIPELINE_LABELS[stage] ?? status;
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap rounded-full border px-2 py-0.5 text-chip font-semibold",
        STAGE_STYLES[stage] ?? "border-border bg-muted text-foreground",
        className
      )}
    >
      {label}
    </span>
  );
}

/**
 * Per-row status actions. `hold` and `rejected` collect a remark first, a
 * paused or closed application with no reason is not useful to whoever picks
 * it up next.
 */
export function StatusActions({
  linkId,
  status,
  allowed,
  options,
  candidateName,
  canMoveTo = () => true,
  onChanged,
}: {
  linkId: string;
  status: PipelineStage;
  /** Legacy shape, kept so existing callers keep working. */
  allowed: PipelineStage[];
  /**
   * The server's list of legal moves WITH their labels. Prefer this: the
   * backend decides which stages a human may pick, so removing one (the client
   * asked for Shortlisted to go, 2026-07-28) is a server change and this menu
   * follows without an edit here.
   */
  options?: TransitionOption[];
  candidateName: string;
  /** Which of the legal moves this person may make on this job. */
  canMoveTo?: (stage: string) => boolean;
  onChanged?: () => void;
}) {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState(false);
  const [pending, setPending] = React.useState<PipelineStage | null>(null);
  const [remarks, setRemarks] = React.useState("");
  const [offer, setOffer] = React.useState<"accepted" | "joined" | null>(null);

  const NEEDS_REMARK: PipelineStage[] = ["hold", "rejected"];

  // One menu source of truth. When the server sends labelled options we use
  // them verbatim; otherwise we fall back to the bare stage list.
  const menu: TransitionOption[] =
    options && options.length > 0
      ? options
      : allowed.map((s) => ({ status: s, label: PIPELINE_LABELS[s] ?? s }));

  const commit = async (target: PipelineStage, note?: string) => {
    setBusy(true);
    try {
      const res = await apiPost<ApplicationStatusResponse>(
        `/pipeline/applications/${linkId}/change-status`,
        { status: target, remarks: note || null },
      );
      toast({
        title: `${candidateName}, ${res.stage_label}`,
        description: res.email_queued
          ? "The candidate has been emailed."
          : "No email was sent for this change.",
      });
      setPending(null);
      setRemarks("");
      onChanged?.();
    } catch (e) {
      toast({
        title: "Couldn't update the status",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setBusy(false);
    }
  };

  if (menu.length === 0) {
    return status === "joined" ? (
      <>
        <span className="text-xs">Hired</span>
        <JoinerExit linkId={linkId} candidateName={candidateName} onChanged={onChanged} />
      </>
    ) : (
      <span className="text-xs">Closed</span>
    );
  }

  const permitted = menu.filter((option) => canMoveTo(option.status));
  const shortlists = status === "assessment_completed" && canMoveTo("shortlisted");
  const offered = status === "offer_extended" && permitted.length > 0;
  return (
    <>
      {/* Shortlisting is its own action, not a "Move to" entry (client,
          2026-07-28). It is the only way on from a completed assessment to
          interview and offer. */}
      {shortlists ? (
        <Button size="sm" disabled={busy} onClick={() => void commit("shortlisted")}>
          Shortlist
        </Button>
      ) : null}
      {offered ? (
        // The status beside it says that an offer is out.
        <Button variant="outline" size="sm" disabled={busy} aria-label="Offer outcome" title="Offer outcome" onClick={() => setOffer("accepted")}>
          Outcome
        </Button>
      ) : null}
      {permitted.length ? <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="outline" size="sm" className="gap-1" disabled={busy} aria-label="Move to" title="Move to">
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" />
            )}
            {/* Beside a main button the table has room for the arrow alone. */}
            <span className={cn((shortlists || offered) && "lg:hidden")}>Move to</span>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          {permitted.map((option) => (
            <DropdownMenuItem
              key={option.status}
              onSelect={() => {
                if (NEEDS_REMARK.includes(option.status)) setPending(option.status);
                // Joining is a dated fact: the hiring results count from it.
                else if (option.status === "joined") setOffer("joined");
                else void commit(option.status);
              }}
            >
              {option.label}
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu> : null}

      {offer ? (
        <OfferDialog
          linkId={linkId}
          candidateName={candidateName}
          initial={offer}
          onClose={() => setOffer(null)}
          onChanged={onChanged}
        />
      ) : null}

      <Dialog open={pending !== null} onOpenChange={(o) => !o && setPending(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {pending ? PIPELINE_LABELS[pending] : ""}, {candidateName}
            </DialogTitle>
            <DialogDescription>
              A short internal note. It is recorded against the application and
              is never shown to the candidate.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <Label htmlFor="status-remarks">Reason</Label>
            <Textarea
              id="status-remarks"
              rows={3}
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              placeholder="Headcount not confirmed until next quarter…"
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPending(null)}>
              Cancel
            </Button>
            <Button
              disabled={busy || !remarks.trim()}
              onClick={() => pending && void commit(pending, remarks.trim())}
            >
              {busy ? "Saving" : "Confirm"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

/**
 * The funnel (spec §8.2). Every stage is rendered even at zero, so the shape
 * does not shift as candidates move, an empty column is information.
 */
export function PipelineFunnel({
  jobId,
  reloadKey = 0,
}: {
  jobId: string;
  reloadKey?: number;
}) {
  const [data, setData] = React.useState<CandidatePipeline | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [attempt, setAttempt] = React.useState(0);

  React.useEffect(() => {
    let cancelled = false;
    setError(null);
    apiGet<CandidatePipeline>(`/pipeline/jobs/${jobId}/candidate-pipeline`)
      .then((res) => !cancelled && setData(res))
      .catch((cause) => {
        if (cancelled) return;
        setData(null);
        // Not theirs to see is an answer, not a failure; anything else is said.
        if (errorStatus(cause) === 403) return;
        setError(cause instanceof Error ? cause.message : "The request did not complete.");
      });
    return () => {
      cancelled = true;
    };
  }, [jobId, reloadKey, attempt]);

  if (error) {
    return (
      <InlineError
        className="mb-6"
        action={
          <Button size="sm" variant="outline" onClick={() => setAttempt((count) => count + 1)}>
            Try again
          </Button>
        }
      >
        The candidate pipeline could not be loaded. {error}
      </InlineError>
    );
  }
  if (!data || data.total === 0) return null;
  const peak = Math.max(...data.stages.map((s) => s.count), 1);

  return (
    <section aria-label="Candidate pipeline" className="mb-6">
      <h3 className="mb-2 text-sm font-semibold">
        Pipeline, {data.total} candidate{data.total === 1 ? "" : "s"}
      </h3>
      {/* Twelve stages, so every one of these widths fills whole rows. */}
      <ol className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6 min-[1440px]:grid-cols-12">
        {data.stages.map((stage) => (
          <li
            key={stage.status}
            className="min-w-0 rounded-md border px-2 py-1.5"
          >
            {/* An empty stage is de-emphasised by WEIGHT, not by opacity.
                Dimming the tile greyed its words, which the token layer
                deliberately refuses to do (`--muted-foreground` resolves to
                `--ink`); a zero rendered at normal weight beside a filled
                stage's semibold reads the same and stays fully legible. */}
            <p
              className={cn(
                "text-lg tabular-nums",
                stage.count === 0 ? "font-normal" : "font-semibold"
              )}
            >
              {stage.count}
            </p>
            <p className="whitespace-nowrap text-chip leading-tight">
              {PIPELINE_SHORT_LABELS[stage.status] ?? stage.label}
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
