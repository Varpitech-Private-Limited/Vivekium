"use client";

/**
 * The Candidates page: one list for each job (build document 2026-12-27,
 * section 10).
 *
 *   h1 Candidates, the job selector and Add candidates on one line
 *   The list: Send assessments and Compare candidates above it, the number
 *   under process, seven columns, Previous and Next
 *
 * Resume upload, AI matching and the filters sit behind Add candidates, out
 * of the way, so ten candidates and all seven columns fit a 1366 by 768
 * laptop without scrolling. The browser decides nothing about grades or
 * order: the rows, words and order are the server's.
 */

import * as React from "react";
import Link from "next/link";
import { UserPlus, Users } from "lucide-react";

import { CAP } from "@/lib/permissions";
import { useJobAccess } from "@/lib/use-job-access";
import type { Job, RankedCandidate } from "@/lib/types";
import { EmptyState, ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  CandidateRankingTable,
  type CandidateFilters,
} from "@/components/candidate-ranking-table";
import { MATCHING_BAND_ORDER } from "@/components/rating-label";
import { AssessmentTranscriptModal } from "@/components/assessment-transcript";
import { ShareDialog } from "@/components/access/share-dialog";
import { AiMatchingPanel } from "@/components/ai-matching";
import { DatabankUpload } from "@/components/databank-upload";

import { ConversationNotesDialog } from "./conversation-notes";
import { FollowUpSheet, type FollowUp } from "./follow-up-sheet";
import { JobSelector, SELECT_CLASS, useJobParam, useVisibleJobs } from "./job-selector";
import { ReadyPickProfilePanel, StageSheet } from "./panels";
import type { PanelRow } from "./types";

const SOURCES: Array<[value: string, label: string]> = [
  ["applied", "Applied"],
  ["sourced", "Sourced"],
  ["databank", "Databank"],
];

function FilterSelect({
  label,
  value,
  onChange,
  anyLabel,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  anyLabel: string;
  options: Array<readonly [string, string]>;
}) {
  const id = React.useId();
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <select id={id} className={SELECT_CLASS} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">{anyLabel}</option>
        {options.map(([optionValue, optionLabel]) => (
          <option key={optionValue} value={optionValue}>
            {optionLabel}
          </option>
        ))}
      </select>
    </div>
  );
}

/** Add candidates: resume upload, AI matching and the filters, in one place. */
function AddCandidatesSheet({
  job,
  open,
  onOpenChange,
  canUpload,
  canMatch,
  canFilterGrades,
  filters,
  onFilters,
  onChanged,
}: {
  job: Job;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  canUpload: boolean;
  canMatch: boolean;
  canFilterGrades: boolean;
  filters: CandidateFilters;
  onFilters: (filters: CandidateFilters) => void;
  onChanged: () => void;
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>Add candidates</SheetTitle>
          <SheetDescription>{job.title}</SheetDescription>
        </SheetHeader>
        <div className="mt-6 space-y-6">
          {!canUpload ? null : job.ratified_at ? (
            <DatabankUpload jobId={job.id} onUploaded={onChanged} />
          ) : (
            <p className="text-sm">
              Publish this job first. Resumes can be uploaded only after the job is published.{" "}
              <Link href={`/org/jobs/${job.id}`} className="font-semibold underline underline-offset-4">
                Open job details
              </Link>
            </p>
          )}
          {canMatch ? <AiMatchingPanel jobId={job.id} canRun onChanged={onChanged} /> : null}
          <section aria-label="Filters" className="space-y-3">
            <h2 className="text-sm font-semibold">Filters</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {canFilterGrades ? (
                <FilterSelect
                  label="AI Match"
                  anyLabel="Any grade"
                  value={filters.aiMatch ?? ""}
                  onChange={(aiMatch) => onFilters({ ...filters, aiMatch })}
                  options={MATCHING_BAND_ORDER.map((word) => [word, word] as const)}
                />
              ) : null}
              <FilterSelect
                label="Source"
                anyLabel="Any source"
                value={filters.sourceType ?? ""}
                onChange={(sourceType) => onFilters({ ...filters, sourceType })}
                options={SOURCES}
              />
            </div>
          </section>
        </div>
      </SheetContent>
    </Sheet>
  );
}

