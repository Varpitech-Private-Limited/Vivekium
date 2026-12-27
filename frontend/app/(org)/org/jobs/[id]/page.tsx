"use client";

// The job detail page (2026-07-27 spec §2/§3/§7). This IS the review screen,
// there is no separate one any more.
//
// One page: the job's information and setup, in the order the work happens
// (CONTRACT v10, owner ruling 2026-09-28, superseding D1's order):
//
//   [ Frozen banner, once the first genuine application froze the job     ]
//   [ JD: the one markdown document + the job's details (grade, band, ...) ]
//   [ Skills: Must-have / Nice-to-have / Behavioural, at most five each    ]
//   [ Final Job Posting: the posting exactly as candidates will read it    ]
//   [ Publish: the checklist (JD + Skills) and the one publish action      ]
//   [ Assessment monitoring                                                ]
//
// FROZEN (v10 point 4). The first genuine application snapshots the skills,
// and from then on the JD document, the title, the experience band, the grade
// and the skills are read-only; the company sections and the monitoring
// setting stay editable. `setup.frozen` (equal to `skills_locked`) is that
// snapshot's existence, read from the table by the server, so the banner and
// every read-only control hang off one server answer, and every sentence
// about it is the server's `frozen_reason`, verbatim.
//
// THE FINAL JOB POSTING READS `GET .../posting-preview`, so the preview is
// the server's statement of the posting; it re-reads whenever the checklist
// does and whenever the Skills panel's names or saved state move.
//
// THERE IS NO CANDIDATES TAB (owner walkthrough 2026-12-21). The org-wide
// Candidates page is the one candidates dashboard; this page keeps a per-job
// summary (the pipeline counts) and a link to that page filtered to this job.
// The databank upload, AI matching and invitations moved with the table, to
// the Candidates page toolbar (`components/candidate-dashboard/`).
//
// What is gone, and why:
//   * The per-section JD editor. The markdown document is canonical and is
//     edited as one document through PATCH /jobs/{id}/jd; a second editor that
//     re-rendered the document from sections discarded the recruiter's own
//     formatting. The job's details (title, grade, band, narrative sections)
//     are a separate, smaller form through PATCH /jobs/{id}.
//   * The free-text `level`. The job level (Entry Level to CXO) and the
//     experience band replaced it.
//   * The criteria editor and the resume-ranking category card that used to
//     sit in the Candidates tab. The Skills panel replaces both.
//
// Deliberately absent, per the spec: the "Added by HR after ratification"
// metadata, the notes textbox, the approval-status display, and the separate
// JD-edits card.

import * as React from "react";
import { Lock, Pencil, SearchX } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { apiGet, apiPatch, apiPost } from "@/lib/api";
import {
  JOB_LEVELS,
  WORK_MODES,
  jobJd,
  payRangeLabel,
  workplaceLabel,
  type HiringTeamMember,
  type Job,
  type JobLevel,
  type WorkMode,
} from "@/lib/types";
import { CAP } from "@/lib/permissions";
import { errorStatus } from "@/lib/job-access";
import { useJobAccess } from "@/lib/use-job-access";
import { useToast } from "@/components/ui/toast";
import { PageHeader } from "@/components/app-shell";
import { RoleTypeBadge } from "@/components/role-type-badge";
import {
  EmptyState,
  ErrorState,
  InlineError,
  LoadingRows,
} from "@/components/page-primitives";
import { AiMatchingPanel } from "@/components/ai-matching";
import { JdDocument } from "@/components/jd-document";
import {
  HiringTeamFields,
  HiringTeamList,
  teamSeats,
} from "@/components/hiring-team-fields";
import { PipelineFunnel } from "@/components/pipeline-status";
import { PayLimitField } from "@/components/pay-limit-field";
import { PostingWindowBanner } from "@/components/posting-window";
import { AssessmentRetentionPanel } from "@/components/assessment-retention-panel";
import { JobSkillsPanel, type SkillsOut } from "@/components/job-skills";
import { FinalJobPostingPreview } from "@/components/job-posting";
import {
  JobPublishCard,
  type JobSetupStatus,
} from "@/components/job-publish-card";
import { RequisitionPanel } from "@/components/intelligence/requisition-panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { FormField } from "@/components/ui/form";
import { DepartmentPicker } from "@/components/department-picker";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { JobPeople } from "./job-people";

