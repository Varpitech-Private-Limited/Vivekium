"use client";

// Staff job creation. Every staff role can create a job (capability
// `create_job`, granted equally to the flat staff roles).
//
// Rebuilt to the client's 2026-07-28 spec. What changed and why:
//   * ONE job description. The seven text boxes (description, role,
//     responsibilities, accountabilities, education, skills, experience) are
//     gone. The AI drafts a single formatted document, the recruitment team
//     edits it behind an explicit Edit button, and the structured fields the
//     API still stores are derived from that document.
//   * This screen SAVES A DRAFT and nothing else (ReadyPick release, Phase 1).
//     It used to publish inside the create call, which skipped the real
//     publish gate: the `publish_job` capability plus a saved JD and saved
//     skills. The recruiter now lands on the job page, where the skills and
//     the Publish card walk them through the rest.
//   * An AI draft and a TEMPLATE draft are told apart. When the model was
//     unavailable the server returns a template with `generated_by_ai: false`,
//     and this page says so in a persistent notice rather than toasting
//     "Draft ready" over text no model wrote.
//   * "Reporting to" is a dropdown of roles from the server, with an Others
//     option that reveals a free-text field.
//   * "Reportees" and "Company context" were removed outright.
//   * The public application link is shown by the Publish card on the job
//     page, the one place a job can go live.
//   * Owner walkthrough 2026-12-21: the level is one of the five job levels;
//     compensation, work mode and location are asked here and shown on the
//     public JD; the hiring team (Recruiter, Hiring Manager, HR Head,
//     Functional Head) is recorded here and stays internal. Helper lines that
//     restated a label are gone.
//   * Build document 2026-12-27: each of the five levels shows its definition
//     beside it, with no examples and no years, and a level can be suggested
//     from the duties and the reporting line; the client may choose another.
//     The private brief box is gone (item 11: it was copied into the public
//     description). "Main duties" is public and says so.

import * as React from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, Sparkles, X } from "lucide-react";

import Link from "next/link";

import { VivekiumAiMark } from "@/components/brand";
import { api, apiGet, apiPost } from "@/lib/api";
import { errorStatus } from "@/lib/job-access";
import {
  buildJdGeneratePayload,
  buildJobCreatePayload,
  type JobFormValues,
} from "@/lib/job-payload";
import { apiErrorMessage } from "@/lib/validation-errors";
import {
  JOB_LEVELS,
  LEVEL_DEFINITIONS,
  WORK_MODES,
  type JobLevel,
  type WorkMode,
} from "@/lib/types";
import { RequisitionFields } from "@/components/intelligence/requisition-fields";
import { focusFirstError } from "@/components/intelligence/schema-fields";
import { allRequisitionFields, newRequisition, STANDARD_OPTIONS, type RequisitionOptions } from "@/lib/requisition";
import { formErrors, formPayload } from "@/lib/schema-form";
import { HiringTeamFields, teamSeats } from "@/components/hiring-team-fields";
import { useToast } from "@/components/ui/toast";
import { PageHeader } from "@/components/app-shell";
import { JdEditor } from "@/components/jd-document";
import { RoleTypeBadge } from "@/components/role-type-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { FormField, FormSection } from "@/components/ui/form";
import { Card, CardContent } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { DepartmentPicker } from "@/components/department-picker";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

/** The sentinel the server uses for "not in the list, type it yourself". */
const OTHERS = "Others";

/**
 * Gate 2: the widest experience band a job may advertise. Mirrors
 * `schemas/jobs.MAX_EXPERIENCE_SPAN_YEARS`, which is the real gate. This copy
 * exists so the recruiter is told before they submit, never so the rule is
 * enforced here.
 */
const MAX_EXPERIENCE_SPAN_YEARS = 5;

interface ReportingToOptions {
  options: string[];
  other_value: string;
}

interface GeneratedJd {
  jd_markdown?: string | null;
  /** Server-side draft reference, how the created job inherits the
   * classification locked to the raw AI draft (directive Part 3 Rule 3). */
  jd_draft_id?: string | null;
  role_classification?: string | null;
  credit_cost_per_report?: number | null;
  /** False when the model was unavailable and the server returned its
   *  template. Absent on an older backend, which only ever sent AI drafts. */
  generated_by_ai?: boolean;
}

interface CreatedJob {
  id?: string;
}

