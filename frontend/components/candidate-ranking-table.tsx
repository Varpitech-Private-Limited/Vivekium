"use client";

// The candidate table. Lives on the Candidates page (owner, 2026-12-21), for
// the job chosen in that page's selector.
//
// Columns (owner walkthrough, 2026-12-21):
//   [tick] | Candidate (name, reference, source) | AI Match | CTC Match |
//   Notice Period | Education | BGV Status | Status | Resume |
//   Reports (V-HINT Analysis, Q&A, Validation, Candidate Evidence) |
//   Actions (Review, Integrity review, Decision)
//
// Fixed widths from one list (`COLUMN_WIDTHS`), so headers sit over their
// cells; text wraps inside a cell instead of widening the table; the header
// is sticky inside the table's own scroll box; below `md` each row stacks
// into a card whose cells name their column. Source sits under the name
// because "who is this and where did they come from" is one question. The
// server's ordering sentence is no longer shown above the table (owner: the
// line read as noise); the order itself is unchanged.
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
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  FileSearch,
  FileText,
  Mail,
  MessageSquareText,
  MessagesSquare,
  Share2,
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
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/page-primitives";
import { BandLegend, RatingLabel } from "@/components/rating-label";
import { AiMatchDialog } from "@/components/ai-match-dialog";
import { EvidenceTags } from "@/components/evidence-tags";
import { ProcurementBadge } from "@/components/procurement-badge";
import { StageBadge, StatusActions } from "@/components/pipeline-status";
import { resumeTabUrl } from "@/components/resume-viewer";
import {
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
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

/**
 * The column widths, ONE list read by the `<colgroup>` and nothing else, so
 * every header sits over its cells. `table-fixed` makes the browser honour
 * them; text wraps inside a cell instead of widening the table.
 */
const COLUMN_WIDTHS = {
  select: "w-10",
  candidate: "w-[15%]",
  ai_match: "w-[16%]",
  ctc: "w-[8%]",
  notice: "w-[8%]",
  education: "w-[8%]",
  bgv: "w-[8%]",
  status: "w-[9%]",
  resume: "w-[8%]",
  reports: "w-[11%]",
  actions: "w-[10%]",
} as const;

/** At narrow widths a row becomes a card: every cell is a block that names
 *  its own column, so no field is dropped and nothing scrolls sideways. */
/** A row action: wraps its label rather than widening the column. */
const ROW_ACTION = "h-auto min-h-8 justify-start gap-1 whitespace-normal py-1 text-left";

const STACKED_CELL =
  "max-md:flex max-md:gap-3 max-md:px-0 max-md:py-1.5 max-md:before:w-32 max-md:before:shrink-0 max-md:before:font-semibold max-md:before:content-[attr(data-label)]";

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

/**
 * Column 6, Resume Link: a direct tap that opens the resume in a NEW TAB.
 *
 * An anchor rather than a button with an onClick, and that is the change
 * rather than an implementation detail of it. This used to set state and open
 * an in-app dialog, and the brief asks for a tab: a recruiter reading a
 * resume wants it beside the table, not on top of it, and a real link is what
 * gives them middle-click, "open in new window" and a back button.
 *
 * `rel="noopener"` because a tab opened with target="_blank" can otherwise
 * reach back through `window.opener`. The href is the authorized proxy route
 * (see `resumeTabUrl`), never a storage URL: the payload no longer carries
 * one, and `has_resume` is the flag that decides whether there is anything to
 * open.
 */
function ResumeLinkCell({ row }: { row: RankedCandidate }) {
  const href = row.has_resume
    ? resumeTabUrl({
        profileId: row.profile_id,
        resumeFileName: row.resume_filename,
        resumeMimeType: row.resume_mime_type,
      })
    : null;
  if (!href) {
    return (
      <Button variant="outline" size="sm" disabled title="No resume on file">
        None
      </Button>
    );
  }
  return (
    <Button asChild variant="outline" size="sm">
      <a href={href} target="_blank" rel="noopener" title="View resume">
        View Resume
      </a>
    </Button>
  );
}

/**
 * Column 2, AI Match. Everything in it is the server's: the grade word (or
 * the status word when there is no grade), the tags it flagged `shown_in_row`,
 * and whether the check is out of date. The cell adds no word of its own
 * beyond two fixed prompts ("Out of date", "More in Details"), and neither is
 * a number: the count of hidden tags is deliberately NOT shown, because "+3"
 * beside a grade reads as a score.
 */
function AiMatchCell({
  row,
  onOpen,
}: {
  row: RankedCandidate;
  onOpen: (row: RankedCandidate) => void;
}) {
  const rowTags = row.evidence_tags.filter((tag) => tag.shown_in_row);
  const hasMore = rowTags.length < row.evidence_tags.length;
  return (
    <div className="flex flex-col items-start gap-1.5" data-testid="ai-match-cell">
      {row.ai_match_label ? (
        <RatingLabel label={row.ai_match_label} />
      ) : row.ai_match_status_word ? (
        <span className="text-xs font-medium">{row.ai_match_status_word}</span>
      ) : null}
      {row.ai_match_stale ? (
        <span className="text-xs" title="Run AI Matching to refresh this check">
          Out of date
        </span>
      ) : null}
      <EvidenceTags tags={rowTags} />
      {hasMore ? <span className="text-xs">More in Details</span> : null}
      <Button
        variant="outline"
        size="sm"
        className="gap-1.5"
        aria-label={`AI Match details for ${row.full_name}`}
        onClick={() => onOpen(row)}
      >
        <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
        Details
      </Button>
    </div>
  );
}

export function CandidateRankingTable({
  jobId,
  onOpenReport,
  onOpenTranscript,
  onOpenEvidence,
  onOpenIntegrity,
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
  /** Open the stage and integrity disposition panel. Omit to hide it
   *  (caller lacks integrity_disposition). */
  onOpenIntegrity?: (row: RankedCandidate) => void;
  /** Omit to hide the email action (caller lacks send_outreach). */
  onEmail?: (rows: RankedCandidate[]) => void;
  /** Which stages the caller may move somebody to on this job. Omit to hide
   *  the status actions (caller may move nobody). */
  canMoveTo?: (stage: string) => boolean;
  /** Whether the caller may view candidate profiles on this job. */
  canOpenResume?: boolean;
  /** Share a candidate with a colleague. Omit to hide it. */
  onShare?: (row: RankedCandidate) => void;
  /** Show the Team review column (caller has add_team_review_remark): an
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
  // Keep the empty-state cell spanning the WHOLE table as columns come and go
  // with the caller's capabilities, a hardcoded span leaves a ragged row.
  const selectable = Boolean(onEmail || onSelectionChange);
  const hasActions = canReview || Boolean(canMoveTo || onOpenIntegrity || onShare);
  // Candidate, AI Match, CTC Match, Notice Period, Education, BGV Status,
  // Status, Resume, Reports; then the tick box and the actions when present.
  const columnCount = 9 + (selectable ? 1 : 0) + (hasActions ? 1 : 0);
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
            "No candidates have applied to this job yet."
          )}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {/* New Candidates (workflow section 32). Rendered only once there
              ARE some, so the control appearing is itself the notification:
              before the first assessment round the whole pool is one list and
              a permanently-empty tab would be furniture. */}
          {newCandidateCount > 0 || arrival !== "all" ? (
            <div
              role="group"
              aria-label="Filter by whether the candidate has been considered"
              className="inline-flex rounded-lg border border-border p-0.5"
            >
              {(
                [
                  ["all", "Everyone"],
                  ["new", `New candidates (${newCandidateCount})`],
                  ["considered", "Already considered"],
                ] as const
              ).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={arrival === value}
                  onClick={() => setArrival(value)}
                  className={
                    "rounded-md px-3 py-1.5 text-xs font-medium transition-colors " +
                    (arrival === value
                      ? "bg-brand-100 text-accent-foreground"
                      : "hover:bg-brand-100/60")
                  }
                >
                  {label}
                </button>
              ))}
            </div>
          ) : null}
          {/* Old Profiles / New Profiles. Filtering only: an Old Profile is
              ranked, opened and assessed exactly like a new one, so this
              narrows the view and never restricts what can be done with a row. */}
          <div
            role="group"
            aria-label="Filter by when the candidate applied"
            className="inline-flex rounded-lg border border-border p-0.5"
          >
            {(
              [
                ["all", "All"],
                ["new", "New Profiles"],
                ["old", "Old Profiles"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={profileAge === value}
                onClick={() => setProfileAge(value)}
                className={
                  "rounded-md px-3 py-1.5 text-xs font-medium transition-colors " +
                  (profileAge === value
                    ? "bg-brand-100 text-accent-foreground"
                    : "hover:bg-brand-100/60")
                }
              >
                {label}
              </button>
            ))}
          </div>
          {onEmail && selectedRows.length > 0 ? (
            <Button size="sm" className="gap-1.5" onClick={() => onEmail(selectedRows)}>
              <Mail className="h-4 w-4" />
              Email {selectedRows.length} selected
            </Button>
          ) : null}
        </div>
      </div>
      {profileAge === "old" ? (
        <p className="mb-3 text-sm">
          These people applied before this job was renewed. Their profiles stay
          yours to read, and opening one uses no reports.
        </p>
      ) : null}

      {/* Its own scroll box, so the sticky header pins while a long list
          scrolls. No minimum width: at desktop widths every column fits and
          text wraps inside its cell; below `md` each row stacks into a card. */}
      <div
        role="region"
        aria-label="Candidate table"
        tabIndex={0}
        className="max-h-[75vh] overflow-y-auto rounded-xl border border-border bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <table
          aria-label="Candidate ranking"
          className="w-full table-fixed text-table [font-variant-numeric:tabular-nums] max-md:block"
        >
          <colgroup className="max-md:hidden">
            {selectable ? <col className={COLUMN_WIDTHS.select} /> : null}
            <col className={COLUMN_WIDTHS.candidate} />
            <col className={COLUMN_WIDTHS.ai_match} />
            <col className={COLUMN_WIDTHS.ctc} />
            <col className={COLUMN_WIDTHS.notice} />
            <col className={COLUMN_WIDTHS.education} />
            <col className={COLUMN_WIDTHS.bgv} />
            <col className={COLUMN_WIDTHS.status} />
            <col className={COLUMN_WIDTHS.resume} />
            <col className={COLUMN_WIDTHS.reports} />
            {hasActions ? <col className={COLUMN_WIDTHS.actions} /> : null}
          </colgroup>
          <TableHeader className="bg-secondary max-md:sr-only">
            <TableRow className="hover:bg-transparent">
              {selectable ? (
                <TableHead className="px-3 align-bottom">
                  <input
                    type="checkbox"
                    aria-label="Select all candidates on this page"
                    className="h-4 w-4 accent-foreground"
                    checked={allOnPageSelected}
                    onChange={() =>
                      setSelected(
                        allOnPageSelected
                          ? new Set()
                          : new Set(rows.map((r) => r.link_id))
                      )
                    }
                  />
                </TableHead>
              ) : null}
              {[
                "Candidate",
                "AI Match",
                "CTC Match",
                "Notice Period",
                "Education",
                "BGV Status",
                "Status",
                "Resume",
                "Reports",
                ...(hasActions ? ["Actions"] : []),
              ].map((label) => (
                <TableHead
                  key={label}
                  className="h-auto whitespace-normal break-words px-3 py-3 align-bottom leading-snug"
                >
                  {label}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody className="max-md:block">
            {loading && rows.length === 0 ? (
              // Skeleton rows, not a spinner. The table's height stays put
              // while the page loads, so nothing below it jumps.
              Array.from({ length: 6 }).map((_, index) => (
                <TableRow key={`skeleton-${index}`} aria-hidden="true">
                  {Array.from({ length: columnCount }).map((__, cell) => (
                    <TableCell key={cell} className="py-4">
                      <Skeleton className="h-4 w-full rounded" />
                    </TableCell>
                  ))}
                </TableRow>
              ))
            ) : rows.length === 0 ? (
              <TableRow className="max-md:block">
                {/* Inside the cell, not instead of the table: the column
                    headers name what will arrive. */}
                <TableCell colSpan={columnCount} className="p-0 max-md:block">
                  {loadError ? (
                    <ErrorState
                      title="Could not load candidates"
                      description={loadError}
                      className="rounded-none border-0"
                      action={
                        <Button variant="outline" onClick={() => void load()}>
                          Try again
                        </Button>
                      }
                    />
                  ) : (
                    <EmptyState
                      icon={Users}
                      title={
                        aiMatch || sourceType || stageFilter
                          ? "No candidates match these filters"
                          : "No candidates yet"
                      }
                      description={
                        aiMatch || sourceType || stageFilter
                          ? "Clear a filter to see more of this job's candidates."
                          : "Applications appear here as they arrive."
                      }
                      className="border-0"
                    />
                  )}
                </TableCell>
              </TableRow>
            ) : (
              rows.map((row) => (
                <TableRow
                  key={row.link_id}
                  data-state={selected.has(row.link_id) ? "selected" : undefined}
                  className="align-top max-md:block max-md:px-4 max-md:py-3"
                >
                  {selectable ? (
                    <TableCell className="px-3 pt-4 max-md:block max-md:px-0">
                      <input
                        type="checkbox"
                        aria-label={`Select ${row.full_name}`}
                        className="h-4 w-4 accent-foreground"
                        checked={selected.has(row.link_id)}
                        onChange={() => toggle(row.link_id)}
                      />
                    </TableCell>
                  ) : null}
                  <TableCell
                    data-label="Candidate"
                    className={`break-words px-3 pt-4 align-top font-medium ${STACKED_CELL}`}
                  >
                    <div className="min-w-0">
                      <span className="block">{row.full_name}</span>
                      {/* COMPANY-JOB-CANDIDATE, monospace so codes line up and
                          can be compared by eye. A label, never a permission. */}
                      {row.reference_code ? (
                        <span
                          data-reference-code
                          className="mt-0.5 block select-all break-all type-ref"
                          title="Company, job and candidate reference"
                        >
                          {row.reference_code}
                        </span>
                      ) : null}
                      <span className="mt-1.5 block font-normal">
                        <ProcurementBadge
                          type={row.source_type}
                          label={row.source_type_label}
                        />
                      </span>
                      {/* Somebody AI Matching found in the databank, or a
                          sourced link, has not asked for this job. */}
                      {row.applicant_label ? (
                        <span className="mt-1 block text-xs font-normal">
                          {row.applicant_label}
                        </span>
                      ) : null}
                      {row.archived_at ? (
                        <span className="mt-1 block text-xs font-normal">Archived</span>
                      ) : null}
                      {row.profile_age === "old" ? (
                        <span className="mt-1 block text-xs font-normal">
                          {row.profile_age_label}
                        </span>
                      ) : null}
                      {row.is_new_candidate ? (
                        <span className="mt-1 block text-xs font-medium">
                          New candidate
                        </span>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell
                    data-label="AI Match"
                    className={`break-words px-3 pt-4 align-top ${STACKED_CELL}`}
                  >
                    <AiMatchCell row={row} onOpen={openCandidateDetail} />
                  </TableCell>
                  {/* Derived words from the server. "Not stated" is a real
                      state, never hidden. */}
                  {(
                    [
                      ["CTC Match", row.ctc_match_label ?? "Not stated"],
                      ["Notice Period", row.notice_period_label ?? "Not stated"],
                      ["Education", row.education_match_label ?? "Not stated"],
                      // Detail (which employer, which reply) lives inside the
                      // candidate's profile only, per the brief.
                      ["BGV Status", row.bgv_status_label ?? "Not Started"],
                    ] as const
                  ).map(([label, value]) => (
                    <TableCell
                      key={label}
                      data-label={label}
                      className={`break-words px-3 pt-4 align-top text-xs ${STACKED_CELL}`}
                    >
                      {value}
                    </TableCell>
                  ))}
                  <TableCell
                    data-label="Status"
                    className={`break-words px-3 pt-4 align-top ${STACKED_CELL}`}
                  >
                    <StageBadge status={row.status} short />
                  </TableCell>
                  <TableCell
                    data-label="Resume"
                    className={`px-3 pt-4 align-top ${STACKED_CELL}`}
                  >
                    {canOpenResume ? <ResumeLinkCell row={row} /> : null}
                  </TableCell>
                  <TableCell
                    data-label="Reports"
                    className={`px-3 pt-4 align-top ${STACKED_CELL}`}
                  >
                    {/* The three documents behind a candidate, grouped so the
                        row reads as one set of actions rather than three
                        columns of identical buttons. */}
                    <div className="flex flex-col items-stretch gap-1.5 max-md:flex-row max-md:flex-wrap">
                      {onOpenReport ? <Button
                        variant="outline"
                        size="sm"
                        className={ROW_ACTION}
                        disabled={!row.has_report}
                        title={
                          row.has_report
                            ? "Open the V-HINT Analysis"
                            : "This candidate has not completed their assessment yet"
                        }
                        onClick={() => onOpenReport(row)}
                      >
                        <FileText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        {row.has_report ? "V-HINT Analysis" : "V-HINT pending"}
                      </Button> : null}
                      {/* Not disabled on `has_report`: the transcript exists as
                          soon as the candidate answers anything, which is when
                          a stalled assessment most needs it. */}
                      {onOpenTranscript ? <Button
                        variant="outline"
                        size="sm"
                        className={ROW_ACTION}
                        title="See the questions this candidate was asked and how they answered"
                        onClick={() => onOpenTranscript(row)}
                      >
                        <MessagesSquare className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        Q&amp;A
                      </Button> : null}
                      {/* The application form's questionnaire (spec 29), not
                          the assessment's. Nothing here is rated. */}
                      <Button
                        variant="outline"
                        size="sm"
                        className={ROW_ACTION}
                        title="See the mandatory application questions and this candidate's exact answers"
                        onClick={() => setValidationRow(row)}
                      >
                        <ClipboardList className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        Validation
                      </Button>
                      {onOpenEvidence ? (
                        <Button
                          variant="outline"
                          size="sm"
                          className={ROW_ACTION}
                          title="Open the Candidate Evidence"
                          onClick={() => onOpenEvidence(row)}
                        >
                          <FileSearch className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          Candidate Evidence
                        </Button>
                      ) : null}
                    </div>
                  </TableCell>
                  {hasActions ? (
                    <TableCell
                      data-label="Actions"
                      className={`px-3 pt-4 align-top ${STACKED_CELL}`}
                    >
                      <div className="flex flex-col items-stretch gap-1.5 max-md:flex-row max-md:flex-wrap">
                        {canReview ? (
                          <Button
                            variant="outline"
                            size="sm"
                            className={ROW_ACTION}
                            onClick={() => setTeamReviewRow(row)}
                          >
                            <MessageSquareText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            Review
                          </Button>
                        ) : null}
                        {onOpenIntegrity ? (
                          <Button
                            variant="outline"
                            size="sm"
                            className={ROW_ACTION}
                            onClick={() => onOpenIntegrity(row)}
                          >
                            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            Integrity review
                          </Button>
                        ) : null}
                        {onShare ? (
                          <Button
                            variant="outline"
                            size="sm"
                            className={ROW_ACTION}
                            onClick={() => onShare(row)}
                          >
                            <Share2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            Share
                          </Button>
                        ) : null}
                        {canMoveTo ? (
                          <StatusActions
                            linkId={row.link_id}
                            status={row.status}
                            allowed={row.allowed_transitions ?? []}
                            options={row.allowed_transition_options ?? []}
                            candidateName={row.full_name}
                            canMoveTo={canMoveTo}
                            onChanged={reload}
                          />
                        ) : null}
                      </div>
                    </TableCell>
                  ) : null}
                </TableRow>
              ))
            )}
          </TableBody>
        </table>
      </div>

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
