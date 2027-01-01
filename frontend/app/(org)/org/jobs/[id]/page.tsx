"use client";

// The job detail page (2026-07-27 spec, redesigned 2026-12-28 to the owner's
// job page design and build document section 9). This IS the review screen.
//
//   [ Header: title, details, role type badge, V-HINT Analysis link        ]
//   [ The job's 30 days: "12 days left for this job", Hold, Close, and    ]
//   [   Activate as new job once the 30 days are over                      ]
//   [ Frozen banner, once publication locked the job                       ]
//   [ Four flat cards: Job description, Job details, Skills, Final job     ]
//   [   posting. One opens under the row at a time; all closed on arrival ]
//   [ Publish: the checklist and Publish and lock, with the confirmation   ]
//   [ Requisition, Team and permissions                                    ]
//   [ One line to the Candidates page, filtered to this job                ]
//
// LOCKED AT PUBLICATION (build document section 9). Publication snapshots the
// skills, and from then on the JD document, the title, the experience band,
// the grade and the skills are read-only. `setup.frozen` is that snapshot's
// existence, read from the table by the server, so the banner and every
// read-only control hang off one server answer, and every sentence about it is
// the server's `frozen_reason`, verbatim. The days left are the server's
// `validity_sentence`, verbatim.
//
// THE CARDS HIDE, NEVER UNMOUNT, their sections (`JobSectionPanel`), so an
// unsaved edit and the skills draft poll survive a collapse. The server's
// checklist links to `#job-description`, `#job-details`, `#job-skills` and
// `#final-job-posting`; each opens its card.
//
// THERE ARE NO CANDIDATES ON THIS PAGE (owner design 2026-12-28): no AI
// matching panel and no pipeline counts. The org-wide Candidates page is the
// one candidates dashboard; this page links to it filtered to this job.

import * as React from "react";
import { Lock, Pencil, SearchX } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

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
import { cn } from "@/lib/utils";
import { useToast } from "@/components/ui/toast";
import { PageHeader } from "@/components/app-shell";
import { RoleTypeBadge } from "@/components/role-type-badge";
import {
  EmptyState,
  ErrorState,
  InlineError,
  LoadingRows,
} from "@/components/page-primitives";
import { JdDocument } from "@/components/jd-document";
import {
  HiringTeamFields,
  HiringTeamList,
  teamSeats,
} from "@/components/hiring-team-fields";
import { PayLimitField } from "@/components/pay-limit-field";
import { PostingWindowBanner } from "@/components/posting-window";
import { AssessmentRetentionPanel } from "@/components/assessment-retention-panel";
import { JobSkillsPanel, type SkillsOut } from "@/components/job-skills";
import { FinalJobPostingPreview } from "@/components/job-posting";
import {
  JobSectionCards,
  JobSectionPanel,
  type JobSection,
} from "@/components/job-section-cards";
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
 * frozen field: a paraphrase here is a second author for a rule, and the two
 * drift.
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
  "New applications have stopped. This job's assessment records are now withheld from the hiring team and are deleted when the retention window ends, unless you remove the close within the job's 30 days.";

/** The owner's words when the 30 days are over (build document section 9). */
export const ACTIVATE_AS_NEW_SENTENCE =
  "30 days are over for this job, so it will be activated as a new job. Your existing candidates will be available, and new V-HINT reports will use credits.";

// The server's checklist links to these anchors (evaluation_readiness.py).
const SECTION_BY_HASH: Record<string, JobSection> = {
  "#job-description": "description",
  "#job-details": "details",
  "#job-skills": "skills",
  "#final-job-posting": "posting",
};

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

/** As long as the server's frozen sentence. Never shown: it only keeps its space. */
const FROZEN_SENTENCE_SPACE =
  "This job was published and locked on 00 Month 0000, so no further changes are allowed.";