/*
 * WHY A FROZEN FIELD IS DISABLED IS THE SERVER'S SENTENCE. `frozen_reason`
 * from `/setup` is rendered verbatim in the banner and as the hint on every
 * frozen field. The retired GRADE_LOCKED and SKILLS_LOCKED sentences are not
 * hard-coded here any more (`s4-api-shapes.md` section 5): a paraphrase is a
 * second author for a rule, and the two drift.
 */

/** What about the skills the preview shows: the names per bucket and whether
 *  they are saved. Nothing numeric, only a change detector. */
function skillsSignature(view: SkillsOut): string {
  const names = (["must_have", "nice_to_have", "behavioural"] as const)
    .map((bucket) => (view.buckets[bucket] ?? []).map((skill) => skill.name).join("|"))
    .join("/");
  return `${view.saved}:${view.locked}:${view.draft_status}:${names}`;
}

function readableDate(value: string | null | undefined): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString(undefined, {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

/** What the Close Job toast says. Closing withholds the assessment records
 *  from the team at once (2026-09-22); the pipeline is NOT unchanged. */
const JOB_CLOSED_SENTENCE =
  "New applications have stopped. This job's assessment records are now withheld from the hiring team and are deleted when the retention window ends.";

/** A narrative section, with a note when it is inherited from the company. */
function NarrativeSection({
  label,
  value,
  inherited,
}: {
  label: string;
  value?: string | null;
  inherited: boolean;
}) {
  if (!value || !value.trim()) return null;
  return (
    <div>
      <div className="mb-1 flex items-center gap-2">
        <h4 className="font-semibold">{label}</h4>
        {inherited ? (
          <Badge variant="secondary" className="text-chip">
            From company profile
          </Badge>
        ) : null}
      </div>
      <p className="whitespace-pre-line">{value}</p>
    </div>
  );
}

/** The job's details: everything a recruiter edits that is not the document. */
type DetailsDraft = {
  title: string;
  /** The department's id (the leadership release, spec 13), picked from the
   * company's list; "" when the job has none. */
  department_id: string;
  grade: JobLevel | "";
  requirement_period: string;
  pay_min_inr: string;
  pay_max_inr: string;
  work_mode: WorkMode | "";
  work_location: string;
  hiring_team: HiringTeamMember[];
  experience_min_years: string;
  experience_max_years: string;
  about_company: string;
  work_life: string;
  benefits: string;
};

function detailsFromJob(job: Job): DetailsDraft {
  return {
    title: job.title ?? "",
    department_id: job.department_id ?? "",
    grade: job.grade ?? "",
    requirement_period: job.requirement_period ?? "",
    pay_min_inr: job.pay_min_inr == null ? "" : String(job.pay_min_inr),
    pay_max_inr: job.pay_max_inr == null ? "" : String(job.pay_max_inr),
    work_mode: job.work_mode ?? "",
    work_location: job.work_location ?? "",
    hiring_team: teamSeats(job.hiring_team),
    experience_min_years:
      job.experience_min_years === null || job.experience_min_years === undefined
        ? ""
        : String(job.experience_min_years),
    experience_max_years:
      job.experience_max_years === null || job.experience_max_years === undefined
        ? ""
        : String(job.experience_max_years),
    // Pre-filled with the RESOLVED value (spec §3.1): opening the editor shows
    // the company's text rather than an empty box, so a recruiter who only
    // wanted to tweak a sentence does not have to retype the paragraph.
    about_company: job.about_company ?? "",
    work_life: job.work_life ?? "",
    benefits: job.benefits ?? "",
  };
}

function numberOrNull(value: string): number | null {
  const text = value.trim();
  if (!text) return null;
  const number = Number(text);
  return Number.isFinite(number) ? number : null;
}

function experienceBand(job: Job): string | null {
  const low = job.experience_min_years;
  const high = job.experience_max_years;
  if (low === null || low === undefined || high === null || high === undefined) {
    return null;
  }
  return `${low} to ${high} years`;
}

export default function OrgJobDetailPage() {
  const params = useParams<{ id: string }>();
  const jobId = params.id;
  const { toast } = useToast();
  // What this person may do on THIS job, not somewhere in the company.
  const access = useJobAccess(jobId);

  const canEditJd = access.can(CAP.editJobDescription);
  const canClose = access.can(CAP.closeJob);

  // A fresh job read touches no draft: each editor takes its draft from the job
  // when it opens, so saving one never discards what is typed in the other.
  const [job, setJob] = React.useState<Job | null>(null);
  // Distinguishes "the job has not arrived yet" from "the job could not be
  // read". Without it a failed load left `job` null forever and the card below
  // showed its loading skeleton for the rest of the session: the job
  // description simply never appeared, and the toast that said why was long
  // gone by the time anyone looked.
  const [jobError, setJobError] = React.useState<string | null>(null);
  const [notFound, setNotFound] = React.useState(false);

  // The one JD document, edited as one document.
  const [editingDoc, setEditingDoc] = React.useState(false);
  const [docDraft, setDocDraft] = React.useState("");
  const [savingDoc, setSavingDoc] = React.useState(false);
  // The job's details, a separate and smaller form.
  const [editingDetails, setEditingDetails] = React.useState(false);
  const [details, setDetails] = React.useState<DetailsDraft | null>(null);
  const [savingDetails, setSavingDetails] = React.useState(false);

  // The setup answer the Publish card reads, shared so the grade field locks
  // from the same server answer the checklist shows.
  const [setup, setSetup] = React.useState<JobSetupStatus | null>(null);
  // Bumped when the Skills panel's names or saved state MOVE, for the Final Job
  // Posting preview. The panel's first answer moves nothing: the preview reads
  // the same moment for itself.
  const [skillsChanges, setSkillsChanges] = React.useState(0);
  const lastSkills = React.useRef<string | null>(null);
  const noteSkills = React.useCallback((view: SkillsOut) => {
    const next = skillsSignature(view);
    if (lastSkills.current !== null && lastSkills.current !== next) {
      setSkillsChanges((count) => count + 1);
    }
    lastSkills.current = next;
  }, []);
  // One server answer drives every frozen control: the snapshot exists.
  const frozen = Boolean(setup?.frozen ?? setup?.skills_locked);
  const gradeLocked = frozen || Boolean(setup?.grade_locked);
  /** The server's sentence for every frozen control, verbatim. */
  const frozenReason = setup?.frozen_reason?.trim() || undefined;
  // Bumped when a JD save may have started a skills draft.
  const [skillsReloadKey, setSkillsReloadKey] = React.useState(0);
  // Bumped whenever anything the publish checklist reads may have changed.
  const [checklistReloadKey, setChecklistReloadKey] = React.useState(0);
  const refreshChecklist = React.useCallback(
    () => setChecklistReloadKey((key) => key + 1),
    []
  );

  const [reloadKey, setReloadKey] = React.useState(0);

  const [renewing, setRenewing] = React.useState(false);
  const [closing, setClosing] = React.useState(false);
  const [closeOpen, setCloseOpen] = React.useState(false);
  const [closeReason, setCloseReason] = React.useState("");

  /**
   * Re-open an expired posting for another fixed 30-day window.
   *
   * Everyone who applied to the previous run keeps their application and stays
   * in the pipeline; they simply read as Old Profiles from here on. The
   * pipeline summary is reloaded alongside the job.
   */
  const renewPosting = React.useCallback(async () => {
    setRenewing(true);
    try {
      const updated = await apiPost<Job>(`/jobs/${jobId}/renew`);
      setJob(updated);
      setReloadKey((key) => key + 1);
      toast({
        title: "Posting renewed",
        description: "This job is live again for another 30 days.",
      });
    } catch (e) {
      toast({
        title: "Could not renew this posting",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setRenewing(false);
    }
  }, [jobId, toast]);

  /**
   * Close the posting because the requirement is met (workflow Gate 8).
   *
   * Confirmed in a dialog rather than fired from the banner button, because
   * there is no reopen: RBAC 22 asks for a controlled revision mechanism, and
   * a misclick here takes a live posting off every candidate's board. The
   * dialog is also where the reason is typed -- the client's own words, stored
   * verbatim, read by nobody but their team.
   */
  const closePosting = React.useCallback(async () => {
    setClosing(true);
    try {
      const updated = await apiPost<Job>(`/jobs/${jobId}/close`, {
        reason: closeReason.trim() || null,
      });
      setJob(updated);
      setCloseOpen(false);
      setCloseReason("");
      refreshChecklist();
      toast({ title: "Job closed", description: JOB_CLOSED_SENTENCE });
    } catch (e) {
      toast({
        title: "Could not close this job",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setClosing(false);
    }
  }, [jobId, closeReason, toast, refreshChecklist]);

  const loadJob = React.useCallback(async () => {
    setJobError(null);
    setNotFound(false);
    try {
      const res = await apiGet<Job>(`/jobs/${jobId}`);
      setJob(res);
    } catch (e) {
      if (errorStatus(e) === 404) {
        setNotFound(true);
        return;
      }
      setJobError(
        e instanceof Error ? e.message : "This job could not be loaded."
      );
    }
  }, [jobId]);

  React.useEffect(() => {
    void loadJob();
  }, [loadJob]);

  /** Save the one JD document. The server re-derives every section from it. */
  const saveDocument = async () => {
    if (!job) return;
    setSavingDoc(true);
    try {
      const updated = await apiPatch<Job>(`/jobs/${jobId}/jd`, {
        jd_markdown: docDraft,
      });
      setJob(updated);
      setEditingDoc(false);
      refreshChecklist();
      // A JD save on a job with no skill row of any kind dispatches Sutra's
      // draft (v10), so the Skills panel re-reads to show it drafting.
      setSkillsReloadKey((key) => key + 1);
      toast({ title: "Job description updated" });
    } catch (e) {
      toast({
        title: "Couldn't save the job description",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setSavingDoc(false);
    }
  };

  /** Save the job's details. The grade is sent only when it changed, and a
   *  frozen job sends none of the frozen fields (title, experience band,
   *  grade), so its company sections stay editable without the server having
   *  to refuse a field nobody changed. */
  const saveDetails = async () => {
    if (!details || !job) return;
    setSavingDetails(true);
    try {
      const updated = await apiPatch<Job>(`/jobs/${jobId}`, {
        // Sent only when it changed: re-pointing a job's department moves it
        // between Functional Heads, so a save that touched nothing else must
        // not restate it.
        ...(details.department_id !== (job.department_id ?? "")
          ? { department_id: details.department_id || null }
          : {}),
        requirement_period: details.requirement_period.trim() || null,
        pay_min_inr: numberOrNull(details.pay_min_inr),
        pay_max_inr: numberOrNull(details.pay_max_inr),
        work_mode: details.work_mode || null,
        work_location: details.work_location.trim() || null,
        hiring_team: details.hiring_team
          .map((m) => ({ ...m, name: m.name.trim(), email: m.email.trim() }))
          .filter((m) => m.name && m.email),
        ...(frozen
          ? {}
          : {
              title: details.title.trim(),
              experience_min_years: numberOrNull(details.experience_min_years),
              experience_max_years: numberOrNull(details.experience_max_years),
            }),
        ...(!gradeLocked && details.grade && details.grade !== job.grade
          ? { grade: details.grade }
          : {}),
        // Sending null (not "") clears the per-job override so the section
        // falls back to the company profile, the two mean different things.
        about_company: details.about_company.trim() || null,
        work_life: details.work_life.trim() || null,
        benefits: details.benefits.trim() || null,
      });
      setJob(updated);
      setEditingDetails(false);
      refreshChecklist();
      toast({ title: "Job details updated" });
    } catch (e) {
      toast({
        title: "Couldn't save the job details",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setSavingDetails(false);
    }
  };

  // One answer for a job that is gone, somebody else's, or not theirs to open.
  if (notFound || access.missing) {
    return (
      <div>
        <PageHeader title="Job not found" />
        <EmptyState
          icon={SearchX}
          title="There is no job here for you"
          description="The address may be wrong, or you are not on this job's team."
          action={
            <Button asChild variant="outline">
              <Link href="/org/jobs">Go to Jobs</Link>
            </Button>
          }
        />
      </div>
    );
  }

  const overridden = new Set(job?.overridden_sections ?? []);
  const jd = job ? jobJd(job) : {};
  const frozenDate = readableDate(setup?.frozen_at);
  // The preview re-reads whenever the checklist would, and whenever the
  // Skills panel's names or saved state move (a draft landing by poll calls
  // no onChanged).
  const previewKey = `${checklistReloadKey}:${skillsChanges}`;

  return (
    <div>
      <PageHeader
        title={job?.title ?? "Job"}
        description={
          job
            ? [job.department, job.grade, experienceBand(job), job.requirement_period]
                .filter(Boolean)
                .join(" · ")
            : undefined
        }
        actions={
          job ? (
            <div className="flex flex-col items-start gap-2 sm:items-end">
              {/* Directive Part 3 Rule 5: the classification is VISIBLE here
                  and editable nowhere. Disputes go to support. */}
              <RoleTypeBadge
                classification={job.role_classification}
                creditCost={job.credit_cost_per_report}
              />
            </div>
          ) : undefined
        }
      />

      {access.error ? (
        <InlineError
          className="mb-6"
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

      {job ? (
        <PostingWindowBanner
          job={job}
          className="mb-6"
          onRenew={canClose ? () => void renewPosting() : undefined}
          renewing={renewing}
          onClose={canClose ? () => setCloseOpen(true) : undefined}
          closing={closing}
        />
      ) : null}

      {/* The thirty day retention state and the assessment dispute path,
          for a CLOSED job only (Phase 6). */}
      {job?.closed_at ? (
        <div className="mb-6">
          <AssessmentRetentionPanel jobId={jobId} />
        </div>
      ) : null}

      <Dialog open={closeOpen} onOpenChange={setCloseOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Close this job?</DialogTitle>
            <DialogDescription>
              New applications stop immediately and the public link stops
              working. Every candidate already in your pipeline stays, but the
              assessment data for this job, the V-HINT Analyses, the interview
              transcripts and any stored videos, becomes
              unavailable to your team the moment you close it: candidates
              consented to their assessment data on the basis that it lives
              only as long as this position. It is kept for 30 more days and
              can be retrieved in that time only through the assessment
              dispute process. After 30 days it is permanently deleted and
              cannot be recovered. Your ranked list, pipeline stages and
              billing records remain. There is no reopen, so those 30 days
              are the only way back from closing the wrong job.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <label htmlFor="close_reason" className="text-sm font-medium">
              Why are you closing it? Optional.
            </label>
            <Textarea
              id="close_reason"
              value={closeReason}
              onChange={(e) => setCloseReason(e.target.value)}
              maxLength={1000}
              placeholder="Two offers accepted."
            />
            <p className="text-xs">
              Your team sees this on the job page. No candidate ever does.
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCloseOpen(false)}>
              Keep it open
            </Button>
            <Button onClick={() => void closePosting()} disabled={closing}>
              {closing ? "Closing" : "Close the job"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ── Frozen: the first genuine application froze the posting ─────── */}
      {job && frozen ? (
        <div
          role="status"
          className="mb-6 flex items-start gap-3 rounded-xl border border-border bg-secondary p-4 text-sm"
        >
          <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="font-semibold">
              This job is frozen
            </p>
            <p>
              {/* The server's sentence carries its own date; only a server
                  that sent no sentence gets the bare date from frozen_at. */}
              {frozenReason ?? (frozenDate ? `Frozen on ${frozenDate}.` : null)}
            </p>
          </div>
        </div>
      ) : null}

      {/* ── Job description: the one document ───────────────────────────── */}
      <Card id="job-description" className="mb-6 scroll-mt-24">
        <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
          <div>
            <CardTitle>Job description</CardTitle>
            <CardDescription>
              Reporting to {String(jd.reporting_to || "-")}
            </CardDescription>
          </div>
          {/* Frozen means read-only for everybody: no Edit at all. */}
          {job && canEditJd && !frozen && !editingDoc ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setDocDraft(job.jd_markdown ?? "");
                setEditingDoc(true);
              }}
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Edit description
            </Button>
          ) : null}
        </CardHeader>

        <CardContent className="space-y-4 text-sm">
          {!job && jobError ? (
            <ErrorState
              title="This job could not be loaded"
              description={jobError}
              action={
                <Button variant="outline" onClick={() => void loadJob()}>
                  Try again
                </Button>
              }
            />
          ) : !job ? (
            <LoadingRows rows={4} label="Loading the job description" />
          ) : editingDoc && !frozen ? (
            <div className="space-y-3">
              <Textarea
                aria-label="Job description document"
                className="min-h-[420px] font-mono text-xs leading-6"
                value={docDraft}
                onChange={(e) => setDocDraft(e.target.value)}
              />
              <div className="flex gap-2">
                <Button
                  disabled={savingDoc || !docDraft.trim()}
                  onClick={() => void saveDocument()}
                >
                  {savingDoc ? "Saving" : "Save description"}
                </Button>
                <Button
                  variant="outline"
                  disabled={savingDoc}
                  onClick={() => {
                    setDocDraft(job.jd_markdown ?? "");
                    setEditingDoc(false);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </div>
          ) : (job.jd_markdown ?? "").trim() ? (
            <JdDocument markdown={job.jd_markdown ?? ""} />
          ) : (
            <p>No job description has been written for this job yet.</p>
          )}
        </CardContent>
      </Card>

      {/* ── The job's details: everything that is not the document ───────── */}
      <Card className="mb-6">
        <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
          <div>
            <CardTitle>Job details</CardTitle>
            <CardDescription>
              The job level decides which assessment candidates receive.
            </CardDescription>
          </div>
          {job && canEditJd && !editingDetails ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setDetails(detailsFromJob(job));
                setEditingDetails(true);
              }}
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Edit details
            </Button>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          {!job ? (
            jobError ? null : <LoadingRows rows={3} label="Loading the job details" />
          ) : editingDetails && details ? (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-3">
                <FormField
                  label="Title"
                  htmlFor="job-title"
                  required
                  hint={frozen ? frozenReason : undefined}
                >
                  <Input
                    id="job-title"
                    value={details.title}
                    disabled={frozen}
                    onChange={(e) => setDetails({ ...details, title: e.target.value })}
                  />
                </FormField>
                <DepartmentPicker
                  id="job-dept"
                  value={details.department_id}
                  onChange={(department) =>
                    setDetails({ ...details, department_id: department.id })
                  }
                />
                <FormField
                  label="Job level"
                  htmlFor="job-grade"
                  hint={gradeLocked ? frozenReason : undefined}
                >
                  <Select
                    value={details.grade}
                    disabled={gradeLocked}
                    onValueChange={(v) =>
                      setDetails({ ...details, grade: v as JobLevel })
                    }
                  >
                    <SelectTrigger id="job-grade">
                      <SelectValue placeholder="Select a level" />
                    </SelectTrigger>
                    <SelectContent>
                      {JOB_LEVELS.map((level) => (
                        <SelectItem key={level} value={level}>
                          {level}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <FormField
                  label="Experience from (years)"
                  htmlFor="job-exp-min"
                  hint={frozen ? frozenReason : undefined}
                >
                  <Input
                    id="job-exp-min"
                    type="number"
                    min={0}
                    max={60}
                    disabled={frozen}
                    value={details.experience_min_years}
                    onChange={(e) =>
                      setDetails({ ...details, experience_min_years: e.target.value })
                    }
                  />
                </FormField>
                <FormField
                  label="Experience to (years)"
                  htmlFor="job-exp-max"
                  hint={frozen ? frozenReason : undefined}
                >
                  <Input
                    id="job-exp-max"
                    type="number"
                    min={0}
                    max={60}
                    disabled={frozen}
                    value={details.experience_max_years}
                    onChange={(e) =>
                      setDetails({ ...details, experience_max_years: e.target.value })
                    }
                  />
                </FormField>
                <FormField label="Requirement period" htmlFor="job-period">
                  <Input
                    id="job-period"
                    value={details.requirement_period}
                    onChange={(e) =>
                      setDetails({ ...details, requirement_period: e.target.value })
                    }
                  />
                </FormField>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Annual pay from (INR)" htmlFor="job-pay-min">
                  <Input
                    id="job-pay-min"
                    type="number"
                    min={0}
                    value={details.pay_min_inr}
                    onChange={(e) => setDetails({ ...details, pay_min_inr: e.target.value })}
                  />
                </FormField>
                <FormField label="Annual pay to (INR)" htmlFor="job-pay-max">
                  <Input
                    id="job-pay-max"
                    type="number"
                    min={0}
                    value={details.pay_max_inr}
                    onChange={(e) => setDetails({ ...details, pay_max_inr: e.target.value })}
                  />
                </FormField>
                <FormField label="Work mode" htmlFor="job-work-mode">
                  <Select
                    value={details.work_mode}
                    onValueChange={(v) => setDetails({ ...details, work_mode: v as WorkMode })}
                  >
                    <SelectTrigger id="job-work-mode">
                      <SelectValue placeholder="Select a work mode" />
                    </SelectTrigger>
                    <SelectContent>
                      {WORK_MODES.map((mode) => (
                        <SelectItem key={mode} value={mode}>
                          {mode}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormField>
                <FormField label="Job location" htmlFor="job-location">
                  <Input
                    id="job-location"
                    value={details.work_location}
                    onChange={(e) => setDetails({ ...details, work_location: e.target.value })}
                  />
                </FormField>
              </div>

              {/* Candidates lane: the Compensation column's limit, saved on its own. */}
              <PayLimitField jobId={jobId} />

              <div className="space-y-2">
                <h4 className="font-semibold">Hiring team</h4>
                <HiringTeamFields
                  idPrefix="job-team"
                  value={details.hiring_team}
                  onChange={(hiring_team) => setDetails({ ...details, hiring_team })}
                />
              </div>

              <FormField
                label="About company"
                htmlFor="job-about"
              >
                <Textarea
                  id="job-about"
                  rows={4}
                  value={details.about_company}
                  onChange={(e) =>
                    setDetails({ ...details, about_company: e.target.value })
                  }
                />
              </FormField>
              <FormField
                label="Work life"
                htmlFor="job-worklife"
              >
                <Textarea
                  id="job-worklife"
                  rows={4}
                  value={details.work_life}
                  onChange={(e) => setDetails({ ...details, work_life: e.target.value })}
                />
              </FormField>
              <FormField
                label="Benefits"
                htmlFor="job-benefits"
              >
                <Textarea
                  id="job-benefits"
                  rows={4}
                  value={details.benefits}
                  onChange={(e) => setDetails({ ...details, benefits: e.target.value })}
                />
              </FormField>

              <div className="flex gap-2">
                <Button
                  disabled={savingDetails || (!frozen && !details.title.trim())}
                  onClick={() => void saveDetails()}
                >
                  {savingDetails ? "Saving" : "Save details"}
                </Button>
                <Button
                  variant="outline"
                  disabled={savingDetails}
                  onClick={() => {
                    setDetails(detailsFromJob(job));
                    setEditingDetails(false);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <>
              <dl aria-label="Job information" className="grid gap-3 sm:grid-cols-3">
                <div>
                  <dt className="font-semibold">Job level</dt>
                  <dd>{job.grade ?? "Not set"}</dd>
                </div>
                <div>
                  <dt className="font-semibold">Compensation</dt>
                  <dd>{payRangeLabel(job.pay_min_inr, job.pay_max_inr) ?? "Not set"}</dd>
                </div>
                <div>
                  <dt className="font-semibold">Workplace</dt>
                  <dd>{workplaceLabel(job.work_mode, job.work_location) ?? "Not set"}</dd>
                </div>
                <div>
                  <dt className="font-semibold">Experience</dt>
                  <dd>{experienceBand(job) ?? "-"}</dd>
                </div>
                <div>
                  <dt className="font-semibold">Requirement period</dt>
                  <dd>{job.requirement_period || "-"}</dd>
                </div>
              </dl>
              <section aria-labelledby="hiring-team-heading" className="space-y-2">
                <h4 id="hiring-team-heading" className="font-semibold">
                  Hiring team
                </h4>
                <HiringTeamList team={job.hiring_team} />
              </section>
              <NarrativeSection
                label="About company"
                value={job.about_company}
                inherited={!overridden.has("about_company")}
              />
              <NarrativeSection
                label="Work life"
                value={job.work_life}
                inherited={!overridden.has("work_life")}
              />
              <NarrativeSection
                label="Benefits"
                value={job.benefits}
                inherited={!overridden.has("benefits")}
              />
            </>
          )}
        </CardContent>
      </Card>

      {/* The Skills step: what every candidate is assessed against and what
          the posting lists by name. Drafted from the JD. Read-only for
          everybody once frozen. */}
      {job ? (
        <JobSkillsPanel
          jobId={job.id}
          reloadKey={skillsReloadKey}
          onChanged={refreshChecklist}
          onLoaded={noteSkills}
        />
      ) : null}

      {/* The posting exactly as candidates will read it, before Publish. */}
      {job ? (
        <FinalJobPostingPreview
          jobId={job.id}
          reloadKey={previewKey}
        />
      ) : null}

      {/* The one place a job goes live. */}
      {job ? (
        <div id="job-publish" className="scroll-mt-24">
          <JobPublishCard
            jobId={job.id}
            job={job}
            canPublish={access.can(CAP.publishJob)}
            reloadKey={checklistReloadKey}
            onSetup={setSetup}
            onPublished={() => {
              void loadJob();
              refreshChecklist();
            }}
          />
        </div>
      ) : null}

      {job ? <RequisitionPanel jobId={jobId} /> : null}
      {job ? (
        <div id="job-people" className="scroll-mt-24">
          <JobPeople jobId={jobId} access={access} onChanged={refreshChecklist} />
        </div>
      ) : null}

      {/* What AI Matching needs, checked by the server, and the run itself.
          The same panel stands beside the candidates table. */}
      {job && !job.closed_at && !job.archived_at ? (
        <div id="ai-matching" className="mt-10 scroll-mt-24">
          <AiMatchingPanel
            jobId={jobId}
            canRun={access.can(CAP.triggerMatching)}
            reloadKey={checklistReloadKey}
            onChanged={() => setReloadKey((key) => key + 1)}
          />
        </div>
      ) : null}

      {/* ── Candidates: a per-job summary; the table lives on the
          org-wide Candidates page, filtered to this job. ─────────────── */}
      {job && access.can(CAP.viewCandidateRatings) ? (
        <section aria-labelledby="job-candidates-heading" className="mt-10 border-t border-border pt-8">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
            <div className="space-y-1">
              <h2 id="job-candidates-heading" className="text-heading">
                Candidates
              </h2>
              <p className="text-sm">
                Where this job's applicants are in the hiring pipeline. Review,
                match and invite them on the Candidates page.
              </p>
            </div>
            <Button asChild variant="outline">
              <Link href={`/org/candidates?job=${jobId}`}>View candidates</Link>
            </Button>
          </div>
          <PipelineFunnel jobId={jobId} reloadKey={reloadKey} />
          {access.can(CAP.viewCandidateReports) ? (
            <p className="mt-4 text-sm">
              <Link className="font-medium underline" href={`/org/jobs/${jobId}/vhint`}>
                V-HINT Analysis: job settings and candidates
              </Link>
            </p>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
