"use client";

// The candidate table. Lives on the Candidates page (owner, 2026-12-21), for
// the job chosen in that page's selector.
//
// ONE ROW IS ONE LINE. Every column has a real width (`columnsFor`), nothing
// wraps, and what does not fit is cut short with its full text in the title
// and in the details that open under the row. The table is wider than most
// screens on purpose: it scrolls sideways inside its own box while the tick
// box and the candidate stay pinned, and the page itself never moves. Below
// `lg` each candidate is a card instead.
//
// Two rules this component exists to honour:
//   * NO NUMBERS. Every rating is a word label supplied by the backend; this
//     file contains no score, percentage, or rank arithmetic at all, and the
//     API sends none (the row schema forbids undeclared keys).
//   * NO CLIENT SORT. Order comes from the API, which sorts in SQL on one
//     derived key with a total order (arrival, then id). Re-sorting a single
//     page here would let a candidate appear on two pages, or on none.

import * as React from "react";
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  FileSearch,
  Mail,
  MessageSquareText,
  MessagesSquare,
  ScanSearch,
  Share2,
  NotebookText,
  ShieldCheck,
  Users,
} from "lucide-react";

import { apiGet, apiPost } from "@/lib/api";
import type {
  ProfileAge,
  RankedCandidate,
  RankedCandidatesResponse,
  ReviewProfileResponse,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/page-primitives";
import { BandLegend, RatingLabel } from "@/components/rating-label";
import { AiMatchDialog } from "@/components/ai-match-dialog";
import { ProcurementBadge } from "@/components/procurement-badge";
import { StageBadge, StatusActions } from "@/components/pipeline-status";
import {
  CandidateDetails,
  RowActions,
  SkillLine,
  type RowHandlers,
} from "@/components/candidate-dashboard/candidate-row";
import { TooltipProvider } from "@/components/ui/tooltip";
import { CandidateTeamReviewModal } from "@/components/candidate-team-review-modal";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export interface CandidateRankingTableHandle {
  reload: () => void;
}

/** The compact filters above the table. Each narrows the SERVER's query, so
 *  the count and the pages describe the filtered list, never one page of it. */
export interface CandidateFilters {
  /** An AI Match grade word. */
  aiMatch?: string;
  /** A Type of Procurement: applied, sourced or databank. */
  sourceType?: string;
  /** A pipeline stage. */
  status?: string;
  /** Part of a candidate's name, from the header search's link. */
  search?: string;
}

interface Column {
  key: string;
  label: string;
  /** Pixels. The last column has none and takes what is left over. */
  width: number | string;
}

/** The columns, ONE list for the widths and the headers, so every header sits
 *  over its cells. Actions come before the comparison columns: they are what a
 *  row is opened for, and must be in view without scrolling from `lg` up,
 *  with the sidebar open. From 1280 px the status and the decision are too. */
function columnsFor({ selectable, decides }: { selectable: boolean; decides: boolean }): Column[] {
  return [
    ...(selectable ? [{ key: "select", label: "", width: SELECT_WIDTH }] : []),
    { key: "candidate", label: "Candidate", width: "var(--candidate)" },
    { key: "ai_match", label: "AI Match", width: "var(--match)" },
    { key: "actions", label: "Actions", width: "var(--actions)" },
    { key: "status", label: "Status", width: "var(--status)" },
    ...(decides ? [{ key: "decision", label: "Decision", width: "var(--decision)" }] : []),
    { key: "must", label: "Must-have", width: 224 },
    { key: "nice", label: "Nice-to-have", width: 204 },
    { key: "ctc", label: "CTC Match", width: 128 },
    { key: "notice", label: "Notice Period", width: 140 },
    { key: "education", label: "Education", width: 124 },
    { key: "bgv", label: "Background Check", width: 168 },
    { key: "source", label: "Source", width: 200 },
  ];
}

const SELECT_WIDTH = 44;
const CANDIDATE_WIDTH = 236;

/** The columns up to the decision fit the table's box: with room, with less of
 *  it (`TIGHT` in candidate-row.tsx, same widths), and with the actions as
 *  icons (`COMPACT` there). `scripts/candidates-layout.mjs` measures them. */
const FIRST_WIDTHS = cn(
  "[--candidate:236px] [--match:140px] [--actions:384px] [--status:112px] [--decision:140px]",
  "[@container(min-width:904px)_and_(max-width:1055px)]:[--candidate:160px] [@container(max-width:903px)]:[--candidate:196px]",
  "[@container(max-width:1055px)]:[--match:128px] [@container(max-width:1055px)]:[--status:96px] [@container(max-width:1055px)]:[--decision:128px]",
  "[@container(min-width:904px)_and_(max-width:1055px)]:[--actions:348px] [@container(max-width:903px)]:[--actions:200px]",
);

/** Cells paint their own background: the pinned ones must hide what scrolls
 *  under them, and one rule for all keeps a hovered row one colour. */
const CELL =
  "h-14 border-b border-border bg-surface px-3 py-1.5 [@container(max-width:1055px)]:px-2 align-middle group-hover:bg-secondary group-data-[state=selected]:bg-brand-100";
const HEAD =
  "h-10 whitespace-nowrap border-b border-border bg-secondary px-3 [@container(max-width:1055px)]:px-2 text-left align-middle text-table-head font-semibold uppercase";
const PINNED = "sticky z-10";
const PINNED_EDGE = "border-r";

const NARROW = "(max-width: 1023px)";

/** Whether the screen is too narrow for the pinned columns: cards instead. */
function useIsNarrow(): boolean {
  return React.useSyncExternalStore(
    (changed) => {
      const query = window.matchMedia?.(NARROW);
      query?.addEventListener("change", changed);
      return () => query?.removeEventListener("change", changed);
    },
    () => window.matchMedia?.(NARROW)?.matches ?? false,
    () => false,
  );
}

/** Which way the box can still scroll sideways. */
function useSideways(box: React.RefObject<HTMLDivElement>, shown: boolean) {
  const [more, setMore] = React.useState({ left: false, right: false });
  const measure = React.useCallback(() => {
    const el = box.current;
    if (!el) return;
    const left = el.scrollLeft > 1;
    const right = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
    setMore((now) => (now.left === left && now.right === right ? now : { left, right }));
  }, [box]);
  React.useEffect(() => {
    measure();
    if (!shown || !box.current || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [box, measure, shown]);
  return { more, measure };
}

/** A small set of choices, one pressed. */
function Choices<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: ReadonlyArray<readonly [T, string]>;
  onChange: (value: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap rounded-lg border border-border p-0.5">
      {options.map(([option, text]) => (
        <button
          key={option}
          type="button"
          aria-pressed={value === option}
          onClick={() => onChange(option)}
          className={cn(
            "whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            value === option ? "bg-primary text-primary-foreground" : "hover:bg-brand-100/60",
          )}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

function ValidationAnswersModal({
  row,
  open,
  onOpenChange,
}: {
  row: RankedCandidate | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const answers = row?.validation_answers ?? [];
  // Grouped by the application's own six fields plus the profile form's own
  // sections, so 44 answers read as two questionnaires rather than one flat
  // wall of text. Order follows first appearance, which is already form order
  // (the server assembles it that way).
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
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Validation Q&amp;A</DialogTitle>
          <DialogDescription>
            {row?.full_name ?? "Candidate"}&apos;s application and profile answers, shown exactly as submitted and without AI scoring.
          </DialogDescription>
        </DialogHeader>
        {answers.length ? (
          <div className="space-y-5">
            {groups.map((group) => (
              <div key={group.title}>
                <h4 className="mb-2 type-eyebrow text-muted-foreground">
                  {group.title}
                </h4>
                <dl className="divide-y rounded-xl border">
                  {group.items.map((item) => (
                    <div key={item.key} className="p-4">
                      <dt className="text-sm font-semibold">{item.question}</dt>
                      <dd className="mt-2 whitespace-pre-wrap text-sm">
                        {item.answer?.trim() || "Not answered"}
                      </dd>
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

/** The grade as a chip that opens the evidence behind it, or the server's word
 *  when there is no grade. */
function AiMatchCell({
  row,
  onOpen,
}: {
  row: RankedCandidate;
  onOpen: (row: RankedCandidate) => void;
}) {
  return (
    <div data-testid="ai-match-cell" className="flex min-w-0 flex-col items-start">
      <button
        type="button"
        aria-label={`AI Match details for ${row.full_name}`}
        title="Open the evidence behind this grade"
        onClick={() => onOpen(row)}
        className="inline-flex max-w-full items-center gap-1 rounded text-xs font-medium underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring max-lg:min-h-11"
      >
        {row.ai_match_label ? (
          <RatingLabel label={row.ai_match_label} className="whitespace-nowrap" />
        ) : (
          <span className="whitespace-nowrap">{row.ai_match_status_word ?? "Not checked yet"}</span>
        )}
        <ChevronRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      </button>
      {row.ai_match_stale ? (
        <span className="block text-xs" title="Run AI matching to refresh this check">
          Out of date
        </span>
      ) : null}
    </div>
  );
}

/** Who this is: the name, the reference and whether they are new. */
function CandidateName({ row }: { row: RankedCandidate }) {
  return (
    <div className="min-w-0 flex-1">
      <div className="flex min-w-0 items-center gap-1.5">
        <span
          data-candidate-name
          title={row.full_name}
          className="font-medium max-lg:text-base max-lg:leading-snug lg:truncate"
        >
          {row.full_name}
        </span>
        {row.is_new_candidate ? (
          <span data-chip className="shrink-0 rounded border border-border bg-muted px-1.5 text-chip font-semibold">
            New
          </span>
        ) : null}
      </div>
      {/* COMPANY-JOB-CANDIDATE, monospace so codes line up and can be compared
          by eye. A label, never a permission. */}
      {row.reference_code ? (
        <span
          data-reference-code
          className="block select-all truncate type-ref"
          title={row.reference_code}
        >
          {row.reference_code}
        </span>
      ) : null}
    </div>
  );
}

/** One short word from the server on one line. */
function Word({ children }: { children: string }) {
  return (
    <span className="block truncate text-xs" title={children}>
      {children}
    </span>
  );
}

export function CandidateRankingTable({
  jobId,
  onOpenReport,
  onOpenTranscript,
  onOpenEvidence,
  onOpenStage,
  onOpenNotes,
  onOpenMessages,
  onOpenBackgroundCheck,
  canDownloadReport = false,
  onEmail,
  onSelectionChange,
  canMoveTo,
  canOpenResume = true,
  onShare,
  canReview = false,
  reloadKey = 0,
  filters,
}: {
  jobId: string;
  /** Omit to hide it (caller lacks view_candidate_reports on this job). */
  onOpenReport?: (row: RankedCandidate) => void;
  /**
   * Open the question-and-answer transcript. Separate from the report on
   * purpose, and available EARLIER than it: the transcript exists the moment
   * the candidate answers question one, while the report does not exist until
   * they finish. A recruiter chasing a stalled assessment needs the former.
   * Omit to hide it (caller lacks view_detailed_analysis on this job).
   */
  onOpenTranscript?: (row: RankedCandidate) => void;
  /** Open the Candidate Evidence panel. Omit to hide it (caller lacks
   *  view_candidate_reports). */
  onOpenEvidence?: (row: RankedCandidate) => void;
  /** Open the Stage box. Omit to hide it (caller lacks integrity_disposition). */
  onOpenStage?: (row: RankedCandidate) => void;
  /** Open the Conversation notes. Omit to hide them (caller lacks
   *  view_candidate_reports). */
  onOpenNotes?: (row: RankedCandidate) => void;
  /** Omit to hide it (caller lacks view_candidate_communication). */
  onOpenMessages?: (row: RankedCandidate) => void;
  /** Omit to hide it (caller lacks view_bgv). */
  onOpenBackgroundCheck?: (row: RankedCandidate) => void;
  /** Whether the caller may save the report as a PDF. */
  canDownloadReport?: boolean;
  /** Omit to hide the email action (caller lacks send_outreach). */
  onEmail?: (rows: RankedCandidate[]) => void;
  /** Which stages the caller may move somebody to on this job. Omit to hide
   *  the status actions (caller may move nobody). */
  canMoveTo?: (stage: string) => boolean;
  /** Whether the caller may view candidate profiles on this job. */
  canOpenResume?: boolean;
  /** Share a candidate with a colleague. Omit to hide it. */
  onShare?: (row: RankedCandidate) => void;
  /** Offer Team review in the row's menu (caller has add_team_review_remark): an
   *  opinion on the panel, which is not the same authority as deciding. */
  canReview?: boolean;
  /** Notified whenever the tick-box selection changes, so the job page can
   *  offer "Send Assessment Invitations" for the selected rows. */
  onSelectionChange?: (rows: RankedCandidate[]) => void;
  /** Bump to force a refetch, e.g. after a matching run finishes. */
  reloadKey?: number;
  /** Grade, source and stage filters, applied by the server. */
  filters?: CandidateFilters;
}) {
  const aiMatch = filters?.aiMatch ?? "";
  const sourceType = filters?.sourceType ?? "";
  const stageFilter = filters?.status ?? "";
  const search = filters?.search ?? "";
  const [page, setPage] = React.useState(1);
  // Old Profiles vs New Profiles (spec §4.2). Only meaningful once a job has
  // been renewed; the tabs render regardless so the distinction is discoverable
  // rather than appearing out of nowhere the day a posting is renewed.
  const [profileAge, setProfileAge] = React.useState<ProfileAge | "all">("all");
  // New Candidates (workflow section 32). Somebody who applies the morning
  // after a selection round lands wherever their score puts them, which is
  // usually a page nobody opens again. This is how the team finds out they are
  // there: the count comes back on every page and is never narrowed by the
  // filter, so it still reads correctly while the supplement is filtered out.
  const [arrival, setArrival] = React.useState<"all" | "new" | "considered">(
    "all",
  );
  const [data, setData] = React.useState<RankedCandidatesResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [selected, setSelected] = React.useState<Set<string>>(new Set());
  // The row whose AI Match details are open. Null closes the dialog.
  const [aiMatchRow, setAiMatchRow] = React.useState<RankedCandidate | null>(null);
  const [teamReviewRow, setTeamReviewRow] = React.useState<RankedCandidate | null>(null);
  const [validationRow, setValidationRow] = React.useState<RankedCandidate | null>(null);
  // The one row whose details are open under it.
  const [openLink, setOpenLink] = React.useState<string | null>(null);

  // Changing a filter changes what page 1 even means, so go back. Done while
  // rendering, so the old page number is never asked of the new filter.
  const question = [profileAge, arrival, aiMatch, sourceType, stageFilter, search].join("\n");
  const [asked, setAsked] = React.useState(question);
  if (asked !== question) {
    setAsked(question);
    setPage(1);
  }

  // A slow answer for a filter or page already left must not overwrite the current one.
  const latest = React.useRef(0);
  const load = React.useCallback(async () => {
    const ticket = ++latest.current;
    setLoading(true);
    setLoadError(null);
    try {
      const query = new URLSearchParams({ page: String(page) });
      if (profileAge !== "all") query.set("profile_age", profileAge);
      if (arrival !== "all") query.set("arrival", arrival);
      if (aiMatch) query.set("ai_match", aiMatch);
      if (sourceType) query.set("source_type", sourceType);
      if (stageFilter) query.set("status", stageFilter);
      if (search) query.set("search", search);
      const res = await apiGet<RankedCandidatesResponse>(
        `/jobs/${jobId}/candidates?${query.toString()}`
      );
      if (ticket === latest.current) setData(res);
    } catch (e) {
      if (ticket !== latest.current) return;
      setLoadError(
        e instanceof Error ? e.message : "The request did not complete."
      );
      setData(null);
    } finally {
      if (ticket === latest.current) setLoading(false);
    }
  }, [jobId, page, profileAge, arrival, aiMatch, sourceType, stageFilter, search]);

  // Re-read after a write, with the filters of NOW rather than of the click.
  const [writes, reload] = React.useReducer((count: number) => count + 1, 0);
  React.useEffect(() => {
    void load();
  }, [load, reloadKey, writes]);

  // Selection is per-page on purpose: "select all" across pages you have not
  // read would let a recruiter email people they never looked at.
  React.useEffect(
    () => setSelected(new Set()),
    [jobId, page, profileAge, arrival, aiMatch, sourceType, stageFilter, search, reloadKey],
  );

  const rows = data?.results ?? [];
  const newCandidateCount = data?.new_candidate_count ?? 0;
  const toggle = (linkId: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(linkId)) next.delete(linkId);
      else next.add(linkId);
      return next;
    });

  const allOnPageSelected = rows.length > 0 && rows.every((r) => selected.has(r.link_id));
  const selectable = Boolean(onEmail || onSelectionChange);
  const columns = columnsFor({ selectable, decides: Boolean(canMoveTo) });
  const tableWidth = columns
    .map(({ width }) => (typeof width === "number" ? `${width}px` : width))
    .join(" + ");
  const narrow = useIsNarrow();
  const box = React.useRef<HTMLDivElement>(null);
  const showTable = !narrow && (rows.length > 0 || loading);
  const { more, measure } = useSideways(box, showTable);
  const scrollBy = (direction: 1 | -1) =>
    box.current?.scrollBy({ left: direction * box.current.clientWidth * 0.6, behavior: "smooth" });
  const selectedRows = rows.filter((r) => selected.has(r.link_id));

  /**
   * Open a candidate's detail view, recording the review if it is an Old
   * Profile (spec §3.2).
   *
   * The record is fire-and-forget on purpose: it costs nothing, it is
   * idempotent per (profile, reviewer) server-side, and a recruiter must never
   * be blocked from reading a candidate because that write was slow or failed.
   */
  const openCandidateDetail = React.useCallback(
    (row: RankedCandidate) => {
      setAiMatchRow(row);
      if (row.profile_age !== "old" || row.review_charged) return;
      void apiPost<ReviewProfileResponse>(
        `/jobs/${jobId}/candidates/${row.link_id}/review`
      )
        .then(reload)
        .catch(() => {
          /* Reading is never gated on the record. See above. */
        });
    },
    [jobId]
  );

  // Report the selection upward so the job page can act on it (assessment
  // invitations). Keyed on the id set rather than the row objects, which are
  // new on every fetch and would loop.
  const selectedKey = selectedRows.map((r) => r.link_id).join(",");
  React.useEffect(() => {
    onSelectionChange?.(selectedRows);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedKey]);

  const handlers: RowHandlers = {
    canOpenResume,
    onOpenReport,
    canDownloadReport,
    menu: [
      { label: "Questions and answers", icon: MessagesSquare, open: onOpenTranscript },
      { label: "Candidate evidence", icon: FileSearch, open: onOpenEvidence },
      // The application form's questionnaire (spec 29), not the assessment's.
      { label: "Validation answers", icon: ClipboardList, open: setValidationRow },
      { label: "Messages", icon: Mail, open: onOpenMessages },
      { label: "Background check", icon: ScanSearch, open: onOpenBackgroundCheck },
      { label: "Team review", icon: MessageSquareText, open: canReview ? setTeamReviewRow : undefined },
      { label: "Conversation notes", icon: NotebookText, open: onOpenNotes },
      { label: "Stage", icon: ShieldCheck, open: onOpenStage },
      { label: "Share", icon: Share2, open: onShare },
    ].flatMap(({ open, ...item }) => (open ? [{ ...item, open }] : [])),
  };
  const filtered = Boolean(
    aiMatch || sourceType || stageFilter || search || profileAge !== "all" || arrival !== "all",
  );

  const selectBox = (row: RankedCandidate) => (
    <input
      type="checkbox"
      aria-label={`Select ${row.full_name}`}
      className="block h-4 w-4 accent-foreground max-lg:h-5 max-lg:w-5"
      checked={selected.has(row.link_id)}
      onChange={() => toggle(row.link_id)}
    />
  );
  const detailsButton = (row: RankedCandidate, className: string, words?: boolean) => {
    const open = openLink === row.link_id;
    return (
      <Button
        variant="ghost"
        size="sm"
        className={className}
        aria-expanded={open}
        aria-label={`${open ? "Hide" : "Show"} details for ${row.full_name}`}
        onClick={() => setOpenLink(open ? null : row.link_id)}
      >
        <ChevronDown
          aria-hidden="true"
          className={cn("transition-transform motion-reduce:transition-none", !open && "-rotate-90")}
        />
        {words ? (open ? "Hide details" : "Show details") : null}
      </Button>
    );
  };
  const decision = (row: RankedCandidate) =>
    canMoveTo ? (
      <div data-decision className="flex flex-wrap items-center gap-1.5 whitespace-nowrap lg:gap-1 lg:[&>button]:h-8 lg:[&>button]:px-2">
        <StatusActions
          linkId={row.link_id}
          status={row.status}
          allowed={row.allowed_transitions ?? []}
          options={row.allowed_transition_options ?? []}
          candidateName={row.full_name}
          canMoveTo={canMoveTo}
          onChanged={reload}
        />
      </div>
    ) : null;

  return (
    <section aria-label="Candidate ranking">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm">
          {data && data.total > 0 ? (
            <>
              Showing {data.range_start}–{data.range_end} of {data.total} candidate
              {data.total === 1 ? "" : "s"}
            </>
          ) : loading ? (
            // The table below is already in skeleton rows.
            <span role="status" className="sr-only">Loading candidates</span>
          ) : loadError ? (
            "Candidates could not be loaded."
          ) : (
            "No candidates to show."
          )}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {/* New Candidates (workflow section 32). Rendered only once there
              ARE some, so the control appearing is itself the notification:
              before the first assessment round the whole pool is one list and
              a permanently-empty tab would be furniture. */}
          {newCandidateCount > 0 || arrival !== "all" ? (
            <Choices
              label="Filter by whether the candidate has been considered"
              value={arrival}
              onChange={setArrival}
              options={[
                ["all", "Everyone"],
                ["new", `New candidates (${newCandidateCount})`],
                ["considered", "Already considered"],
              ]}
            />
          ) : null}
          {/* Old Profiles / New Profiles. Filtering only: an Old Profile is
              ranked, opened and assessed exactly like a new one, so this
              narrows the view and never restricts what can be done with a row. */}
          <Choices
            label="Filter by when the candidate applied"
            value={profileAge}
            onChange={setProfileAge}
            options={[
              ["all", "All"],
              ["new", "New Profiles"],
              ["old", "Old Profiles"],
            ]}
          />
          {onEmail && selectedRows.length > 0 ? (
            <Button size="sm" className="gap-1.5" onClick={() => onEmail(selectedRows)}>
              <Mail className="h-4 w-4" />
              Email {selectedRows.length} selected
            </Button>
          ) : null}
          {showTable && (more.left || more.right) ? (
            <div role="group" aria-label="Scroll the table sideways" className="flex items-center gap-1">
              <span className="text-xs font-medium">More columns</span>
              <Button
                variant="outline"
                size="sm"
                className="h-8 w-8 px-0"
                aria-label="Show earlier columns"
                disabled={!more.left}
                onClick={() => scrollBy(-1)}
              >
                <ChevronLeft aria-hidden="true" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="h-8 w-8 px-0"
                aria-label="Show later columns"
                disabled={!more.right}
                onClick={() => scrollBy(1)}
              >
                <ChevronRight aria-hidden="true" />
              </Button>
            </div>
          ) : null}
        </div>
      </div>
      {profileAge === "old" ? (
        <p className="mb-3 text-sm">
          These people applied before this job was renewed. Their profiles stay
          yours to read, and opening one uses no reports.
        </p>
      ) : null}

      <TooltipProvider delayDuration={200}>
        {showTable ? (
          <div className="relative overflow-hidden rounded-xl border border-border bg-surface">
            {/* `relative` keeps the screen reader words inside the box: they
                are absolutely placed, and would otherwise stretch the page. */}
            <div
              ref={box}
              role="region"
              aria-label="Candidate table"
              tabIndex={0}
              onScroll={measure}
              // Keyboard focus never lands underneath the pinned columns.
              style={{ scrollPaddingLeft: CANDIDATE_WIDTH + (selectable ? SELECT_WIDTH : 0) }}
              className="relative scroll-pt-12 max-h-[75vh] overflow-auto rounded-xl [container-type:inline-size] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            >
              <table
                aria-label="Candidate ranking"
                style={{ width: `max(100%, ${tableWidth})` }}
                className={cn(
                  FIRST_WIDTHS,
                  "table-fixed border-separate border-spacing-0 text-table [font-variant-numeric:tabular-nums]",
                )}
              >
                <colgroup>
                  {columns.map((column, index) => (
                    <col
                      key={column.key}
                      style={index === columns.length - 1 ? undefined : { width: column.width }}
                    />
                  ))}
                </colgroup>
                <thead className="sticky top-0 z-20">
                  <tr>
                    {columns.map((column) =>
                      column.key === "select" ? (
                        <th key={column.key} scope="col" data-sticky className={cn(HEAD, PINNED, "left-0")}>
                          <input
                            type="checkbox"
                            aria-label="Select all candidates on this page"
                            className="block h-4 w-4 accent-foreground"
                            checked={allOnPageSelected}
                            onChange={() =>
                              setSelected(
                                allOnPageSelected ? new Set() : new Set(rows.map((r) => r.link_id)),
                              )
                            }
                          />
                        </th>
                      ) : (
                        <th
                          key={column.key}
                          scope="col"
                          data-sticky={column.key === "candidate" ? true : undefined}
                          className={cn(HEAD, column.key === "candidate" && [PINNED, PINNED_EDGE])}
                          style={column.key === "candidate" ? { left: selectable ? SELECT_WIDTH : 0 } : undefined}
                        >
                          {column.label}
                        </th>
                      ),
                    )}
                  </tr>
                </thead>
                <tbody>
                  {rows.length === 0
                    ? // Skeleton rows, not a spinner: the table's height stays
                      // put while the page loads, so nothing below it jumps.
                      Array.from({ length: 6 }, (_, index) => (
                        <tr key={`skeleton-${index}`} aria-hidden="true">
                          {columns.map((column) => (
                            <td key={column.key} className={CELL}>
                              <Skeleton className="h-4 w-full rounded" />
                            </td>
                          ))}
                        </tr>
                      ))
                    : rows.map((row) => (
                        <React.Fragment key={row.link_id}>
                          <tr
                            data-row
                            data-state={selected.has(row.link_id) ? "selected" : undefined}
                            className="group"
                          >
                            {selectable ? (
                              <td data-sticky className={cn(CELL, PINNED, "left-0")}>
                                {selectBox(row)}
                              </td>
                            ) : null}
                            <td
                              data-sticky
                              className={cn(CELL, PINNED, PINNED_EDGE)}
                              style={{ left: selectable ? SELECT_WIDTH : 0 }}
                            >
                              <div className="flex min-w-0 items-center gap-1">
                                {detailsButton(row, "-ml-1.5 h-8 w-7 shrink-0 px-0")}
                                <CandidateName row={row} />
                              </div>
                            </td>
                            <td className={CELL}>
                              <AiMatchCell row={row} onOpen={openCandidateDetail} />
                            </td>
                            <td className={CELL}>
                              <RowActions row={row} handlers={handlers} />
                            </td>
                            <td className={CELL}>
                              <StageBadge status={row.status} short />
                            </td>
                            {canMoveTo ? <td className={CELL}>{decision(row)}</td> : null}
                            <td className={CELL}>
                              <SkillLine row={row} group="must_have" />
                            </td>
                            <td className={CELL}>
                              <SkillLine row={row} group="nice_to_have" />
                            </td>
                            {/* Derived words from the server. "Not stated" is
                                a real state, never hidden. */}
                            <td className={CELL}>
                              <Word>{row.ctc_match_label ?? "Not stated"}</Word>
                            </td>
                            <td className={CELL}>
                              <Word>{row.notice_period_label ?? "Not stated"}</Word>
                            </td>
                            <td className={CELL}>
                              <Word>{row.education_match_label ?? "Not stated"}</Word>
                            </td>
                            <td className={CELL}>
                              <Word>{row.bgv_status_label ?? "Not Started"}</Word>
                            </td>
                            <td className={CELL}>
                              <ProcurementBadge type={row.source_type} label={row.source_type_label} />
                              {row.applicant_label ? <Word>{row.applicant_label}</Word> : null}
                            </td>
                          </tr>
                          {openLink === row.link_id ? (
                            <tr data-details>
                              <td colSpan={columns.length} className="border-b border-border bg-secondary p-0">
                                {/* As wide as the visible box and pinned to
                                    it, so nothing here needs scrolling. */}
                                <div className="sticky left-0 w-[100cqw] px-5 py-4">
                                  <CandidateDetails row={row} handlers={handlers} />
                                </div>
                              </td>
                            </tr>
                          ) : null}
                        </React.Fragment>
                      ))}
                </tbody>
              </table>
            </div>
            {more.right ? (
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-y-0 right-0 z-30 w-6 bg-gradient-to-l from-surface to-transparent"
              />
            ) : null}
          </div>
        ) : rows.length > 0 ? (
          <ul aria-label="Candidates" className="space-y-3">
            {rows.map((row) => (
              <li
                key={row.link_id}
                data-card
                className={cn(
                  "space-y-3 rounded-xl border border-border p-4",
                  selected.has(row.link_id) ? "bg-brand-100" : "bg-surface",
                )}
              >
                <div className="flex items-start gap-3">
                  {selectable ? <span className="pt-1">{selectBox(row)}</span> : null}
                  <CandidateName row={row} />
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <AiMatchCell row={row} onOpen={openCandidateDetail} />
                  <StageBadge status={row.status} short />
                </div>
                <RowActions row={row} handlers={handlers}>
                  {detailsButton(row, "h-11 w-full", true)}
                </RowActions>
                {decision(row)}
                {openLink === row.link_id ? <CandidateDetails row={row} handlers={handlers} /> : null}
              </li>
            ))}
          </ul>
        ) : loading ? (
          <div aria-hidden="true" className="space-y-3">
            {[0, 1, 2].map((index) => (
              <Skeleton key={index} className="h-56 w-full rounded-xl" />
            ))}
          </div>
        ) : loadError ? (
          <ErrorState
            title="Could not load candidates"
            description={loadError}
            action={
              <Button variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={Users}
            title={filtered ? "No candidates match these filters" : "No candidates yet"}
            description={
              filtered
                ? "Clear a filter to see more of this job's candidates."
                : "Applications appear here as they arrive."
            }
          />
        )}
      </TooltipProvider>

      {/* The AI Match evidence and provenance, from a row's Details button. */}
      <AiMatchDialog
        row={aiMatchRow}
        open={aiMatchRow !== null}
        onOpenChange={(next) => {
          if (!next) setAiMatchRow(null);
        }}
      />
      <CandidateTeamReviewModal
        linkId={teamReviewRow?.link_id ?? null}
        candidateName={teamReviewRow?.full_name ?? "Candidate"}
        open={teamReviewRow !== null}
        onOpenChange={(next) => {
          if (!next) setTeamReviewRow(null);
        }}
      />
      <ValidationAnswersModal
        row={validationRow}
        open={validationRow !== null}
        onOpenChange={(next) => {
          if (!next) setValidationRow(null);
        }}
      />

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <BandLegend />
        {data && data.total_pages > 1 ? (
          <nav className="flex items-center gap-2" aria-label="Candidate pages">
            <Button
              variant="outline"
              size="sm"
              className="gap-1"
              disabled={!data.has_previous || loading}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-4 w-4" /> Previous
            </Button>
            <span className="text-sm">
              Page {data.page} of {data.total_pages}
            </span>
            <Button
              variant="outline"
              size="sm"
              className="gap-1"
              disabled={!data.has_next || loading}
              onClick={() => setPage((p) => p + 1)}
            >
              Next <ChevronRight className="h-4 w-4" />
            </Button>
          </nav>
        ) : null}
      </div>
    </section>
  );
}