export default function OrgJobDetailPage() {
  const params = useParams<{ id: string }>();
  const jobId = params.id;
  const router = useRouter();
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
  // Undefined until it has answered, null when it could not be read.
  const [setup, setSetup] = React.useState<JobSetupStatus | null | undefined>();
  const noteSetup = React.useCallback(
    (next: JobSetupStatus | null) => setSetup((current) => next ?? current ?? null),
    []
  );
  // Bumped when the Skills panel's names or saved state MOVE, for the Final Job
  // Posting preview. The panel's first answer moves nothing: the preview reads
  // the same moment for itself.
  const [skillsChanges, setSkillsChanges] = React.useState(0);
  const lastSkills = React.useRef<string | null>(null);
  const [openSection, setOpenSection] = React.useState<JobSection | null>(null);
  const [skillsState, setSkillsState] = React.useState<string | null>(null);
  const sectionRow = React.useRef<HTMLDivElement>(null);
  const noteSkills = React.useCallback((view: SkillsOut) => {
    setSkillsState(view.locked ? "Frozen" : view.saved ? "Saved" : "Not saved");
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
  // Publishing freezes a job, so a published one keeps the notice's space
  // until the checklist has answered, and nothing below moves.
  const frozenSpace = setup === undefined && Boolean(job?.ratified_at);
  // Bumped when a JD save may have started a skills draft.
  const [skillsReloadKey, setSkillsReloadKey] = React.useState(0);
  // Bumped whenever anything the publish checklist reads may have changed.
  const [checklistReloadKey, setChecklistReloadKey] = React.useState(0);
  const refreshChecklist = React.useCallback(
    () => setChecklistReloadKey((key) => key + 1),
    []
  );

  const [lifecycleBusy, setLifecycleBusy] = React.useState(false);
  const [closing, setClosing] = React.useState(false);
  const [closeOpen, setCloseOpen] = React.useState(false);
  const [closeReason, setCloseReason] = React.useState("");
  const [activateOpen, setActivateOpen] = React.useState(false);

  /**
   * Hold, Remove hold and Remove close (build document section 9). The 30
   * days go on whatever happens; within them the same job continues, after
   * them the server refuses and the page offers Activate as new job.
   */
  const changeLifecycle = React.useCallback(
    async (path: string, done: string) => {
      setLifecycleBusy(true);
      try {
        const updated = await apiPost<Job>(`/jobs/${jobId}/${path}`);
        setJob(updated);
        refreshChecklist();
        toast({ title: done });
      } catch (e) {
        toast({
          title: "This could not be done",
          description: e instanceof Error ? e.message : undefined,
          variant: "destructive",
        });
      } finally {
        setLifecycleBusy(false);
      }
    },
    [jobId, toast, refreshChecklist]
  );

  /** After the 30 days: a new job with a new reference, its candidates
   *  carried. The team lands on the new draft to change it before publishing. */
  const activateAsNew = React.useCallback(async () => {
    setLifecycleBusy(true);
    try {
      const created = await apiPost<Job>(`/jobs/${jobId}/activate-as-new`);
      setActivateOpen(false);
      toast({ title: "Activated as a new job", description: "Check the details, then publish it." });
      router.push(`/org/jobs/${created.id}`);
    } catch (e) {
      toast({
        title: "Could not activate this job as a new job",
        description: e instanceof Error ? e.message : undefined,
        variant: "destructive",
      });
    } finally {
      setLifecycleBusy(false);
    }
  }, [jobId, toast, router]);

  /**
   * Close the posting because the requirement is met (workflow Gate 8).
   *
   * Confirmed in a dialog rather than fired from the banner button, because
   * it takes a live posting off every candidate's board and withholds the
   * assessment records. Within the 30 days the close can be removed. The
   * dialog is also where the reason is typed, the client's own words, stored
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

  React.useEffect(() => {
    const openFromHash = () => {
      const section = SECTION_BY_HASH[window.location.hash];
      if (section) setOpenSection(section);
    };
    openFromHash();
    window.addEventListener("hashchange", openFromHash);
    return () => window.removeEventListener("hashchange", openFromHash);
  }, []);

  const loaded = Boolean(job);
  React.useEffect(() => {
    if (loaded && SECTION_BY_HASH[window.location.hash]) {
      sectionRow.current?.scrollIntoView?.({ block: "start" });
    }
  }, [loaded]);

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
  // The job's header, 30 days and notice draw above the sections, so those wait
  // for the job instead of being pushed down. A failed load must be visible
  // without a click.
  const activeSection = job ? openSection : jobError ? "description" : null;
  const sections: { id: JobSection; title: string; status: string }[] = [
    {
      id: "description",
      title: "Job description",
      status:
        editingDoc && !frozen
          ? "Editing, not saved"
          : !job
            ? "Loading"
            : (job.jd_markdown ?? "").trim()
              ? `Reporting to ${String(jd.reporting_to || "-")}`
              : "Not written yet",
    },
    {
      id: "details",
      title: "Job details",
      status: editingDetails
        ? "Editing, not saved"
        : [job?.grade, job ? experienceBand(job) : null].filter(Boolean).join(" · ") || "Not set",
    },
    { id: "skills", title: "Skills", status: skillsState ?? "Open to view" },
    { id: "posting", title: "Final job posting", status: "What candidates will read" },
  ];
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
              <RoleTypeBadge classification={job.role_classification} />
              {access.can(CAP.viewCandidateRatings) && access.can(CAP.viewCandidateReports) ? (
                <Link className="text-sm font-medium underline" href={`/org/jobs/${jobId}/vhint`}>
                  V-HINT Analysis
                </Link>
              ) : null}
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
          busy={lifecycleBusy || closing}
          onHold={canClose ? () => void changeLifecycle("put-on-hold", "Job on hold") : undefined}
          onRemoveHold={
            canClose ? () => void changeLifecycle("remove-hold", "Hold removed") : undefined
          }
          onClose={canClose ? () => setCloseOpen(true) : undefined}
          onRemoveClose={
            canClose ? () => void changeLifecycle("remove-close", "Close removed") : undefined
          }
          onActivate={access.can(CAP.createJob) ? () => setActivateOpen(true) : undefined}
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
              working. A candidate who has not started cannot start; one
              already taking the assessment can finish. Every candidate
              already in your pipeline stays, but the assessment data for this
              job, the V-HINT Analyses and the interview transcripts, becomes
              unavailable to your team the moment you close it: candidates
              consented to their assessment data on the basis that it lives
              only as long as this position. Closing does not stop the job's
              30 days. Within them you can remove the close and the same job
              continues. Otherwise the data is kept for 30 more days, can be
              retrieved in that time only through the assessment dispute
              process, and is then permanently deleted. Your ranked list,
              pipeline stages and billing records remain.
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

      <Dialog open={activateOpen} onOpenChange={setActivateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Activate as a new job</DialogTitle>
            <DialogDescription>{ACTIVATE_AS_NEW_SENTENCE}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button onClick={() => void activateAsNew()} disabled={lifecycleBusy}>
              Activate as new job
            </Button>
            <Button variant="outline" onClick={() => setActivateOpen(false)}>
              Cancel
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {job?.previous_job_id ? (
        <p role="note" className="mb-6 text-sm">
          This job was activated from{" "}
          <Link className="font-medium underline" href={`/org/jobs/${job.previous_job_id}`}>
            the earlier job
          </Link>
          . Reports from the earlier job stay visible and are never charged again.
          {job.same_details_as_earlier === false
            ? " The details have changed, so those reports can be viewed but not compared."
            : job.same_details_as_earlier
              ? " The details are the same, so those reports can be compared with new ones."
              : null}
        </p>
      ) : null}

      {/* ── Frozen: publication locked the posting ─────────────────────── */}
      {job && (frozen || frozenSpace) ? (
        <div
          role="status"
          className={cn(
            "mb-6 flex items-start gap-3 rounded-xl border border-border bg-secondary p-4 text-sm",
            frozenSpace && "invisible"
          )}
        >
          <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="font-semibold">
              This job is frozen
            </p>
            <p>
              {/* The server's sentence carries its own date; only a server
                  that sent no sentence gets the bare date from frozen_at. */}
              {frozenSpace
                ? FROZEN_SENTENCE_SPACE
                : (frozenReason ?? (frozenDate ? `Frozen on ${frozenDate}.` : null))}
            </p>
          </div>
        </div>
      ) : null}

      {!job && !jobError ? <LoadingRows rows={3} label="Loading the job" /> : null}
      <div ref={sectionRow} className="scroll-mt-24" hidden={!job && !jobError}>
        <JobSectionCards
          items={sections}
          open={activeSection}
          onToggle={(id) => setOpenSection((current) => (current === id ? null : id))}
        />
      </div>

      {/* ── Job description: the one document ───────────────────────────── */}
      <JobSectionPanel id="description" open={activeSection}>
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
            ) : !job ? null : editingDoc && !frozen ? (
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
      </JobSectionPanel>

      {/* ── The job's details: everything that is not the document ───────── */}
      <JobSectionPanel id="details" open={activeSection}>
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
            {!job ? null : editingDetails && details ? (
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
            {/* Candidates lane: the Compensation column's limit, saved on its own. */}
            {job ? <PayLimitField jobId={jobId} /> : null}
          </CardContent>
        </Card>
      </JobSectionPanel>

      {/* The Skills step: what every candidate is assessed against and what
          the posting lists by name. Drafted from the JD. Read-only for
          everybody once frozen. */}
      <JobSectionPanel id="skills" open={activeSection}>
        {job ? (
          <JobSkillsPanel
            jobId={job.id}
            reloadKey={skillsReloadKey}
            onChanged={refreshChecklist}
            onLoaded={noteSkills}
          />
        ) : null}
      </JobSectionPanel>

      {/* The posting exactly as candidates will read it, before Publish. */}
      <JobSectionPanel id="posting" open={activeSection}>
        {job ? (
          <FinalJobPostingPreview
            jobId={job.id}
            reloadKey={previewKey}
          />
        ) : null}
      </JobSectionPanel>

      {/* The one place a job goes live. */}
      {job ? (
        <div id="job-publish" className="scroll-mt-24">
          <JobPublishCard
            jobId={job.id}
            job={job}
            canPublish={access.can(CAP.publishJob)}
            reloadKey={checklistReloadKey}
            onSetup={noteSetup}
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

      {job && access.can(CAP.viewCandidateRatings) ? (
        <p className="mt-10 border-t border-border pt-6 text-sm">
          <Link className="font-medium underline" href={`/org/candidates?job=${jobId}`}>
            Check out Candidates that applied to this job here
          </Link>
        </p>
      ) : null}
    </div>
  );
}
