"use client";

/**
 * The three slide-over panels the row's action columns open.
 *
 * ReadyPick Profile (the system's reasoning), Team Review (a person's
 * independent read of it), and the Stage move. They are separate panels for
 * the reason the specification gives: conflating the first two would hide the
 * accountability layer, which is who relied on what, when, and what they
 * concluded independently.
 */

import { InlineError, LoadingText } from "@/components/page-primitives";
import { CandidatePhoto } from "@/components/candidate-photo-card";
import * as React from "react";
import { AlertTriangle } from "lucide-react";

import { apiGet, apiPost, apiPut } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { CandidateCasePanel } from "@/components/candidate-case-panel";
import { AssessmentExtraTime } from "@/components/assessment-extra-time";
import { CAP } from "@/lib/permissions";

import type { PanelRow, ReadyPickProfile, StageOptions } from "./types";

const BASE = "/dashboard";

/** Invited and not yet started: the only states with an assessment whose time can still change. */
const EXTRA_TIME_STATES: ReadonlySet<PanelRow["progress_state"]> = new Set(["invited", "not_started"]);

function PanelState({
  loading,
  error,
  children,
}: {
  loading: boolean;
  error: string | null;
  children: React.ReactNode;
}) {
  if (loading) {
    return <LoadingText lines={8} className="py-4" />;
  }
  // NO SILENT FALLBACK. A panel that failed to load says so; it never renders
  // an empty shape, which is indistinguishable from a candidate the engine
  // found nothing on.
  if (error) {
    return <InlineError>{error}</InlineError>;
  }
  return <>{children}</>;
}

/* ── The Candidate Evidence panel ──────────────────────────────── */

