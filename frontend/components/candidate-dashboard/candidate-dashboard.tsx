"use client";

/**
 * The Candidates page: the ONE candidate dashboard (owner, 2026-12-21).
 *
 * Everything the job page's Candidates tab used to hold, for the job chosen in
 * the selector at the top. Read top to bottom it is the order a recruiter works
 * in: which job, where that job stands, add or match candidates, narrow the
 * list, act on the ticked rows, read the table.
 *
 *   h1 Candidates
 *   Job selector (?job=<id>, linkable)
 *   Job summary strip and pipeline counts
 *   Toolbar: Upload Candidate Data Bank, Run AI matching
 *   Filters: AI Match grade, source, status
 *   Selection bar: Send assessment invitations, directly above the table
 *   Table (cards on a narrow screen), then pagination
 *
 * The browser decides nothing about grades or order: the table's rows, words
 * and order are the server's, and each filter narrows the server's query.
 */

import * as React from "react";
import Link from "next/link";
import { Users } from "lucide-react";

import { apiGet } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import { useJobAccess } from "@/lib/use-job-access";
import {
  PIPELINE_SHORT_LABELS,
  PIPELINE_STATUSES,
  type CompanyProfile,
  type Job,
  type RankedCandidate,
} from "@/lib/types";
import { PageHeader } from "@/components/app-shell";
import { EmptyState, ErrorState, InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import {
  CandidateRankingTable,
  type CandidateFilters,
} from "@/components/candidate-ranking-table";
import { PipelineFunnel } from "@/components/pipeline-status";
import { MATCHING_BAND_ORDER } from "@/components/rating-label";
import { PPIReportModal } from "@/components/ppi-report-modal";
import { AssessmentTranscriptModal } from "@/components/assessment-transcript";
import { ShareDialog } from "@/components/access/share-dialog";
import { ConversationNotesSheet } from "@/components/proctoring/conversation-notes-sheet";
import { EmailCompositionModal } from "@/components/email-composition-modal";

import { CandidateToolbar, InvitationBar } from "./candidate-actions";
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
      <select
        id={id}
        className={SELECT_CLASS}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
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

/** The chosen job in one line: what it is and where to edit it. */
function JobSummary({ job }: { job: Job }) {
  const band =
    job.experience_min_years != null && job.experience_max_years != null
      ? `${job.experience_min_years} to ${job.experience_max_years} years`
      : null;
  return (
    <section
      aria-label="Selected job"
      className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2 rounded-2xl border border-border bg-surface px-5 py-3"
    >
      <div className="flex min-w-0 flex-wrap items-baseline gap-x-4 gap-y-1">
        <h2 className="text-subheading font-semibold">{job.title}</h2>
        <p className="text-sm">
          {[job.department, band, job.requirement_period].filter(Boolean).join(", ")}
        </p>
      </div>
      <Link
        href={`/org/jobs/${job.id}`}
        className="text-sm font-semibold underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        Open job details
      </Link>
    </section>
  );
}

export function CandidateDashboard() {
  const { jobs, loading: jobsLoading, error: jobsError } = useVisibleJobs();
  const [jobParam, setJobParam] = useJobParam();
  // The URL's job when it is one the caller can see, otherwise the newest
  // job. Falling back silently to another job would show the wrong people
  // under a linked title, so an unknown id is said out loud below instead.
  const job = jobs.find((item) => item.id === jobParam) ?? (jobParam ? null : jobs[0] ?? null);
  const access = useJobAccess(job?.id ?? "");
  const { can } = access;
  const unknownJob = (Boolean(jobParam) && !jobsLoading && !job) || access.missing;
  const canReadReports = can(CAP.viewCandidateReports);
  // Shortlisting, holding and rejecting decide on a profile; every other move is the pipeline's.
  const canMoveTo = (stage: string) =>
    can(
      ["shortlisted", "hold", "rejected"].includes(stage)
        ? CAP.decideProfile
        : CAP.updatePipelineStatus
    );
  const shareable = [
    can(CAP.shareProfiles) && can(CAP.viewReviewScreen) ? ("profile" as const) : null,
    can(CAP.shareReports) && canReadReports ? ("report" as const) : null,
  ].filter((item) => item !== null);

  const [filters, setFilters] = React.useState<CandidateFilters>({});
  const [reloadKey, setReloadKey] = React.useState(0);
  const reload = React.useCallback(() => setReloadKey((key) => key + 1), []);
  const [selectedRows, setSelectedRows] = React.useState<RankedCandidate[]>([]);
  const [reportRow, setReportRow] = React.useState<RankedCandidate | null>(null);
  const [transcriptRow, setTranscriptRow] = React.useState<RankedCandidate | null>(null);
  const [emailRows, setEmailRows] = React.useState<RankedCandidate[]>([]);
  const [evidenceRow, setEvidenceRow] = React.useState<PanelRow | null>(null);
  const [integrityRow, setIntegrityRow] = React.useState<PanelRow | null>(null);
  const [notesRow, setNotesRow] = React.useState<PanelRow | null>(null);
  const [followUp, setFollowUp] = React.useState<FollowUp | null>(null);
  const [shareRow, setShareRow] = React.useState<RankedCandidate | null>(null);
  const [company, setCompany] = React.useState<CompanyProfile | null>(null);

  const canEmail = can(CAP.sendOutreach);
  const canDisposition = can(CAP.integrityDisposition);

  React.useEffect(() => {
    // Only the email placeholders read this; without it the modal says
    // "our team", so a failure is not worth a toast.
    apiGet<CompanyProfile>("/companies/me/profile")
      .then(setCompany)
      .catch(() => setCompany(null));
  }, []);

  // A new job starts unfiltered: a stage filter chosen for one job is rarely
  // what anybody wants on the next.
  const jobId = job?.id ?? "";
  React.useEffect(() => {
    setFilters({});
    setSelectedRows([]);
  }, [jobId]);

  const panelRow = (row: RankedCandidate): PanelRow => ({
    job_id: jobId,
    link_id: row.link_id,
    candidate_id: row.candidate_id,
    full_name: row.full_name,
    system_id: row.reference_code ?? "",
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Candidates"
        description="Choose a job to see its candidates, match them, invite them to the assessment and read their reports."
        className="mb-0"
      />

      {jobsLoading ? (
        <LoadingRows rows={3} label="Loading your jobs" />
      ) : jobsError ? (
        <ErrorState title="Your jobs could not be loaded" description={jobsError} />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No jobs yet"
          description="Jobs appear here when you are added to the team."
        />
      ) : (
        <>
          <JobSelector
            jobs={jobs}
            value={job?.id ?? ""}
            onChange={setJobParam}
            className="max-w-xl"
          />

          {unknownJob ? (
            <ErrorState
              title="This job is not available"
              description="It may have been removed, or you are not on its team. Choose another job above."
            />
          ) : job ? (
            <>
              <JobSummary job={job} />
              {access.error ? (
                <InlineError
                  action={
                    <Button size="sm" variant="outline" onClick={access.reload}>
                      Try again
                    </Button>
                  }
                >
                  What you may do on this job could not be checked, so some controls may be missing.{" "}
                  {access.error}
                </InlineError>
              ) : null}
              <PipelineFunnel jobId={job.id} reloadKey={reloadKey} />

              <CandidateToolbar
                jobId={job.id}
                canUpload={can(CAP.uploadResumes)}
                canMatch={can(CAP.triggerMatching)}
                onChanged={reload}
              />

              {access.access && !can(CAP.viewReviewScreen) ? (
                <EmptyState
                  icon={Users}
                  title="Your role on this job does not include candidate profiles"
                  description="Ask the Company Owner or the HR Head if you need to read them."
                />
              ) : (
              <>
              <div className="grid gap-3 sm:grid-cols-3">
                <FilterSelect
                  label="AI Match"
                  anyLabel="Any grade"
                  value={filters.aiMatch ?? ""}
                  onChange={(aiMatch) => setFilters((now) => ({ ...now, aiMatch }))}
                  options={MATCHING_BAND_ORDER.map((word) => [word, word] as const)}
                />
                <FilterSelect
                  label="Source"
                  anyLabel="Any source"
                  value={filters.sourceType ?? ""}
                  onChange={(sourceType) => setFilters((now) => ({ ...now, sourceType }))}
                  options={SOURCES}
                />
                <FilterSelect
                  label="Status"
                  anyLabel="Any status"
                  value={filters.status ?? ""}
                  onChange={(status) => setFilters((now) => ({ ...now, status }))}
                  options={PIPELINE_STATUSES.map(
                    (stage) => [stage, PIPELINE_SHORT_LABELS[stage]] as const
                  )}
                />
              </div>

              {canEmail ? (
                <InvitationBar jobId={job.id} selectedRows={selectedRows} onSent={reload} />
              ) : null}

              {/* Keyed: one job's rows, page and open dialogs never show under another. */}
              <CandidateRankingTable
                key={job.id}
                jobId={job.id}
                reloadKey={reloadKey}
                filters={filters}
                onOpenReport={canReadReports ? setReportRow : undefined}
                onOpenTranscript={can(CAP.viewDetailedAnalysis) ? setTranscriptRow : undefined}
                onOpenEvidence={
                  canReadReports ? (row) => setEvidenceRow(panelRow(row)) : undefined
                }
                onOpenStage={
                  canDisposition ? (row) => setIntegrityRow(panelRow(row)) : undefined
                }
                onOpenNotes={canReadReports ? (row) => setNotesRow(panelRow(row)) : undefined}
                onOpenMessages={
                  can(CAP.viewCandidateCommunication)
                    ? (row) => setFollowUp({ row, tab: "messages" })
                    : undefined
                }
                onOpenBackgroundCheck={
                  can(CAP.viewBgv) ? (row) => setFollowUp({ row, tab: "verification" }) : undefined
                }
                canDownloadReport={canReadReports && can(CAP.downloadReports)}
                onEmail={canEmail ? setEmailRows : undefined}
                onSelectionChange={setSelectedRows}
                canMoveTo={
                  can(CAP.decideProfile) || can(CAP.updatePipelineStatus) ? canMoveTo : undefined
                }
                canOpenResume={can(CAP.viewReviewScreen)}
                onShare={shareable.length ? setShareRow : undefined}
                canReview={can(CAP.addTeamReviewRemark)}
              />
              </>
              )}
            </>
          ) : null}
        </>
      )}

      {shareRow ? (
        <ShareDialog
          jobId={jobId}
          linkId={shareRow.link_id}
          candidateName={shareRow.full_name}
          items={shareable}
          onClose={() => setShareRow(null)}
        />
      ) : null}
      <PPIReportModal
        open={reportRow !== null}
        onOpenChange={(open) => !open && setReportRow(null)}
        linkId={reportRow?.link_id ?? null}
        candidateName={reportRow?.full_name ?? ""}
        jobTitle={job?.title}
        can={can}
      />
      <FollowUpSheet followUp={followUp} can={can} onClose={() => setFollowUp(null)} />
      <AssessmentTranscriptModal
        open={transcriptRow !== null}
        onOpenChange={(open) => !open && setTranscriptRow(null)}
        linkId={transcriptRow?.link_id ?? null}
        candidateName={transcriptRow?.full_name ?? ""}
        jobTitle={job?.title}
      />
      <EmailCompositionModal
        open={emailRows.length > 0}
        onOpenChange={(open) => !open && setEmailRows([])}
        candidates={emailRows}
        jobTitle={job?.title ?? ""}
        companyName={company?.company_name ?? "our team"}
        onSent={reload}
      />
      <ReadyPickProfilePanel
        row={evidenceRow}
        can={can}
        open={evidenceRow !== null}
        onOpenChange={(open) => !open && setEvidenceRow(null)}
      />
      <ConversationNotesSheet
        linkId={notesRow?.link_id ?? null}
        name={notesRow?.full_name ?? null}
        open={notesRow !== null}
        onOpenChange={(open) => !open && setNotesRow(null)}
      />
      <StageSheet
        row={integrityRow}
        open={integrityRow !== null}
        onOpenChange={(open) => !open && setIntegrityRow(null)}
        onMoved={reload}
        canDisposition={canDisposition}
      />
    </div>
  );
}
