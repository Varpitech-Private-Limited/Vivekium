"use client";

// The Candidates list (build document 2026-12-27, section 10). One list for
// each job, seven columns: Name, AI Match, V-HINT, Join, Compensation, Resume,
// Action. Ten candidates a page, one line each, Previous and Next at the
// bottom; where the columns do not fit, one card per candidate with the same
// buttons.
//
// Two buttons above the list, Send assessments and Compare candidates. Tick
// boxes appear only after one is pressed, and ticks survive Next.
//
// The browser decides nothing: the order, every word, who may be ticked and
// who is finished are the server's. NO NUMBER is shown beside a candidate.

import * as React from "react";
import {
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  FileSearch,
  Mail,
  MailWarning,
  MessageSquareText,
  MessagesSquare,
  NotebookText,
  ScanSearch,
  Share2,
  UserRound,
  Users,
} from "lucide-react";

import { apiGet, apiPost } from "@/lib/api";
import type {
  CompareRow,
  RankedCandidate,
  RankedCandidatesResponse,
  ReviewProfileResponse,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { EmptyState, ErrorState } from "@/components/page-primitives";
import { RatingLabel } from "@/components/rating-label";
import { AiMatchDialog } from "@/components/ai-match-dialog";
import { resumeTabUrl } from "@/components/resume-viewer";
import { reportTabUrl } from "@/lib/vhint-report";
import { CandidateTeamReviewModal } from "@/components/candidate-team-review-modal";
import {
  DecisionCell,
  GradeChip,
  ProgressCell,
  RowMenu,
  SendAgainDialog,
  type MenuItem,
} from "@/components/candidate-dashboard/candidate-row";

/** The filters behind Add candidates. Each narrows the SERVER's query. */
export interface CandidateFilters {
  /** An AI Match grade word. */
  aiMatch?: string;
  /** A Type of Procurement: applied, sourced or databank. */
  sourceType?: string;
  /** Part of a candidate's name, from the header search's link. */
  search?: string;
}

type OnRow = (row: RankedCandidate) => void;
type Mode = "send" | "compare" | null;

/** Compare candidates takes 2 to 10 (section 10). */
const COMPARE_MAX = 10;
const COMPARE_MIN = 2;

/** The list's width under which the seven columns run into each other. The
 *  list's and not the window's: the sidebar takes 190 px when it is open. */
const TABLE_MIN_WIDTH = 1000;

/** A finished assessment of this application: only then are there Conversation notes to open.
 *  "completed" is a result that may not be read (closed job or no consent), so it is left out. */
const NOTES_STATES: ReadonlySet<RankedCandidate["progress_state"]> = new Set(["writing", "waiting_credits", "failed", "finished"]);
const hasNotes = (row: RankedCandidate) => NOTES_STATES.has(row.progress_state) && !row.earlier_report;

/** No room for the table: one card per candidate instead. */
function useIsNarrow(list: React.RefObject<HTMLElement>): boolean {
  const [narrow, setNarrow] = React.useState(false);
  React.useEffect(() => {
    if (!list.current || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([{ contentRect }]) => setNarrow(contentRect.width < TABLE_MIN_WIDTH));
    observer.observe(list.current);
    return () => observer.disconnect();
  }, [list]);
  return narrow;
}

const DASH = "\u2013";

function Fact({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[9rem_minmax(0,1fr)] gap-3 py-1.5 text-sm">
      <dt className="font-semibold">{label}</dt>
      <dd>{value ?? "Not stated"}</dd>
    </div>
  );
}

/** Email (owner 2026-12-30), then item 9: pay, notice and education, read from the form first, then the
 *  resume. "Not stated" only when none of them says it. */
function ProfileDialog({ row, onClose }: { row: RankedCandidate | null; onClose: () => void }) {
  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>{row?.full_name}</DialogTitle>
          <DialogDescription>{row?.reference_code}</DialogDescription>
        </DialogHeader>
        {row ? (
          <dl>
            <Fact
              label="Email"
              value={
                row.email ? (
                  <a className="break-all text-primary underline underline-offset-4" href={`mailto:${row.email}`}>
                    {row.email}
                  </a>
                ) : null
              }
            />
            <Fact label="Source" value={row.applicant_label ?? row.source_type_label} />
            <Fact label="Expected pay" value={row.expected_pay} />
            <Fact label="Notice period" value={row.notice_period} />
            <Fact label="Education" value={row.education} />
          </dl>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function ValidationAnswersDialog({ row, onClose }: { row: RankedCandidate | null; onClose: () => void }) {
  const answers = row?.validation_answers ?? [];
  const groups: Array<{ title: string; items: typeof answers }> = [];
  for (const item of answers) {
    const title = item.group ?? "Application";
    let group = groups.find((g) => g.title === title);
    if (!group) {
      group = { title, items: [] };
      groups.push(group);
    }
    group.items.push(item);
  }
  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[88vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Validation answers</DialogTitle>
          <DialogDescription>
            {row?.full_name ?? "Candidate"}&apos;s application and profile answers, exactly as submitted.
          </DialogDescription>
        </DialogHeader>
        {answers.length ? (
          <div className="space-y-5">
            {groups.map((group) => (
              <div key={group.title}>
                <h3 className="mb-2 text-sm font-semibold">{group.title}</h3>
                <dl className="divide-y rounded-xl border">
                  {group.items.map((item) => (
                    <div key={item.key} className="p-4">
                      <dt className="text-sm font-semibold">{item.question}</dt>
                      <dd className="mt-2 whitespace-pre-wrap text-sm">{item.answer?.trim() || "Not answered"}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ))}
          </div>
        ) : (
          <p className="rounded-xl border border-dashed p-5 text-sm">
            No validation answers were recorded for this application.
          </p>
        )}
      </DialogContent>
    </Dialog>
  );
}

/** V-HINT's View: the Overall Analysis remark, with the full report a click away. */
function RemarksDialog({
  jobId,
  row,
  onClose,
  canOpenReport,
}: {
  jobId: string;
  row: RankedCandidate | null;
  onClose: () => void;
  canOpenReport?: boolean;
}) {
  const [remark, setRemark] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const linkId = row?.link_id;
  const reportLink = row?.report_link_id ?? linkId;
  React.useEffect(() => {
    if (!linkId) return;
    let live = true;
    setRemark(null);
    setError(null);
    apiGet<{ overall?: { narrative?: string } }>(`/api/v2/vhint/links/${reportLink}`)
      .then((report) => live && setRemark(report.overall?.narrative ?? ""))
      .catch((e) => live && setError(e instanceof Error ? e.message : "The remarks could not be loaded."));
    return () => {
      live = false;
    };
  }, [linkId, reportLink]);
  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>Overall Analysis: {row?.full_name}</DialogTitle>
          <DialogDescription>
            {row?.vhint_grade ? <GradeChip grade={row.vhint_grade} /> : null}
            {row?.earlier_report ? <span className="ml-2 text-xs">From the earlier job</span> : null}
          </DialogDescription>
        </DialogHeader>
        {error ? (
          <p className="text-sm">{error}</p>
        ) : remark === null ? (
          <Skeleton className="h-24 w-full" />
        ) : (
          <p className="whitespace-pre-wrap text-sm leading-relaxed">{remark}</p>
        )}
        {canOpenReport && row ? (
          <DialogFooter>
            <Button asChild>
              <a
                href={reportTabUrl(jobId, row.link_id, row.report_link_id)}
                target="_blank"
                rel="noopener"
                aria-label={`Open the full report of ${row.full_name}, opens in a new tab`}
                onClick={onClose}
              >
                Open full report
              </a>
            </Button>
          </DialogFooter>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

/** Compare candidates: name, Overall Analysis grade, the main reason, Open
 *  report. No total, no rank, no "best candidate". */
function CompareDialog({
  jobId,
  rows,
  onClose,
  canOpenReport,
}: {
  jobId: string;
  rows: CompareRow[] | null;
  onClose: () => void;
  canOpenReport?: boolean;
}) {
  return (
    <Dialog open={rows !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[88vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Compare candidates</DialogTitle>
          <DialogDescription>In order of Overall Analysis, then by name.</DialogDescription>
        </DialogHeader>
        <ul className="divide-y rounded-xl border">
          {(rows ?? []).map((row) => (
            <li key={row.link_id} className="flex items-start gap-3 p-3">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold">{row.full_name}</span>
                  <GradeChip grade={row.vhint_grade} />
                </div>
                <p className="mt-1 line-clamp-2 text-sm">{row.reason}</p>
              </div>
              {canOpenReport ? (
                <Button size="sm" variant="outline" asChild>
                  <a
                    href={reportTabUrl(jobId, row.link_id, row.report_link_id)}
                    target="_blank"
                    rel="noopener"
                    aria-label={`Open the report of ${row.full_name}, opens in a new tab`}
                  >
                    Open report
                  </a>
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      </DialogContent>
    </Dialog>
  );
}

function Confirm({
  text,
  onCancel,
  onOk,
  busy,
}: {
  text: string | null;
  onCancel: () => void;
  onOk: () => void;
  busy: boolean;
}) {
  return (
    <Dialog open={text !== null} onOpenChange={(open) => !open && onCancel()}>
      <DialogContent className="max-w-sm">
        <DialogHeader>
          <DialogTitle>{text}</DialogTitle>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onCancel}>
            Cancel
          </Button>
          <Button disabled={busy} onClick={onOk}>
            OK
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export function CandidateRankingTable({
  jobId,
  filters,
  reloadKey = 0,
  canOpenReport,
  onOpenTranscript,
  onOpenEvidence,
  onOpenConversationNotes,
  onOpenMessages,
  onOpenBackgroundCheck,
  onShare,
  canReview = false,
  canSend = false,
  canCompare = false,
  canMoveTo,
  canOpenResume = true,
}: {
  jobId: string;
  filters?: CandidateFilters;
  /** Bump to re-read, e.g. after a matching run or an upload. */
  reloadKey?: number;
  /** Each handler is omitted when the reader may not use it on this job. */
  /** The V-HINT report opens in a new tab, like the resume (owner, 2026-12-28). */
  canOpenReport?: boolean;
  onOpenTranscript?: OnRow;
  onOpenEvidence?: OnRow;
  onOpenConversationNotes?: OnRow;
  onOpenMessages?: OnRow;
  onOpenBackgroundCheck?: OnRow;
  onShare?: OnRow;
  canReview?: boolean;
  /** send_outreach: Send assessments. */
  canSend?: boolean;
  /** view_candidate_reports: Compare candidates. */
  canCompare?: boolean;
  /** Which decisions the reader may take; omit when none. */
  canMoveTo?: (stage: string) => boolean;
  canOpenResume?: boolean;
}) {
  const { toast } = useToast();
  const aiMatch = filters?.aiMatch ?? "";
  const sourceType = filters?.sourceType ?? "";
  const search = filters?.search ?? "";
  const [page, setPage] = React.useState(1);
  const [data, setData] = React.useState<RankedCandidatesResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [mode, setMode] = React.useState<Mode>(null);
  // Ticks survive Next: a set of link ids, not rows of one page.
  const [ticked, setTicked] = React.useState<Set<string>>(new Set());
  const [confirm, setConfirm] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [compared, setCompared] = React.useState<CompareRow[] | null>(null);
  const [aiMatchRow, setAiMatchRow] = React.useState<RankedCandidate | null>(null);
  const [remarksRow, setRemarksRow] = React.useState<RankedCandidate | null>(null);
  const [profileRow, setProfileRow] = React.useState<RankedCandidate | null>(null);
  const [correcting, setCorrecting] = React.useState<RankedCandidate | null>(null);
  const [validationRow, setValidationRow] = React.useState<RankedCandidate | null>(null);
  const [teamReviewRow, setTeamReviewRow] = React.useState<RankedCandidate | null>(null);
  const listRef = React.useRef<HTMLElement>(null);
  const narrow = useIsNarrow(listRef);

  // A changed filter changes what page 1 means. Done while rendering, so the
  // old page number is never asked of the new filter.
  const question = [aiMatch, sourceType, search].join("\n");
  const [asked, setAsked] = React.useState(question);
  if (asked !== question) {
    setAsked(question);
    setPage(1);
  }

  // A slow answer for a filter or page already left must not overwrite this one.
  const latest = React.useRef(0);
  const load = React.useCallback(async () => {
    const ticket = ++latest.current;
    setLoading(true);
    setLoadError(null);
    try {
      const query = new URLSearchParams({ page: String(page) });
      if (aiMatch) query.set("ai_match", aiMatch);
      if (sourceType) query.set("source_type", sourceType);
      if (search) query.set("search", search);
      const res = await apiGet<RankedCandidatesResponse>(`/jobs/${jobId}/candidates?${query.toString()}`);
      if (ticket === latest.current) setData(res);
    } catch (e) {
      if (ticket !== latest.current) return;
      setLoadError(e instanceof Error ? e.message : "The request did not complete.");
      setData(null);
    } finally {
      if (ticket === latest.current) setLoading(false);
    }
  }, [jobId, page, aiMatch, sourceType, search]);

  const [writes, reload] = React.useReducer((count: number) => count + 1, 0);
  React.useEffect(() => {
    void load();
  }, [load, reloadKey, writes]);

  const rows = data?.results ?? [];
  const tickable = (row: RankedCandidate) =>
    mode === "send" ? row.can_send_assessment : mode === "compare" ? row.can_compare : false;
  const full = mode === "compare" && ticked.size >= COMPARE_MAX;

  const start = (next: Mode) => {
    setMode(next);
    setTicked(new Set());
  };
  const toggle = (linkId: string) =>
    setTicked((now) => {
      const next = new Set(now);
      if (next.has(linkId)) next.delete(linkId);
      else if (!(mode === "compare" && next.size >= COMPARE_MAX)) next.add(linkId);
      return next;
    });

  const selectAll = async () => {
    try {
      const res = await apiGet<{ link_ids: string[] }>(`/jobs/${jobId}/candidates/invitable`);
      setTicked(new Set(res.link_ids));
    } catch (e) {
      toast({ title: "Could not select everyone", description: e instanceof Error ? e.message : undefined, variant: "destructive" });
    }
  };

  const ask = () =>
    setConfirm(
      mode === "send"
        ? `${plural(ticked.size, "candidate")} will receive the assessment email.`
        : `${plural(ticked.size, "candidate")} selected.`,
    );

  const go = async () => {
    setBusy(true);
    const ids = [...ticked];
    try {
      if (mode === "send") {
        const res = await apiPost<{ invited: number; skipped: { reason: string }[] }>(
          `/pipeline/jobs/${jobId}/select-candidates`,
          { link_ids: ids },
        );
        toast({
          title: `${plural(res.invited, "assessment email")} sent`,
          description: res.skipped.length
            ? `${res.skipped.length} not sent. ${[...new Set(res.skipped.map((s) => s.reason))].join(" ")}`
            : undefined,
        });
        reload();
      } else {
        const query = new URLSearchParams();
        ids.forEach((id) => query.append("link_ids", id));
        setCompared((await apiGet<{ results: CompareRow[] }>(`/jobs/${jobId}/candidates/compare?${query}`)).results);
      }
      setConfirm(null);
      start(null);
    } catch (e) {
      toast({
        title: mode === "send" ? "The emails were not sent" : "The comparison could not open",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setBusy(false);
    }
  };

  /** Opening an Old Profile's AI Match records the review (spec 3.2), never
   *  blocking the reading on the record. */
  const openAiMatch = (row: RankedCandidate) => {
    setAiMatchRow(row);
    if (row.profile_age !== "old" || row.review_charged) return;
    void apiPost<ReviewProfileResponse>(`/jobs/${jobId}/candidates/${row.link_id}/review`)
      .then(reload)
      .catch(() => undefined);
  };

  const menu: MenuItem[] = (
    [
      { label: "Profile", icon: UserRound, open: setProfileRow },
      { label: "Questions and answers", icon: MessagesSquare, open: onOpenTranscript },
      { label: "Candidate evidence", icon: FileSearch, open: onOpenEvidence },
      { label: "Validation answers", icon: ClipboardList, open: setValidationRow },
      { label: "Messages", icon: Mail, open: onOpenMessages },
      {
        label: "Correct email",
        icon: MailWarning,
        open: canSend ? setCorrecting : undefined,
        // An undelivered email has Send again on the row, which corrects it too.
        shown: (row) => row.can_correct_email && !row.can_send_again,
      },
      { label: "Background check", icon: ScanSearch, open: onOpenBackgroundCheck },
      { label: "Team review", icon: MessageSquareText, open: canReview ? setTeamReviewRow : undefined },
      { label: "Conversation notes", icon: NotebookText, open: onOpenConversationNotes, shown: hasNotes },
      { label: "Share", icon: Share2, open: onShare },
    ] as Array<Omit<MenuItem, "open"> & { open?: OnRow }>
  ).flatMap(({ open, ...item }) => (open ? [{ ...item, open }] : []));

  const tick = (row: RankedCandidate) =>
    mode ? (
      <input
        type="checkbox"
        aria-label={`Tick ${row.full_name}`}
        className={cn("block accent-foreground", narrow ? "h-5 w-5" : "h-4 w-4")}
        checked={ticked.has(row.link_id)}
        disabled={!tickable(row) || (full && !ticked.has(row.link_id))}
        onChange={() => toggle(row.link_id)}
      />
    ) : null;

  const name = (row: RankedCandidate) => (
    <div className={cn("flex min-w-0 items-center gap-1", narrow && "[&>button]:size-11")}>
      <span data-candidate-name className="truncate font-medium" title={`${row.full_name}, ${row.reference_code ?? ""}`}>
        {row.full_name}
      </span>
      {row.applicant_label ? (
        <span className="shrink-0 rounded border border-border bg-muted px-1 text-chip font-semibold" title={row.applicant_label}>
          {row.source_type_label}
        </span>
      ) : null}
      <RowMenu row={row} items={menu} />
    </div>
  );

  const match = (row: RankedCandidate) => (
    <button
      type="button"
      aria-label={`${row.ai_match_label ?? row.ai_match_status_word ?? "Not checked yet"}: AI Match details for ${row.full_name}`}
      onClick={() => openAiMatch(row)}
      className="inline-flex max-w-full items-center rounded text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      {row.ai_match_label ? (
        <RatingLabel label={row.ai_match_label} className="whitespace-nowrap" />
      ) : (
        <span className="whitespace-nowrap underline underline-offset-4">{row.ai_match_status_word ?? "Not checked yet"}</span>
      )}
    </button>
  );

  const vhintStatus = (row: RankedCandidate) =>
    row.vhint_grade ? (
      <span className="flex min-w-0 items-center gap-2">
        <GradeChip grade={row.vhint_grade} />
        {row.earlier_report ? (
          <span className="truncate text-xs" title="From the earlier job. Never charged again.">
            From the earlier job
          </span>
        ) : null}
        {canOpenReport ? (
          <button
            type="button"
            onClick={() => setRemarksRow(row)}
            aria-label={`View the Overall Analysis of ${row.full_name}`}
            className="text-xs font-semibold underline underline-offset-4"
          >
            View
          </button>
        ) : null}
      </span>
    ) : row.progress_state === "completed" && row.has_report && canOpenReport ? (
      <a
        href={reportTabUrl(jobId, row.link_id, row.report_link_id)}
        target="_blank"
        rel="noopener"
        aria-label={`${row.progress}: the report of ${row.full_name}, opens in a new tab`}
        className="text-xs font-semibold underline underline-offset-4"
      >
        {row.progress}
      </a>
    ) : (
      <ProgressCell row={row} canSend={canSend} onChanged={reload} />
    );

  // One small consent label under the V-HINT status (owner, 2026-12-29): no new column.
  const vhint = (row: RankedCandidate) => (
    <span className="flex min-w-0 flex-col gap-0.5">
      {vhintStatus(row)}
      <span className="truncate text-xs text-muted-foreground" title={row.consent_label}>
        {row.consent_label}
      </span>
    </span>
  );

  const resume = (row: RankedCandidate) => {
    const url =
      canOpenResume && row.has_resume
        ? resumeTabUrl({ profileId: row.profile_id, resumeFileName: row.resume_filename, resumeMimeType: row.resume_mime_type })
        : null;
    return url ? (
      <a
        href={url}
        target="_blank"
        rel="noopener"
        aria-label={`View the resume of ${row.full_name}, opens in a new tab`}
        className="text-xs font-semibold underline underline-offset-4"
      >
        View
      </a>
    ) : (
      <span className="text-xs">{DASH}</span>
    );
  };

  const word = (value: string | null) => <span className="whitespace-nowrap text-xs">{value ?? DASH}</span>;
  const decision = (row: RankedCandidate) => <DecisionCell row={row} canMoveTo={canMoveTo} onChanged={reload} />;
  const greyed = (row: RankedCandidate) => row.progress_state !== "finished";

  const CELL = "h-10 border-b border-border px-2 py-1 align-middle";
  const HEAD = "h-9 border-b border-border bg-secondary px-2 text-left align-middle text-table-head font-semibold uppercase whitespace-nowrap";

  return (
    <section ref={listRef} aria-label="Candidate list" className="rounded-2xl border border-border bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2">
        <p className="text-sm">
          {data && data.total > 0 ? (
            <>
              <span className="font-semibold">{data.under_process} under process</span>
              <span className="mx-2" aria-hidden="true">
                |
              </span>
              Showing {data.range_start} to {data.range_end} of {plural(data.total, "candidate")}
            </>
          ) : loading ? (
            <span role="status" className="sr-only">
              Loading candidates
            </span>
          ) : loadError ? (
            "Candidates could not be loaded."
          ) : (
            "No candidates to show."
          )}
        </p>
        {mode ? (
          <div role="group" aria-label={mode === "send" ? "Send assessments" : "Compare candidates"} className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium" role="status">
              {mode === "compare"
                ? full
                  ? `${ticked.size} selected, the most that can be compared`
                  : `${ticked.size} selected (2 to 10)`
                : `${ticked.size} selected`}
            </span>
            {mode === "send" ? (
              <Button size="sm" variant="outline" className="h-8" onClick={() => void selectAll()}>
                Select all
              </Button>
            ) : null}
            <Button
              size="sm"
              className="h-8"
              disabled={mode === "send" ? ticked.size === 0 : ticked.size < COMPARE_MIN}
              onClick={ask}
            >
              {mode === "send" ? "Send" : "Compare"}
            </Button>
            <Button size="sm" variant="ghost" className="h-8" onClick={() => start(null)}>
              Cancel
            </Button>
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            {canSend ? (
              <Button size="sm" variant="outline" className="h-8" onClick={() => start("send")}>
                Send assessments
              </Button>
            ) : null}
            {canCompare ? (
              <Button size="sm" variant="outline" className="h-8" onClick={() => start("compare")}>
                Compare candidates
              </Button>
            ) : null}
          </div>
        )}
      </div>

      {rows.length === 0 && loading ? (
        <div aria-hidden="true" className="space-y-2 border-t border-border p-4">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-8 w-full rounded" />
          ))}
        </div>
      ) : rows.length === 0 && loadError ? (
        <ErrorState
          title="Could not load candidates"
          description={loadError}
          action={
            <Button variant="outline" onClick={() => void load()}>
              Try again
            </Button>
          }
        />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={Users}
          title={aiMatch || sourceType || search ? "No candidates match these filters" : "No candidates yet"}
          description={
            aiMatch || sourceType || search
              ? "Clear a filter to see more of this job's candidates."
              : "Add candidates, or wait for applications to arrive."
          }
        />
      ) : narrow ? (
        <ul aria-label="Candidates" className="space-y-3 border-t border-border p-3">
          {rows.map((row) => (
            <li
              key={row.link_id}
              data-card
              data-unfinished={greyed(row) || undefined}
              className={cn(
                "space-y-2 rounded-xl border border-border p-3",
                ticked.has(row.link_id) ? "bg-brand-100" : "bg-surface",
                greyed(row) && "text-muted-foreground",
              )}
            >
              <div className="flex items-center gap-2">
                {tick(row)}
                {name(row)}
              </div>
              <dl className="grid max-w-md grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
                <dt className="font-semibold">AI Match</dt>
                <dd>{match(row)}</dd>
                <dt className="font-semibold">V-HINT</dt>
                <dd>{vhint(row)}</dd>
                <dt className="font-semibold">Join</dt>
                <dd>{word(row.join_grade)}</dd>
                <dt className="font-semibold">Compensation</dt>
                <dd>{word(row.compensation_label)}</dd>
                <dt className="font-semibold">Resume</dt>
                <dd>{resume(row)}</dd>
              </dl>
              {decision(row)}
            </li>
          ))}
        </ul>
      ) : (
        <div className="border-t border-border">
          <table aria-label="Candidates" className="w-full table-fixed border-separate border-spacing-0 text-table">
            <colgroup>
              {mode ? <col style={{ width: 40 }} /> : null}
              <col />
              <col style={{ width: "11%" }} />
              <col style={{ width: "15%" }} />
              <col style={{ width: "8%" }} />
              <col style={{ width: "13%" }} />
              <col style={{ width: "6%" }} />
              <col style={{ width: "26%" }} />
            </colgroup>
            <thead>
              <tr>
                {mode ? (
                  <th scope="col" className={HEAD}>
                    <span className="sr-only">Tick</span>
                  </th>
                ) : null}
                {["Name", "AI Match", "V-HINT", "Join", "Compensation", "Resume", "Action"].map((label) => (
                  <th key={label} scope="col" className={HEAD}>
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr
                  key={row.link_id}
                  data-row
                  data-unfinished={greyed(row) || undefined}
                  className={cn(
                    "hover:bg-secondary",
                    ticked.has(row.link_id) && "bg-brand-100",
                    greyed(row) && "text-muted-foreground",
                  )}
                >
                  {mode ? <td className={CELL}>{tick(row)}</td> : null}
                  <td className={CELL}>{name(row)}</td>
                  <td className={CELL}>{match(row)}</td>
                  <td className={cn(CELL, "overflow-hidden")}>{vhint(row)}</td>
                  <td className={CELL}>{row.join_grade ? <GradeChip grade={row.join_grade} /> : word(null)}</td>
                  <td className={CELL}>{word(row.compensation_label)}</td>
                  <td className={CELL}>{resume(row)}</td>
                  <td className={CELL}>{decision(row)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data && data.total_pages > 1 ? (
        <nav className="flex items-center justify-end gap-2 border-t border-border px-4 py-1.5" aria-label="Candidate pages">
          <Button
            variant="outline"
            size="sm"
            className="h-8 gap-1"
            disabled={!data.has_previous || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" /> Previous
          </Button>
          <span className="text-sm">
            Page {data.page} of {data.total_pages}
          </span>
          <Button
            variant="outline"
            size="sm"
            className="h-8 gap-1"
            disabled={!data.has_next || loading}
            onClick={() => setPage((p) => p + 1)}
          >
            Next <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </nav>
      ) : null}

      <Confirm text={confirm} busy={busy} onCancel={() => setConfirm(null)} onOk={() => void go()} />
      <CompareDialog jobId={jobId} rows={compared} onClose={() => setCompared(null)} canOpenReport={canOpenReport} />
      <RemarksDialog jobId={jobId} row={remarksRow} onClose={() => setRemarksRow(null)} canOpenReport={canOpenReport} />
      <ProfileDialog row={profileRow} onClose={() => setProfileRow(null)} />
      <ValidationAnswersDialog row={validationRow} onClose={() => setValidationRow(null)} />
      <SendAgainDialog row={correcting} onClose={() => setCorrecting(null)} onDone={reload} />
      <AiMatchDialog row={aiMatchRow} open={aiMatchRow !== null} onOpenChange={(open) => !open && setAiMatchRow(null)} />
      <CandidateTeamReviewModal
        linkId={teamReviewRow?.link_id ?? null}
        candidateName={teamReviewRow?.full_name ?? "Candidate"}
        open={teamReviewRow !== null}
        onOpenChange={(open) => !open && setTeamReviewRow(null)}
      />
    </section>
  );
}
