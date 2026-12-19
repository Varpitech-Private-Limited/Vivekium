"use client";

// Applied Jobs (spec §8.1 / §2.3).
//
// Grouped by the candidate's own five stages (`lib/candidate-stage`): Applied,
// In process, Action needed, Decision, Closed. Where the POSTING is in its
// 30-day window, and so whether the application can still be edited, is said
// on the card.
//
// Each card carries a five-step progress line, the pipeline status, the full status timeline, and, only
// when the backend says so, the assessment link and the edit action. The
// assessment link is gated on `assessment_invited`, NEVER on the application
// existing: not every applicant is assessed, and offering a link that 403s
// would be worse than offering none.
//
// Clicking the job title still opens the full JD (client decision,
// 2026-07-27): a candidate reviewing what they applied to should not have to
// go hunting for it. The dialog says "loading" while it loads: it used to open
// with no job and render "This posting has closed" for the length of the
// request, which told every candidate their role had closed for a moment.
//
// `?application=<id>` is where every Updates entry and every "View
// application" link lands, so the card it names is scrolled to and marked.
// A link to an application that is not in the list says so rather than
// leaving the candidate to hunt for it.

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  CalendarClock,
  FileText,
  ListChecks,
  Loader2,
  PencilLine,
} from "lucide-react";

import { ApiError, apiGet } from "@/lib/api";
import { CandidateReportAccess } from "@/components/candidate-report-access";
import {
  CANDIDATE_STAGES,
  candidateStage,
  type CandidateStage,
  stageMarks,
} from "@/lib/candidate-stage";
import { apiErrorMessage } from "@/lib/validation-errors";
import {
  PIPELINE_LABELS,
  type PipelineStage,
  type PortalJob,
  type PostingStatus,
  type StatusEvent,
} from "@/lib/types";
import { PageHeader } from "@/components/app-shell";
import { StageBadge } from "@/components/pipeline-status";
import { ApplicationEditModal } from "@/components/application-edit-modal";
import { Button } from "@/components/ui/button";
import {
  EmptyState,
  ErrorState,
  InlineError,
  LoadingRows,
} from "@/components/page-primitives";
import { Card, CardContent } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import {
  CompanySummary,
  JobDescriptionSummary,
  hasCompanyContent,
  pickJd,
} from "@/components/job-description";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ExportXlsxButton } from "@/components/export-xlsx-button";

/** Mirrors `schemas.portal.ApplicationOut`. */
interface ApplicationRow {
  link_id: string;
  job_id: string;
  job_title: string;
  company_name?: string | null;
  /** Public employer page slug; null whenever that page is not served. */
  company_slug?: string | null;
  applied_at?: string | null;
  status: PipelineStage;
  stage_label: string;
  status_updated_at?: string | null;
  timeline: StatusEvent[];
  posting_status?: PostingStatus | null;
  posting_end_date?: string | null;
  grace_period_end_date?: string | null;
  can_edit: boolean;
  edit_closes_at?: string | null;
  days_until_edit_closes: number;
  assessment_invited: boolean;
  assessment_completed: boolean;
  conversation_status?: string | null;
  report_ready?: boolean;
}

const STAGE_BLURBS: Record<CandidateStage, string> = {
  Applied: "The company has your application.",
  "In process": "The hiring team is reviewing. You do not need to do anything.",
  "Action needed": "These applications are waiting for you.",
  Decision: "The company has made you an offer.",
  Closed: "These applications have finished.",
};

/** Where this posting is in its window, in one sentence. */
function postingSentence(application: ApplicationRow): string | null {
  if (!application.posting_end_date) return null;
  const date = formatDate(application.posting_end_date);
  return application.posting_status === "active"
    ? `Applications close ${date}`
    : `Applications closed ${date}`;
}

/** The five-step progress line. The current step is announced and worded, so
 *  the colour carries nothing on its own. */
function StageProgress({ status, timeline }: { status: string; timeline: StatusEvent[] }) {
  const current = candidateStage(status);
  const marks = stageMarks(current, timeline.map((event) => candidateStage(event.status)));
  return (
    <ol aria-label="Application progress" className="grid grid-cols-5 gap-1">
      {CANDIDATE_STAGES.map((stage, index) => (
        <li
          key={stage}
          aria-current={marks[index] === "now" ? "step" : undefined}
          data-mark={marks[index]}
          className="min-w-0"
        >
          <span
            aria-hidden="true"
            className={`block h-1.5 rounded-full ${
              marks[index] === "now" || marks[index] === "done" ? "bg-brand-600" : "bg-border"
            }`}
          />
          <span
            className={`mt-1.5 block text-2xs leading-tight ${
              marks[index] === "now" ? "font-semibold" : "max-sm:sr-only"
            }`}
          >
            {stage}
          </span>
        </li>
      ))}
    </ol>
  );
}