export function ReadyPickProfilePanel({
  row,
  can,
  open,
  onOpenChange,
}: {
  row: PanelRow | null;
  /** What the reader may do on this row's job. */
  can: (capability: string) => boolean;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [profile, setProfile] = React.useState<ReadyPickProfile | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open || !row) return;
    let active = true;
    setLoading(true);
    setError(null);
    apiGet<ReadyPickProfile>(
      `${BASE}/jobs/${row.job_id}/candidates/${row.link_id}/profile`
    )
      .then((result) => {
        if (active) setProfile(result);
      })
      .catch((cause) => {
        if (active)
          setError(
            cause instanceof Error
              ? cause.message
              : "The Candidate Evidence could not be loaded."
          );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, row]);

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          {row ? <CandidatePhoto candidateId={row.candidate_id} name={row.full_name} /> : null}
          <SheetTitle>Candidate Evidence</SheetTitle>
          <SheetDescription>
            {row?.full_name}
            <span className="ml-2 select-all type-ref">
              {row?.system_id}
            </span>
          </SheetDescription>
        </SheetHeader>
        <div className="mt-6 space-y-6">
          <PanelState loading={loading} error={error}>
            {profile ? (
              <>
                {profile.under_integrity_review ? (
                  <p
                    className="flex items-start gap-2 rounded-xl border border-warning bg-warning/10 p-4 text-sm"
                    role="status"
                  >
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>
                      Held for integrity review. Nothing here rejects this
                      candidate; the stage control stays locked until an HR
                      Manager records a decision.
                    </span>
                  </p>
                ) : null}

                <section>
                  <h3 className="type-eyebrow">
                    Why this candidate
                  </h3>
                  <p className="mt-2 text-sm leading-6">
                    {profile.why_this_candidate ??
                      "No write-up has been produced for this candidate yet."}
                  </p>
                </section>

                <section>
                  <h3 className="type-eyebrow">
                    Dimension ratings
                  </h3>
                  {/* NAMED ratings, never raw numbers (spec-doc6 D8 / C2). No
                      screen shows the raw figures: the calibration view that
                      did was deleted in the ReadyPick release. */}
                  <dl className="mt-2 divide-y rounded-xl border">
                    {profile.dimensions.map((dimension) => (
                      <div key={dimension.dimension} className="p-3">
                        <dt className="text-sm font-semibold">{dimension.label}</dt>
                        <dd className="mt-1 text-sm">
                          {dimension.rated ? (
                            <span className="capitalize">{dimension.rating}</span>
                          ) : (
                            <span className="italic">Not assessed</span>
                          )}
                          {dimension.insufficient_evidence ? (
                            <span className="ml-2 rounded border border-border px-1.5 py-0.5 text-chip">
                              Insufficient evidence
                            </span>
                          ) : null}
                        </dd>
                        <dd className="mt-1 text-meta leading-5">
                          {dimension.question}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </section>

                {profile.open_flags.length ? (
                  <section>
                    <h3 className="type-eyebrow">
                      Open flags
                    </h3>
                    <ul className="mt-2 space-y-2">
                      {profile.open_flags.map((flag) => (
                        <li
                          key={flag.gate}
                          className="rounded-xl border border-warning p-3 text-sm"
                        >
                          <p className="font-semibold">{flag.gate}</p>
                          {flag.reasons.map((reason) => (
                            <p key={reason} className="mt-1 leading-5">
                              {reason}
                            </p>
                          ))}
                        </li>
                      ))}
                    </ul>
                  </section>
                ) : null}

                <section className="text-meta leading-5">
                  <h3 className="type-eyebrow">
                    Configuration
                  </h3>
                  <p className="mt-2">
                    Scorecard version {profile.scorecard_version ?? "not recorded"}.
                  </p>
                  <p>Scoring mode: {profile.scoring_mode ?? "not recorded"}.</p>
                </section>
              </>
            ) : null}
          </PanelState>
          {row && can(CAP.sendOutreach) && EXTRA_TIME_STATES.has(row.progress_state) ? <AssessmentExtraTime linkId={row.link_id} /> : null}
          {row ? (
            <section>
              <h3 className="type-eyebrow">
                Follow-up
              </h3>
              <div className="mt-2">
                <CandidateCasePanel
                  candidateId={row.candidate_id}
                  candidateName={row.full_name}
                  can={can}
                />
              </div>
            </section>
          ) : null}
        </div>
      </SheetContent>
    </Sheet>
  );
}

/* ── The Stage move and the integrity disposition ────────────────────────────────────────────── */

export function StageSheet({
  row,
  open,
  onOpenChange,
  onMoved,
  canDisposition,
}: {
  row: PanelRow | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onMoved: () => void;
  canDisposition: boolean;
}) {
  const { toast } = useToast();
  const [options, setOptions] = React.useState<StageOptions | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  // An answer for a candidate already left must not offer their moves on the next.
  const latest = React.useRef(0);

  const load = React.useCallback(() => {
    if (!row) return;
    const ticket = ++latest.current;
    setLoading(true);
    setError(null);
    apiGet<StageOptions>(
      `${BASE}/jobs/${row.job_id}/candidates/${row.link_id}/stage`
    )
      .then((result) => {
        if (ticket === latest.current) setOptions(result);
      })
      .catch((cause) => {
        if (ticket === latest.current)
          setError(
            cause instanceof Error ? cause.message : "Stage could not be loaded."
          );
      })
      .finally(() => {
        if (ticket === latest.current) setLoading(false);
      });
  }, [row]);

  React.useEffect(() => {
    if (open) load();
  }, [open, load]);

  const move = async (status: string) => {
    if (!row) return;
    const ticket = latest.current;
    setBusy(true);
    try {
      const result = await apiPost<StageOptions>(
        `${BASE}/jobs/${row.job_id}/candidates/${row.link_id}/stage`,
        { status }
      );
      if (ticket === latest.current) setOptions(result);
      toast({ title: `Moved to ${result.stage_label}` });
      onMoved();
    } catch (cause) {
      toast({
        title: "Stage not changed",
        description:
          cause instanceof Error ? cause.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setBusy(false);
    }
  };

  const dispose = async (disposition: string) => {
    if (!row) return;
    const ticket = latest.current;
    setBusy(true);
    try {
      await apiPost(
        `${BASE}/jobs/${row.job_id}/candidates/${row.link_id}/integrity-disposition`,
        { disposition }
      );
      toast({ title: "Integrity finding dispositioned" });
      if (ticket === latest.current) load();
      onMoved();
    } catch (cause) {
      toast({
        title: "Disposition not recorded",
        description:
          cause instanceof Error ? cause.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Stage</SheetTitle>
          <SheetDescription>{row?.full_name}</SheetDescription>
        </SheetHeader>
        <div className="mt-6 space-y-5">
          <PanelState loading={loading} error={error}>
            {options ? (
              <>
                <p className="text-sm">
                  Currently <strong>{options.stage_label}</strong>.
                </p>
                {options.can_move ? (
                  <div className="flex flex-col gap-2">
                    {/* The options come from the server. The UI hardcodes no
                        stage list: the FSM is the only thing that knows which
                        moves are legal, and each stage carries a promise the
                        transition emails reference. */}
                    {options.allowed_transitions.map((option) => (
                      <Button
                        key={option.status}
                        type="button"
                        variant="outline"
                        disabled={busy}
                        onClick={() => move(option.status)}
                      >
                        {option.label}
                      </Button>
                    ))}
                  </div>
                ) : (
                  <p
                    className="rounded-xl border border-warning bg-warning/10 p-4 text-sm"
                    role="status"
                  >
                    {options.disabled_reason}
                  </p>
                )}

                {options.under_integrity_review && canDisposition ? (
                  <section className="space-y-2 border-t pt-4">
                    <h3 className="type-eyebrow">
                      Integrity disposition
                    </h3>
                    <p className="text-meta leading-5">
                      Recording a decision is what unlocks the stage control.
                      All four are decisions; none of them is an approval, and
                      nothing here rejects the candidate on its own.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {["cleared", "escalated", "overridden", "rejected"].map(
                        (disposition) => (
                          <Button
                            key={disposition}
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={busy}
                            onClick={() => dispose(disposition)}
                            className="capitalize"
                          >
                            {disposition}
                          </Button>
                        )
                      )}
                    </div>
                  </section>
                ) : null}
              </>
            ) : null}
          </PanelState>
        </div>
      </SheetContent>
    </Sheet>
  );
}