/**
 * The notice a template draft carries until somebody edits or replaces it.
 */
const TEMPLATE_DRAFT_NOTICE =
  "This is a template, not an AI draft. The AI writer was unavailable. Edit it before saving.";

/** One earlier job still carrying applications awaiting a status update. */
interface HygieneJob {
  job_id: string;
  title: string;
  unresolved_count: number;
}

interface HygieneSummary {
  jobs: HygieneJob[];
  total_unresolved: number;
}

/** Loosely unwrap a possibly-wrapped API payload. */
function pick<T = Record<string, unknown>>(res: unknown, key: string): T {
  if (res && typeof res === "object" && key in (res as object)) {
    const inner = (res as Record<string, unknown>)[key];
    if (inner && typeof inner === "object") return inner as T;
  }
  return (res ?? {}) as T;
}

export default function CreateJobPage() {
  const { toast } = useToast();
  const router = useRouter();

  const [busy, setBusy] = React.useState(false);
  const [generating, setGenerating] = React.useState(false);
  // True while the document on screen is the server's TEMPLATE rather than a
  // model's draft. Cleared by the recruiter's own edit, because from then on
  // the words are theirs.
  const [templateDraft, setTemplateDraft] = React.useState(false);

  const [form, setForm] = React.useState<JobFormValues>({
    title: "",
    department_id: "",
    department: "",
    grade: "",
    requirement_period: "",
    reporting_to: "",
    experience_min_years: "",
    experience_max_years: "",
    skills: "",
    jd_markdown: "",
    pay_min_inr: "",
    pay_max_inr: "",
    work_mode: "",
    work_location: "",
    hiring_team: teamSeats(),
  });

  // The main duties: public, they shape the draft and the level suggestion.
  const [duties, setDuties] = React.useState("");
  // The level the duties and reporting line suggest. Only a suggestion.
  const [suggested, setSuggested] = React.useState<{ level: JobLevel | null } | null>(null);
  const [suggesting, setSuggesting] = React.useState(false);

  // The classification the engine locked to the raw AI draft (directive
  // Part 3 §3 Step 3). Read-only display + an opaque draft id passed back on
  // create; nothing here is editable and nothing the recruiter types changes
  // it.
  const [classification, setClassification] = React.useState<{
    jd_draft_id: string;
    role_classification: string;
    credit_cost_per_report: number;
  } | null>(null);

  // Operational Hygiene pre-check (add-features spec 2026-09-05): earlier
  // jobs whose applicants still await a status update. A STRONG REMINDER by
  // locked decision, never a gate: it changes what the recruiter is told, not
  // what they can submit. A failed fetch renders nothing -- the reminder must
  // never block or delay creating a job.
  const [hygiene, setHygiene] = React.useState<HygieneJob[] | null>(null);
  const [hygieneDismissed, setHygieneDismissed] = React.useState(false);

  const [reportingOptions, setReportingOptions] = React.useState<string[]>([]);
  const [reportingChoice, setReportingChoice] = React.useState("");
  const [titleError, setTitleError] = React.useState<string | null>(null);
  const [periodError, setPeriodError] = React.useState<string | null>(null);
  const [reportingError, setReportingError] = React.useState<string | null>(null);
  const [gradeError, setGradeError] = React.useState<string | null>(null);
  const [departmentError, setDepartmentError] = React.useState<string | null>(null);
  const [experienceError, setExperienceError] = React.useState<string | null>(null);
  const [payError, setPayError] = React.useState<string | null>(null);
  const [workplaceError, setWorkplaceError] = React.useState<string | null>(null);
  const [teamError, setTeamError] = React.useState<string | null>(null);
  const [requisition, setRequisition] = React.useState(newRequisition);
  const [requisitionOptions, setRequisitionOptions] = React.useState(STANDARD_OPTIONS);
  const requisitionFields = React.useMemo(() => allRequisitionFields(requisitionOptions), [requisitionOptions]);
  const [requisitionErrors, setRequisitionErrors] = React.useState<Record<string, string>>({});
  const saving = React.useRef(false);
  // True right after a draft lands, so the editor opens ready to edit.
  const [justDrafted, setJustDrafted] = React.useState(false);

  const set = (key: keyof JobFormValues) => (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) => setForm((prev) => ({ ...prev, [key]: e.target.value }));

  React.useEffect(() => {
    let cancelled = false;
    apiGet<ReportingToOptions>("/jobs/reporting-to-options")
      .then((res) => {
        if (!cancelled) setReportingOptions(res.options ?? []);
      })
      .catch(() => {
        // A dropdown we could not load must not block job creation: fall back
        // to the free-text field by pre-selecting Others.
        if (!cancelled) {
          setReportingOptions([]);
          setReportingChoice(OTHERS);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    // The standard lists stay when this cannot be read; the server checks the choice.
    apiGet<RequisitionOptions>("/intelligence/requisition-options")
      .then((options) => {
        if (cancelled || !options.priorities?.length) return;
        setRequisitionOptions(options);
        // A company with its own priorities has no "Medium" to start from.
        setRequisition((prev) => (options.priorities.includes(String(prev.priority)) ? prev : { ...prev, priority: "" }));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    apiGet<HygieneSummary>("/jobs/setup/status-hygiene")
      .then((res) => {
        if (!cancelled) setHygiene(res.jobs ?? []);
      })
      .catch(() => {
        // Advisory only: an unreadable pre-check shows no banner and blocks
        // nothing.
        if (!cancelled) setHygiene(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  /**
   * Both ends present, min not above max, and the span within the ceiling.
   * The backend enforces all three; this reports them beside the field.
   */
  const validateExperience = (): boolean => {
    const min = Number(form.experience_min_years);
    const max = Number(form.experience_max_years);
    if (!form.experience_min_years.trim() || !form.experience_max_years.trim()) {
      setExperienceError("Give both a minimum and a maximum.");
      return false;
    }
    if (Number.isFinite(min) && Number.isFinite(max) && min > max) {
      setExperienceError("The minimum cannot be more than the maximum.");
      return false;
    }
    if (
      Number.isFinite(min) &&
      Number.isFinite(max) &&
      max - min > MAX_EXPERIENCE_SPAN_YEARS
    ) {
      setExperienceError(
        `This range spans ${max - min} years. A job may span at most ` +
          `${MAX_EXPERIENCE_SPAN_YEARS} years, so raise the minimum or lower ` +
          `the maximum.`,
      );
      return false;
    }
    setExperienceError(null);
    return true;
  };

  const generate = async () => {
    if (!form.title.trim()) {
      toast({
        title: "Add a job title first",
        description: "The AI needs at least a title to draft the description.",
        variant: "destructive",
      });
      return;
    }
    // The band is REQUIRED by this endpoint, so check it here the way Save
    // does. Without it an incomplete or inverted band came back a 422 that the
    // catch below announced as "AI drafting is unavailable right now".
    if (!validateExperience()) {
      focusInvalid("experience_min_years");
      return;
    }
    setGenerating(true);
    try {
      const res = await apiPost<unknown>(
        "/jobs/generate-jd",
        buildJdGeneratePayload(form, duties),
      );
      const jd = pick<GeneratedJd>(res, "jd");
      const markdown =
        (res as GeneratedJd)?.jd_markdown ?? jd.jd_markdown ?? "";
      if (!markdown.trim()) throw new Error("The draft came back empty.");
      setForm((prev) => ({ ...prev, jd_markdown: markdown }));
      const generated = res as GeneratedJd;
      setClassification(
        generated?.jd_draft_id
          ? {
              jd_draft_id: generated.jd_draft_id,
              role_classification: generated.role_classification ?? "NON_STEM",
              credit_cost_per_report: generated.credit_cost_per_report ?? 1.0,
            }
          : null,
      );
      setJustDrafted(true);
      const fromTemplate = generated?.generated_by_ai === false;
      setTemplateDraft(fromTemplate);
      toast(
        fromTemplate
          ? {
              title: "Template draft ready",
              description: "The AI writer was unavailable. Edit the template before saving.",
            }
          : {
              title: "Draft ready",
              description: "Edit it to fit the role, then save the draft.",
            }
      );
    } catch (error) {
      // The LLM router can 503 when every key is unhealthy. Never block the
      // recruiter: they can still write the description themselves. A 402 is
      // the company's plan, not the writer.
      toast({
        title:
          errorStatus(error) === 402
            ? "No draft was written"
            : "AI drafting is unavailable right now",
        description: apiErrorMessage(error),
        variant: "destructive",
      });
    } finally {
      setGenerating(false);
    }
  };

  /** Ask the server's fixed rules which level the duties and reporting line suggest. */
  const suggestLevel = async () => {
    setSuggesting(true);
    try {
      const res = await api<{ suggested_level: JobLevel | null }>(
        "/api/v2/vhint/level-suggestion",
        {
          method: "POST",
          body: { title: form.title, duties: `${duties}\n${form.jd_markdown}`, reporting_to: form.reporting_to },
        },
      );
      setSuggested({ level: res.suggested_level });
    } catch (error) {
      toast({ title: "No level was suggested", description: apiErrorMessage(error), variant: "destructive" });
    } finally {
      setSuggesting(false);
    }
  };
  const lowerThanSuggested =
    suggested?.level && form.grade &&
    JOB_LEVELS.indexOf(form.grade as JobLevel) < JOB_LEVELS.indexOf(suggested.level);

  /**
   * SCROLLING IS NOT THE SAME AS MOVING. Both of these refusals used to
   * `scrollIntoView` and stop, which repairs the sighted mouse user's
   * experience and nobody else's: the keyboard caret stayed on the Publish
   * button at the bottom of a long form, and a screen reader was told
   * nothing at all. Focus is what carries the error message, because the
   * field now points at it through `aria-describedby`.
   */
  const focusInvalid = (id: string) => {
    const el = document.getElementById(id);
    el?.scrollIntoView({ block: "center" });
    el?.focus();
  };

  /**
   * Save the job as a DRAFT and open its page. Publishing happens there, once
   * the skills are saved; this call cannot publish.
   */
  const saveDraft = async () => {
    if (!form.title.trim()) {
      setTitleError("Give the job a title.");
      focusInvalid("title");
      return;
    }
    setTitleError(null);
    // Radix Select is not a native control, so `required` cannot gate it.
    if (!form.department_id) {
      setDepartmentError("Choose the department this role belongs to.");
      focusInvalid("department");
      return;
    }
    setDepartmentError(null);
    if (!form.grade) {
      setGradeError("Choose the job level.");
      focusInvalid("grade");
      return;
    }
    setGradeError(null);
    if (!form.requirement_period.trim()) {
      setPeriodError("Say how long this requirement stays open.");
      focusInvalid("requirement_period");
      return;
    }
    setPeriodError(null);
    if (!validateExperience()) {
      focusInvalid("experience_min_years");
      return;
    }
    if (!form.reporting_to.trim()) {
      setReportingError("Say who this person reports to.");
      focusInvalid(reportingChoice === OTHERS ? "reporting_to" : "reporting_to_choice");
      return;
    }
    setReportingError(null);
    const low = Number(form.pay_min_inr);
    const high = Number(form.pay_max_inr);
    if (!form.pay_min_inr.trim() || !form.pay_max_inr.trim()) {
      setPayError("Give the lowest and the highest annual pay.");
      focusInvalid("pay_min_inr");
      return;
    }
    if (low > high) {
      setPayError("The lowest pay cannot be more than the highest.");
      focusInvalid("pay_min_inr");
      return;
    }
    setPayError(null);
    if (!form.work_mode || !form.work_location.trim()) {
      setWorkplaceError("Choose the work mode and give the location.");
      focusInvalid(form.work_mode ? "work_location" : "work_mode");
      return;
    }
    setWorkplaceError(null);
    const missing = form.hiring_team.find(
      (member) => !member.name.trim() || !member.email.trim(),
    );
    if (missing) {
      setTeamError("Name all four people and give each an email.");
      focusInvalid(`team-${missing.role}-${missing.name.trim() ? "email" : "name"}`);
      return;
    }
    setTeamError(null);
    const requisitionProblems = formErrors(requisitionFields, requisition);
    setRequisitionErrors(requisitionProblems);
    if (Object.keys(requisitionProblems).length) {
      // After the render: a field in the folded costs is not focusable before it.
      window.setTimeout(() => focusFirstError("requisition", requisitionFields, requisitionProblems));
      return;
    }
    // A ref, because a double click arrives before `busy` has rendered.
    if (saving.current) return;
    saving.current = true;
    setBusy(true);
    try {
      const res = await apiPost<unknown>("/jobs", {
        ...buildJobCreatePayload(form),
        jd_draft_id: classification?.jd_draft_id ?? null,
        requisition: formPayload(requisitionFields, requisition),
      });
      const job = pick<CreatedJob>(res, "job");
      const id = (res as CreatedJob)?.id ?? job.id;
      toast({
        title: "Draft saved",
        description: "Next, the skills. Publish from the job page once they are saved.",
      });
      router.push(id ? `/org/jobs/${id}` : "/org/jobs");
    } catch (err) {
      toast({
        title: "Could not save the draft",
        description: apiErrorMessage(err),
        variant: "destructive",
      });
    } finally {
      saving.current = false;
      setBusy(false);
    }
  };

  const hasJd = form.jd_markdown.trim().length > 0;
  const usingOther = reportingChoice === OTHERS;

  return (
    <div>
      <PageHeader
        title="Create a job"
        description="Save the job as a draft. Skills and publishing follow on the job page."
      />

      {/* Operational Hygiene reminder. Prominent, dismissible, and advisory
          by locked decision: it never disables the form or the publish
          action. Amber is the attention tone the design system already uses
          for warnings (low balance banner, hold badge); text stays full-ink. */}
      {hygiene && hygiene.length > 0 && !hygieneDismissed ? (
        <div
          role="status"
          className="mb-6 rounded-xl border border-amber-600 bg-amber-50 p-4 text-amber-950 dark:bg-amber-950/50 dark:text-amber-50"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle
              className="mt-0.5 h-5 w-5 shrink-0 text-amber-600"
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1 space-y-2">
              <h2 className="text-subheading font-semibold">
                Earlier jobs still have applicants waiting on a decision
              </h2>
              <p className="text-sm">
                Before this new role goes up, close the loop on the people
                below. Every applicant left without a final status is someone
                still waiting to hear from your team.
              </p>
              <ul className="space-y-1 text-sm">
                {hygiene.map((job) => (
                  <li key={job.job_id}>
                    <Link
                      href={`/org/jobs/${job.job_id}`}
                      className="font-medium underline underline-offset-2"
                    >
                      {job.title}
                    </Link>{" "}
                    has {job.unresolved_count}{" "}
                    {job.unresolved_count === 1 ? "applicant" : "applicants"}{" "}
                    awaiting a status update.
                  </li>
                ))}
              </ul>
              <p className="text-sm">
                This is a reminder, not a block: you can still create this
                job right now.
              </p>
            </div>
            <button
              type="button"
              aria-label="Dismiss reminder"
              onClick={() => setHygieneDismissed(true)}
              className="shrink-0 rounded-md p-1 hover:bg-amber-100 dark:hover:bg-amber-900"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      ) : null}

      <Card>
        <CardContent className="space-y-8 pt-6">
          <FormSection title="Role">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField label="Job title" htmlFor="title" required error={titleError}>
                <Input id="title" value={form.title} onChange={set("title")} required />
              </FormField>
              <DepartmentPicker
                id="department"
                required
                error={departmentError}
                value={form.department_id}
                onChange={(department) => {
                  setForm((prev) => ({
                    ...prev,
                    department_id: department.id,
                    department: department.name,
                  }));
                  setDepartmentError(null);
                }}
              />
              <FormField
                label="Requirement period"
                htmlFor="requirement_period"
                required
                error={periodError}
              >
                <Input
                  id="requirement_period"
                  value={form.requirement_period}
                  onChange={set("requirement_period")}
                  required
                />
              </FormField>
            </div>

            <fieldset id="grade" tabIndex={-1} className="space-y-2" aria-describedby={gradeError ? "grade-error" : undefined}>
              <legend className="text-sm font-medium">
                Job level <span aria-hidden="true">*</span>
              </legend>
              <ul className="grid gap-2">
                {JOB_LEVELS.map((level) => (
                  <li key={level}>
                    <label className="flex cursor-pointer items-start gap-3 rounded-md border p-3 text-sm has-[:checked]:border-primary">
                      <input
                        type="radio"
                        name="grade"
                        value={level}
                        checked={form.grade === level}
                        onChange={() => {
                          setForm((prev) => ({ ...prev, grade: level }));
                          setGradeError(null);
                        }}
                        className="mt-1"
                      />
                      <span>
                        <span className="font-semibold">{level}</span>
                        {suggested?.level === level ? (
                          <span className="ml-2 rounded-full border px-2 py-0.5 text-xs">Suggested</span>
                        ) : null}
                        <span className="block text-muted-foreground">{LEVEL_DEFINITIONS[level]}</span>
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
              {gradeError ? (
                <p id="grade-error" role="alert" className="text-sm font-medium text-destructive">
                  {gradeError}
                </p>
              ) : null}
              <div className="flex flex-wrap items-center gap-3">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={suggesting || (!duties.trim() && !form.reporting_to.trim() && !form.jd_markdown.trim())}
                  onClick={() => void suggestLevel()}
                >
                  {suggesting ? "Suggesting" : "Suggest a level from the duties and reporting line"}
                </Button>
                {suggested ? (
                  <p role="status" className="text-sm">
                    {suggested.level
                      ? `Suggested: ${suggested.level}. You can choose another level.`
                      : "The duties and reporting line do not decide a level yet. Once the draft is saved, our agents suggest one."}
                  </p>
                ) : null}
              </div>
              {lowerThanSuggested ? (
                <p className="text-sm">
                  This level is lower than suggested. The V-HINT Analysis will say
                  &ldquo;Assessed at {form.grade} level&rdquo;.
                </p>
              ) : null}
            </fieldset>

            {/* The span limit is a hint because a recruiter would otherwise
                only learn it from the refusal. */}
            <FormField
              label="Experience in years"
              htmlFor="experience_min_years"
              required
              error={experienceError}
              hint={`At most ${MAX_EXPERIENCE_SPAN_YEARS} years between minimum and maximum.`}
            >
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex items-center gap-2">
                  <label htmlFor="experience_min_years" className="w-10 text-sm">
                    Min
                  </label>
                  <Input
                    id="experience_min_years"
                    type="number"
                    min={0}
                    max={60}
                    value={form.experience_min_years}
                    onChange={(e) => {
                      setExperienceError(null);
                      set("experience_min_years")(e);
                    }}
                    required
                  />
                </div>
                <div className="flex items-center gap-2">
                  <label htmlFor="experience_max_years" className="w-10 text-sm">
                    Max
                  </label>
                  <Input
                    id="experience_max_years"
                    type="number"
                    min={0}
                    max={60}
                    value={form.experience_max_years}
                    onChange={(e) => {
                      setExperienceError(null);
                      set("experience_max_years")(e);
                    }}
                    required
                  />
                </div>
              </div>
            </FormField>

            <FormField
              label="Reporting to"
              htmlFor="reporting_to_choice"
              required
              error={reportingError}
            >
              <div className="grid gap-3 sm:grid-cols-2">
                <Select
                  value={reportingChoice}
                  onValueChange={(value) => {
                    setReportingChoice(value);
                    setReportingError(null);
                    setForm((prev) => ({
                      ...prev,
                      reporting_to: value === OTHERS ? "" : value,
                    }));
                  }}
                >
                  <SelectTrigger id="reporting_to_choice">
                    <SelectValue placeholder="Select a role" />
                  </SelectTrigger>
                  <SelectContent>
                    {reportingOptions.map((option) => (
                      <SelectItem key={option} value={option}>
                        {option}
                      </SelectItem>
                    ))}
                    {reportingOptions.includes(OTHERS) ? null : (
                      <SelectItem value={OTHERS}>{OTHERS}</SelectItem>
                    )}
                  </SelectContent>
                </Select>
                {usingOther ? (
                  <Input
                    id="reporting_to"
                    aria-label="Reporting to"
                    placeholder="Type the role"
                    value={form.reporting_to}
                    onChange={set("reporting_to")}
                    required
                  />
                ) : null}
              </div>
            </FormField>
          </FormSection>

          <Separator />

          <FormSection title="Compensation and location">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Annual pay from (INR)"
                htmlFor="pay_min_inr"
                required
                error={payError}
              >
                <Input
                  id="pay_min_inr"
                  type="number"
                  min={0}
                  inputMode="numeric"
                  value={form.pay_min_inr}
                  onChange={(e) => {
                    setPayError(null);
                    set("pay_min_inr")(e);
                  }}
                />
              </FormField>
              <FormField label="Annual pay to (INR)" htmlFor="pay_max_inr" required>
                <Input
                  id="pay_max_inr"
                  type="number"
                  min={0}
                  inputMode="numeric"
                  value={form.pay_max_inr}
                  onChange={(e) => {
                    setPayError(null);
                    set("pay_max_inr")(e);
                  }}
                />
              </FormField>
              <FormField label="Work mode" htmlFor="work_mode" required error={workplaceError}>
                <Select
                  value={form.work_mode}
                  onValueChange={(value) => {
                    setForm((prev) => ({ ...prev, work_mode: value as WorkMode }));
                    setWorkplaceError(null);
                  }}
                >
                  <SelectTrigger id="work_mode">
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
              <FormField label="Job location" htmlFor="work_location" required>
                <Input
                  id="work_location"
                  value={form.work_location}
                  onChange={(e) => {
                    setWorkplaceError(null);
                    set("work_location")(e);
                  }}
                />
              </FormField>
            </div>
          </FormSection>

          <Separator />

          <FormSection title="Hiring team">
            <p className="text-body">
              The four people responsible for this hire. Candidates never see
              them.
            </p>
            <HiringTeamFields
              value={form.hiring_team}
              onChange={(hiring_team) => {
                setTeamError(null);
                setForm((prev) => ({ ...prev, hiring_team }));
              }}
            />
            {teamError ? (
              <p role="alert" className="text-sm font-medium text-destructive">
                {teamError}
              </p>
            ) : null}
          </FormSection>

          <Separator />

          <FormSection
            title="Requisition"
            description="What was approved for this role. The Intelligence dashboard is calculated from it."
          >
            <RequisitionFields
              fields={requisitionFields}
              values={requisition}
              errors={requisitionErrors}
              onChange={(key, value) => {
                setRequisitionErrors(({ [key]: _gone, ...rest }) => rest);
                setRequisition((prev) => ({ ...prev, [key]: value }));
              }}
            />
          </FormSection>

          <Separator />

          <FormSection title="Job description">
            <FormField label="Skills" htmlFor="skills">
              <Input id="skills" value={form.skills} onChange={set("skills")} />
            </FormField>
            <FormField
              label="Main duties"
              htmlFor="duties"
              hint="Shown in the public job description. Keep private notes, leaders' inputs and pay limits out."
            >
              <Textarea
                id="duties"
                rows={3}
                value={duties}
                onChange={(e) => setDuties(e.target.value)}
              />
            </FormField>
            <Button
              type="button"
              variant="secondary"
              className="gap-2"
              onClick={() => void generate()}
              disabled={generating}
            >
              {generating ? <VivekiumAiMark size={16} thinking /> : <Sparkles className="h-4 w-4" />}
              {generating ? "Drafting" : hasJd ? "Draft again" : "Generate with AI"}
            </Button>
          </FormSection>

          {/* The read-only role type badge (directive Part 3 §7.1): shown the
              moment the AI draft lands, above the JD editor, right-aligned.
              No edit control exists, by rule. */}
          {classification ? (
            <div className="flex justify-end">
              <RoleTypeBadge
                classification={classification.role_classification}
                creditCost={classification.credit_cost_per_report}
              />
            </div>
          ) : null}

          {/* A template is not an AI draft, and the page says which it is
              for as long as the template text is what is on screen. */}
          {templateDraft ? (
            <div
              role="status"
              className="flex items-start gap-3 rounded-xl border border-amber-600 bg-amber-50 p-4 text-sm text-amber-950 dark:bg-amber-950/50 dark:text-amber-50"
            >
              <AlertTriangle
                className="mt-0.5 h-4 w-4 shrink-0 text-amber-600"
                aria-hidden="true"
              />
              <p>{TEMPLATE_DRAFT_NOTICE}</p>
            </div>
          ) : null}

          {/* The one JD document. Explicit Edit button, per the client. */}
          <JdEditor
            key={justDrafted ? "drafted" : "empty"}
            markdown={form.jd_markdown}
            initiallyEditing={justDrafted}
            onSave={(next) => {
              setForm((prev) => ({ ...prev, jd_markdown: next }));
              setJustDrafted(false);
              setTemplateDraft(false);
              toast({ title: "Job description saved" });
            }}
          />

          {/* Save is enabled only once there is a description to save. */}
          <div className="flex flex-wrap items-center gap-3">
            <Button
              type="button"
              disabled={busy || !hasJd}
              onClick={() => void saveDraft()}
              className="w-full sm:w-auto"
            >
              {busy ? "Saving" : "Save draft"}
            </Button>
            {hasJd ? null : (
              <p className="text-sm">
                Add a job description first. The draft needs one.
              </p>
            )}
          </div>
        </CardContent>
      </Card>

    </div>
  );
}