function formatDate(value?: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/** The candidate-visible status history, oldest first so it reads as a path. */
function Timeline({ events }: { events: StatusEvent[] }) {
  if (events.length === 0) return null;
  return (
    <ol className="mt-1 space-y-2 border-l border-border pl-4">
      {events.map((event, index) => (
        <li key={`${event.status}-${event.at}`} className="relative text-xs">
          <span
            aria-hidden="true"
            className={`absolute -left-[21px] top-1 h-2 w-2 rounded-full ring-2 ring-surface ${
              index === events.length - 1 ? "bg-brand-600" : "bg-border"
            }`}
          />
          <span className="font-semibold">
            {PIPELINE_LABELS[event.status as PipelineStage] ?? event.label}
          </span>
          <span className="ml-2">
            {new Date(event.at).toLocaleDateString(undefined, {
              day: "numeric",
              month: "short",
            })}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** The job dialog's four honest states. `loading` is its own state so the
 *  closed-posting sentence can never stand in for a request in flight. */
type JobDialogState =
  | { title: string; kind: "loading" }
  | { title: string; kind: "ready"; job: PortalJob }
  | { title: string; kind: "closed" }
  | { title: string; kind: "error"; message: string };

function ApplicationCard({
  application,
  highlighted,
  onEdit,
  onOpenJob,
}: {
  application: ApplicationRow;
  highlighted: boolean;
  onEdit: (a: ApplicationRow) => void;
  onOpenJob: (a: ApplicationRow) => void;
}) {
  const router = useRouter();
  const ref = React.useRef<HTMLDivElement | null>(null);
  const assessmentOpen =
    application.assessment_invited && !application.assessment_completed;

  React.useEffect(() => {
    if (!highlighted || !ref.current) return;
    ref.current.scrollIntoView?.({ block: "center" });
    ref.current.focus({ preventScroll: true });
  }, [highlighted]);

  return (
    <Card
      ref={ref}
      id={`application-${application.link_id}`}
      tabIndex={-1}
      aria-current={highlighted ? "true" : undefined}
      className={`h-full shadow-card transition-shadow duration-150 hover:shadow-card-hover focus-visible:outline-none ${
        highlighted ? "ring-2 ring-brand-600 ring-offset-2" : ""
      }`}
    >
      <CardContent className="space-y-4 p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <button
              type="button"
              className="text-balance text-left text-base font-semibold underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              onClick={() => onOpenJob(application)}
            >
              {application.job_title || "Untitled role"}
            </button>
            <p className="mt-1 text-sm">
              {application.company_name && application.company_slug ? (
                // Links to the public employer page only when it is served.
                <Link
                  href={`/employers/${application.company_slug}`}
                  className="font-medium underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {application.company_name}
                </Link>
              ) : (
                (application.company_name ?? "-")
              )}
              , applied {formatDate(application.applied_at)}
            </p>
          </div>
          <StageBadge status={application.status} />
        </div>

        <StageProgress status={application.status} timeline={application.timeline} />

        {postingSentence(application) ? (
          <p className="flex items-start gap-1.5 text-xs">
            <CalendarClock
              className="mt-px h-3.5 w-3.5 shrink-0 opacity-70"
              aria-hidden="true"
            />
            <span>
              {postingSentence(application)}
              {application.can_edit && application.days_until_edit_closes > 0 ? (
                <span className="font-semibold">
                  , edit window closes in {application.days_until_edit_closes}{" "}
                  {application.days_until_edit_closes === 1 ? "day" : "days"}
                </span>
              ) : null}
            </span>
          </p>
        ) : null}

        <Timeline events={application.timeline} />

        {application.assessment_completed ? (
          <CandidateReportAccess linkId={application.link_id} />
        ) : null}

        <div className="flex flex-wrap gap-2 pt-1">
          {assessmentOpen ? (
            <Button
              size="sm"
              onClick={() =>
                router.push(`/portal/assessments/${application.link_id}`)
              }
            >
              <FileText className="h-3.5 w-3.5" aria-hidden="true" />
              {application.status === "assessment_in_progress"
                ? "Continue assessment"
                : "Start assessment"}
            </Button>
          ) : null}
          {application.can_edit ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => onEdit(application)}
            >
              <PencilLine className="h-3.5 w-3.5" aria-hidden="true" />
              Update application
            </Button>
          ) : null}
        </div>

        {/* True only while an invitation can still come: not on an offer, an
            interview or a finished application. */}
        {!application.assessment_invited &&
        candidateStage(application.status) === "Applied" ? (
          <p className="text-xs">
            The hiring team invites candidates to the assessment individually.
            You will be emailed if they invite you.
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}

export default function PortalApplicationsPage() {
  // `useSearchParams` needs a Suspense boundary above it, or the whole page
  // opts out of static rendering at build time.
  return (
    <React.Suspense
      fallback={<LoadingRows rows={3} label="Loading your applications" />}
    >
      <ApplicationsView />
    </React.Suspense>
  );
}

function ApplicationsView() {
  const focusId = useSearchParams().get("application");
  const [applications, setApplications] = React.useState<ApplicationRow[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [editing, setEditing] = React.useState<ApplicationRow | null>(null);
  const [jobDialog, setJobDialog] = React.useState<JobDialogState | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiGet<
        ApplicationRow[] | { applications: ApplicationRow[] }
      >("/portal/applications");
      setApplications(Array.isArray(res) ? res : res.applications ?? []);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not load your applications."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const openJob = async (application: ApplicationRow) => {
    const title = application.job_title;
    setJobDialog({ title, kind: "loading" });
    try {
      const job = await apiGet<PortalJob>(`/portal/jobs/${application.job_id}`);
      setJobDialog({ title, kind: "ready", job });
    } catch (failure) {
      // A closed posting 404s by design (spec Rule 3/4), and ONLY that is
      // reported as closed. Any other failure is said as what it is.
      setJobDialog(
        failure instanceof ApiError && failure.status === 404
          ? { title, kind: "closed" }
          : { title, kind: "error", message: apiErrorMessage(failure) }
      );
    }
  };

  const focusMissing =
    !loading &&
    !error &&
    focusId !== null &&
    !applications.some((application) => application.link_id === focusId);

  return (
    <div>
      <PageHeader
        title="Applied Jobs"
        description="Every role you have applied to, and where each one stands."
        actions={
          applications.length ? (
            <ExportXlsxButton
              fileName="vivekium-my-applications"
              rows={applications.map((application) => ({
                role: application.job_title,
                company: application.company_name ?? "",
                applied_on: formatDate(application.applied_at),
                stage: candidateStage(application.status),
                status: application.stage_label,
                posting_status: application.posting_status ?? "closed",
                assessment_invited: application.assessment_invited,
                assessment_completed: application.assessment_completed,
              }))}
            />
          ) : null
        }
      />

      {loading ? (
        <LoadingRows rows={3} label="Loading your applications" />
      ) : error ? (
        <ErrorState
          title="Could not load your applications"
          description={error}
          action={
            <Button variant="outline" onClick={() => void load()}>
              Try again
            </Button>
          }
        />
      ) : applications.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title="No applications yet"
          description="Roles you apply to appear here with their status and next step."
          action={
            <Button asChild>
              <a href="/portal">Browse New Jobs</a>
            </Button>
          }
        />
      ) : (
        <div className="space-y-8">
          {focusMissing ? (
            <InlineError>
              The application in your link is not in this list. It may have
              been withdrawn, or the link may belong to a different account.
            </InlineError>
          ) : null}
          {CANDIDATE_STAGES.map((stage) => {
            const rows = applications.filter(
              (application) => candidateStage(application.status) === stage
            );
            if (rows.length === 0) return null;
            return (
              <section key={stage} aria-label={stage}>
                <h2 className="type-eyebrow text-brand-600">{stage}</h2>
                <p className="mb-4 mt-1.5 text-sm">{STAGE_BLURBS[stage]}</p>
                <div className="grid gap-4 lg:grid-cols-2">
                  {rows.map((application) => (
                    <ApplicationCard
                      key={application.link_id}
                      application={application}
                      highlighted={application.link_id === focusId}
                      onEdit={setEditing}
                      onOpenJob={openJob}
                    />
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      )}

      <ApplicationEditModal
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        linkId={editing?.link_id ?? null}
        jobTitle={editing?.job_title ?? ""}
        daysRemaining={editing?.days_until_edit_closes ?? 0}
        stillOpen={editing?.posting_status === "active"}
        onSaved={load}
      />

      <Dialog
        open={jobDialog !== null}
        onOpenChange={(open) => !open && setJobDialog(null)}
      >
        <DialogContent className="max-h-[85vh] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{jobDialog?.title}</DialogTitle>
          </DialogHeader>
          {jobDialog?.kind === "loading" ? (
            <p
              role="status"
              className="flex items-center justify-center gap-2 py-8 text-sm"
            >
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Loading the job description
            </p>
          ) : jobDialog?.kind === "ready" ? (
            <div className="space-y-4">
              <JobDescriptionSummary jd={pickJd(jobDialog.job)} />
              {hasCompanyContent(jobDialog.job) ? (
                <>
                  <Separator />
                  <CompanySummary job={jobDialog.job} />
                </>
              ) : null}
            </div>
          ) : jobDialog?.kind === "closed" ? (
            <p className="py-8 text-center text-sm">
              This posting has closed, so its full description is no longer
              available.
            </p>
          ) : jobDialog?.kind === "error" ? (
            <InlineError>
              The job description could not be loaded. {jobDialog.message}
            </InlineError>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