export function CandidateDashboard() {
  const { jobs, loading: jobsLoading, error: jobsError, reload: reloadJobs } = useVisibleJobs();
  const [jobParam, setJobParam, search, clearSearch] = useJobParam();
  // The URL's job when it is one the caller can see, otherwise the newest
  // job. An unknown id is said out loud below rather than silently swapped.
  const job = jobs.find((item) => item.id === jobParam) ?? (jobParam ? null : jobs[0] ?? null);
  const access = useJobAccess(job?.id ?? "");
  const { can } = access;
  const unknownJob = (Boolean(jobParam) && !jobsLoading && !job) || access.missing;
  const canReadReports = can(CAP.viewCandidateReports);
  // Shortlisting, holding and Not shortlisted decide on a profile; the moves
  // after them are the pipeline's.
  const canMoveTo = (stage: string) =>
    can(["shortlisted", "hold", "rejected"].includes(stage) ? CAP.decideProfile : CAP.updatePipelineStatus);
  const shareable = [
    can(CAP.shareProfiles) && can(CAP.viewReviewScreen) ? ("profile" as const) : null,
    can(CAP.shareReports) && canReadReports ? ("report" as const) : null,
  ].filter((item) => item !== null);

  const [filters, setFilters] = React.useState<CandidateFilters>({});
  const [adding, setAdding] = React.useState(false);
  const [reloadKey, setReloadKey] = React.useState(0);
  const reload = React.useCallback(() => setReloadKey((key) => key + 1), []);
  const [transcriptRow, setTranscriptRow] = React.useState<RankedCandidate | null>(null);
  const [evidenceRow, setEvidenceRow] = React.useState<PanelRow | null>(null);
  const [notesRow, setNotesRow] = React.useState<RankedCandidate | null>(null);
  const [stageRow, setStageRow] = React.useState<PanelRow | null>(null);
  const [followUp, setFollowUp] = React.useState<FollowUp | null>(null);
  const [shareRow, setShareRow] = React.useState<RankedCandidate | null>(null);
  const canDisposition = can(CAP.integrityDisposition);

  // A new job starts unfiltered.
  const jobId = job?.id ?? "";
  React.useEffect(() => {
    setFilters({});
  }, [jobId]);

  const panelRow = (row: RankedCandidate): PanelRow => ({
    job_id: jobId,
    link_id: row.link_id,
    candidate_id: row.candidate_id,
    full_name: row.full_name,
    system_id: row.reference_code ?? "",
    progress_state: row.progress_state,
  });
  const filtered = Boolean(filters.aiMatch || filters.sourceType);

  return (
    <div className="space-y-3">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-border pb-2">
        <div className="flex min-w-0 flex-wrap items-center gap-x-6 gap-y-2">
          <h1 className="type-page-title">Candidates</h1>
          {!jobsLoading && jobs.length > 0 ? (
            <JobSelector jobs={jobs} value={job?.id ?? ""} onChange={setJobParam} className="w-[min(28rem,100%)]" quietLabel />
          ) : null}
        </div>
        {job && !unknownJob ? (
          <div className="flex flex-wrap items-center gap-3">
            <Link
              href={`/org/jobs/${job.id}`}
              className="text-sm font-semibold underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              Open job details
            </Link>
            <Button variant="outline" onClick={() => setAdding(true)}>
              <UserPlus aria-hidden="true" />
              Add candidates{filtered ? " (filtered)" : ""}
            </Button>
          </div>
        ) : null}
      </header>

      {jobsLoading ? (
        <LoadingRows rows={3} label="Loading your jobs" />
      ) : jobsError ? (
        <ErrorState
          title="Your jobs could not be loaded"
          description={jobsError}
          action={
            <Button variant="outline" onClick={reloadJobs}>
              Try again
            </Button>
          }
        />
      ) : jobs.length === 0 ? (
        <EmptyState icon={Users} title="No jobs yet" description="Jobs appear here when you are added to the team." />
      ) : unknownJob ? (
        <ErrorState
          title="This job is not available"
          description="It may have been removed, or you are not on its team. Choose another job above."
        />
      ) : job ? (
        <>
          {access.error ? (
            <InlineError
              action={
                <Button size="sm" variant="outline" onClick={access.reload}>
                  Try again
                </Button>
              }
            >
              What you may do on this job could not be checked, so some controls may be missing. {access.error}
            </InlineError>
          ) : null}
          {search && can(CAP.viewReviewScreen) ? (
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <p>Only candidates whose name contains &quot;{search}&quot; are shown.</p>
              <Button size="sm" variant="outline" className="h-8" onClick={clearSearch}>
                Show all candidates
              </Button>
            </div>
          ) : null}
          {access.access && !can(CAP.viewReviewScreen) ? (
            <EmptyState
              icon={Users}
              title="Your role on this job does not include candidate profiles"
              description="Ask the Company Owner or the HR Head if you need to read them."
            />
          ) : (
            // Keyed: one job's rows, page and ticks never show under another.
            <CandidateRankingTable
              key={job.id}
              jobId={job.id}
              reloadKey={reloadKey}
              filters={{ ...filters, search }}
              canOpenReport={canReadReports}
              onOpenTranscript={can(CAP.viewDetailedAnalysis) ? setTranscriptRow : undefined}
              onOpenEvidence={canReadReports ? (row) => setEvidenceRow(panelRow(row)) : undefined}
              onOpenConversationNotes={canReadReports ? setNotesRow : undefined}
              onOpenMessages={can(CAP.viewCandidateCommunication) ? (row) => setFollowUp({ row, tab: "messages" }) : undefined}
              onOpenBackgroundCheck={can(CAP.viewBgv) ? (row) => setFollowUp({ row, tab: "verification" }) : undefined}
              onShare={shareable.length ? setShareRow : undefined}
              canReview={can(CAP.addTeamReviewRemark)}
              canSend={can(CAP.sendOutreach)}
              canCompare={canReadReports}
              canMoveTo={can(CAP.decideProfile) || can(CAP.updatePipelineStatus) ? canMoveTo : undefined}
              canOpenResume={can(CAP.viewReviewScreen)}
            />
          )}
          <AddCandidatesSheet
            job={job}
            open={adding}
            onOpenChange={setAdding}
            canUpload={can(CAP.uploadResumes)}
            canMatch={can(CAP.triggerMatching)}
            canFilterGrades={can(CAP.viewCandidateRatings)}
            filters={filters}
            onFilters={setFilters}
            onChanged={reload}
          />
        </>
      ) : null}

      {shareRow ? (
        <ShareDialog
          jobId={jobId}
          linkId={shareRow.link_id}
          candidateName={shareRow.full_name}
          items={shareable}
          onClose={() => setShareRow(null)}
        />
      ) : null}
      <FollowUpSheet followUp={followUp} can={can} onClose={() => setFollowUp(null)} />
      <AssessmentTranscriptModal
        open={transcriptRow !== null}
        onOpenChange={(open) => !open && setTranscriptRow(null)}
        linkId={transcriptRow?.link_id ?? null}
        candidateName={transcriptRow?.full_name ?? ""}
        jobTitle={job?.title}
      />
      <ReadyPickProfilePanel
        row={evidenceRow}
        can={can}
        open={evidenceRow !== null}
        onOpenChange={(open) => !open && setEvidenceRow(null)}
      />
      <ConversationNotesDialog
        linkId={notesRow?.link_id ?? null}
        candidateName={notesRow?.full_name ?? ""}
        onClose={() => setNotesRow(null)}
        onRecordDecision={
          canDisposition && notesRow
            ? () => {
                setStageRow(panelRow(notesRow));
                setNotesRow(null);
              }
            : undefined
        }
      />
      <StageSheet
        row={stageRow}
        open={stageRow !== null}
        onOpenChange={(open) => !open && setStageRow(null)}
        onMoved={reload}
        canDisposition={canDisposition}
      />
    </div>
  );
}
