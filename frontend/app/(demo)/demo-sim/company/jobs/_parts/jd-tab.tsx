"use client";

// The Job description tab: the JD, its details, the Skills, the posting as a
// candidate reads it, the one Publish action, and the internal SWOT.
import * as React from "react";
import { Lock, Pencil, Plus, Sparkles, X } from "lucide-react";

import { CompanySummary, JobDescriptionSummary } from "@/components/job-description";
import { DetailItem, InlineError, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { draftSkills, draftSwot, saveDetails, saveJd, saveSkills, saveSwot, type JobDetails } from "@/lib/demo-sim/hiring";
import { BUCKETS, SWOT, type Bucket, type JobSetup, type SwotKey } from "@/lib/demo-sim/seed-hiring";
import { latency } from "@/lib/demo-sim/store";
import type { Company, Job } from "@/lib/demo-sim/types";
import { holds, type StaffMember } from "@/lib/demo-sim/workspace";
import { detailsProblem, JdFields, JobDetailsFields } from "./job-fields";
import { PublishCard } from "./publish-card";
import { useAction } from "./use-action";

export interface JobProps {
  job: Job;
  setup: JobSetup;
  company: Company;
  me: StaffMember | undefined;
  /** Why the JD and skills can no longer change, or null while they can. */
  frozen: string | null;
}

export function JdTab({ onLeaders, ...props }: JobProps & { onLeaders: () => void }) {
  const { job, company, frozen } = props;
  return (
    <div className="space-y-6">
      {frozen ? (
        <div role="status" className="flex items-start gap-3 rounded-xl border border-border bg-secondary p-4 text-sm">
          <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold">This job is frozen</p>
            <p className="max-w-prose">{frozen}</p>
          </div>
        </div>
      ) : null}
      <JdCard {...props} />
      <DetailsCard {...props} />
      <SkillsCard {...props} />
      <Section title="Final Job Posting" description="Exactly what a candidate will read.">
        <JobDescriptionSummary jd={job.jd} />
        <div className="mt-8 border-t border-border pt-6">
          <CompanySummary
            job={{ company_name: company.name, company_about: company.about, company_industry: company.industry, company_culture: company.culture, company_benefits: company.benefits }}
          />
        </div>
      </Section>
      <PublishCard {...props} onLeaders={onLeaders} />
      <section aria-labelledby="hiring-intelligence" className="space-y-4 border-t border-border pt-8">
        <div className="space-y-1">
          <h2 id="hiring-intelligence" className="text-heading">Hiring intelligence (internal)</h2>
          <p className="max-w-prose text-sm">Candidates never see this section, and it can be edited at any time, including after the job is frozen.</p>
        </div>
        <SwotCard {...props} />
      </section>
    </div>
  );
}

function FormButtons({ busy, save, onCancel }: { busy: boolean; save: string; onCancel: () => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      <Button type="submit" disabled={busy}>{busy ? "Saving" : save}</Button>
      <Button type="button" variant="outline" disabled={busy} onClick={onCancel}>Cancel</Button>
    </div>
  );
}

function JdCard({ job, me, frozen }: JobProps) {
  const { busy, error, run } = useAction();
  const [draft, setDraft] = React.useState<Job["jd"] | null>(null);
  const [checked, setChecked] = React.useState(false);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!draft?.description.trim()) return;
    if (await run("jd", "Description saved", (state) => saveJd(state, job.id, draft))) setDraft(null);
  };

  return (
    <Section
      title="Job description"
      actions={holds(me, "edit_job_description") && !frozen && !draft ? <Button size="sm" variant="outline" onClick={() => setDraft(job.jd)}><Pencil aria-hidden="true" /> Edit description</Button> : null}
      contentClassName="space-y-4 text-sm"
    >
      {draft ? (
        <form onSubmit={save} noValidate className="space-y-4">
          <JdFields jd={draft} onChange={setDraft} checked={checked} />
          <InlineError>{error}</InlineError>
          <FormButtons busy={busy !== null} save="Save description" onCancel={() => setDraft(null)} />
        </form>
      ) : (
        <>
          {frozen ? null : <ReadOnlyNotice canEdit={holds(me, "edit_job_description")} resource="this job description" />}
          <JobDescriptionSummary jd={{ ...job.jd, skills: [] }} />
        </>
      )}
    </Section>
  );
}

function DetailsCard({ job, setup, me, frozen }: JobProps) {
  const { busy, error, run } = useAction();
  const [draft, setDraft] = React.useState<JobDetails | null>(null);
  const [checked, setChecked] = React.useState(false);
  const { title, department, location, mode } = job;
  const { grade, period, reportingTo } = setup;

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!draft || detailsProblem(draft)) return;
    if (await run("details", "Details saved", (state) => saveDetails(state, job.id, draft))) setDraft(null);
  };

  return (
    <Section
      title="Job details"
      description="The grade decides which assessment candidates receive."
      actions={
        holds(me, "edit_job_description") && !frozen && !draft ? (
          <Button size="sm" variant="outline" onClick={() => setDraft({ title, department, location, mode, grade, period, reportingTo })}><Pencil aria-hidden="true" /> Edit details</Button>
        ) : null
      }
    >
      {draft ? (
        <form onSubmit={save} noValidate className="space-y-4">
          <JobDetailsFields details={draft} onChange={setDraft} checked={checked} />
          <InlineError>{error}</InlineError>
          <FormButtons busy={busy !== null} save="Save details" onCancel={() => setDraft(null)} />
        </form>
      ) : (
        <dl className="grid gap-5 sm:grid-cols-3">
          <DetailItem label="Department">{department}</DetailItem>
          <DetailItem label="Location">{location}, {mode.toLowerCase()}</DetailItem>
          <DetailItem label="Grade">{grade}</DetailItem>
          <DetailItem label="Reporting to">{reportingTo || "Not set"}</DetailItem>
          <DetailItem label="Experience">{job.jd.experience_years || "Not set"}</DetailItem>
          <DetailItem label="Requirement period">{period}</DetailItem>
        </dl>
      )}
    </Section>
  );
}

const BUCKET_HINT: Record<Bucket, string> = {
  must: "The role cannot be performed without these.",
  nice: "Helpful, but not disqualifying.",
  behavioural: "Observable workplace behaviours the role demands.",
};
const MOST = 5;

function SkillsCard({ job, setup, me, frozen }: JobProps) {
  const { busy, error, run } = useAction();
  const [draft, setDraft] = React.useState<JobSetup["skills"] | null>(null);
  const [drafting, setDrafting] = React.useState(false);
  const skills = draft ?? setup.skills;
  const editable = holds(me, "edit_must_have_skills") && !frozen;
  const empty = Object.values(skills).every((list) => list.length === 0);

  const suggest = async () => {
    setDrafting(true);
    await latency();
    await latency();
    setDraft(draftSkills(job));
    setDrafting(false);
  };

  return (
    <Section
      title="Skills"
      description="What every candidate on this job is assessed against. At most five in each list."
      actions={
        editable ? (
          <Button size="sm" variant="outline" disabled={drafting} onClick={() => void suggest()}>
            <Sparkles aria-hidden="true" /> {drafting ? "Drafting the skills" : empty ? "Draft skills" : "Draft again"}
          </Button>
        ) : null
      }
      contentClassName="space-y-6 text-sm"
    >
      <p role="status">
        {frozen
          ? "Frozen. These skills can no longer change."
          : draft
            ? "You have changes that are not saved."
            : setup.skillsSaved
              ? "Saved. Every candidate on this job is assessed against these skills."
              : "Not saved yet. The job cannot be published until the skills are saved."}
      </p>
      {frozen ? null : <ReadOnlyNotice canEdit={holds(me, "edit_must_have_skills")} resource="the skills for this job" />}
      <div className="grid gap-6 lg:grid-cols-3">
        {(Object.keys(BUCKETS) as Bucket[]).map((bucket) => (
          <SkillList key={bucket} bucket={bucket} skills={skills[bucket]} editable={editable} onChange={(list) => setDraft({ ...skills, [bucket]: list })} />
        ))}
      </div>
      <InlineError>{error}</InlineError>
      {editable ? (
        <div className="flex flex-wrap gap-2">
          <Button
            disabled={busy !== null || (!draft && setup.skillsSaved)}
            onClick={() => void run("skills", "Skills saved", (state) => saveSkills(state, job.id, skills)).then((saved) => saved && setDraft(null))}
          >
            {busy ? "Saving" : "Save skills"}
          </Button>
          {draft ? <Button variant="outline" disabled={busy !== null} onClick={() => setDraft(null)}>Discard changes</Button> : null}
        </div>
      ) : null}
    </Section>
  );
}

function SkillList({ bucket, skills, editable, onChange }: { bucket: Bucket; skills: string[]; editable: boolean; onChange: (skills: string[]) => void }) {
  const [text, setText] = React.useState("");
  const label = BUCKETS[bucket];
  const name = text.trim();
  const repeated = skills.some((skill) => skill.toLowerCase() === name.toLowerCase());

  const add = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name || repeated) return;
    onChange([...skills, name]);
    setText("");
  };

  return (
    <section aria-labelledby={`skills-${bucket}`} className="space-y-3">
      <div>
        <h3 id={`skills-${bucket}`} className="font-semibold">{label}</h3>
        <p>{BUCKET_HINT[bucket]}</p>
      </div>
      {skills.length === 0 ? <p>None yet.</p> : null}
      <ul className="space-y-2">
        {skills.map((skill) => (
          <li key={skill} className="flex min-h-11 items-center justify-between gap-2 rounded-lg border border-border px-3 py-1">
            <span className="min-w-0 break-words font-medium">{skill}</span>
            {editable ? (
              <Button size="icon" variant="ghost" className="shrink-0" aria-label={`Remove ${skill} from ${label}`} onClick={() => onChange(skills.filter((item) => item !== skill))}>
                <X className="h-4 w-4" aria-hidden="true" />
              </Button>
            ) : null}
          </li>
        ))}
      </ul>
      {editable && skills.length < MOST ? (
        <form onSubmit={add} className="space-y-1.5">
          <div className="flex gap-2">
            <Input aria-label={`Add to ${label}`} maxLength={60} value={text} onChange={(event) => setText(event.target.value)} />
            <Button type="submit" size="icon" variant="outline" className="shrink-0" disabled={!name || repeated} aria-label={`Add this skill to ${label}`}>
              <Plus className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
          {name && repeated ? <InlineError>That one is on the list.</InlineError> : null}
        </form>
      ) : null}
    </section>
  );
}

const SWOT_HINT: Record<SwotKey, string> = {
  strengths: "What gives this role an advantage in the market.",
  weaknesses: "What makes this role harder to fill, or harder to succeed in.",
  opportunities: "What the recruitment team can act on to reach more people.",
  threats: "What could stall this hire or cost you the candidate.",
};
const SWOT_KEYS = Object.keys(SWOT) as SwotKey[];

function SwotCard({ job, setup, me }: JobProps) {
  const { busy, error, run } = useAction();
  const [draft, setDraft] = React.useState<JobSetup["swot"] | null>(null);
  const [drafting, setDrafting] = React.useState(false);
  const swot = draft ?? setup.swot;
  const editable = holds(me, "edit_swot");

  const generate = async (keys: SwotKey[]) => {
    setDrafting(true);
    await latency();
    await latency();
    const next = draftSwot(job, setup);
    setDraft((current) => ({ ...(current ?? setup.swot), ...Object.fromEntries(keys.map((key) => [key, next[key]])) }));
    setDrafting(false);
  };

  return (
    <Section
      title="SWOT analysis"
      description="Drafted from the JD, then edited by your team."
      actions={
        editable ? (
          <Button size="sm" variant="outline" disabled={drafting} onClick={() => void generate(SWOT_KEYS)}>
            <Sparkles aria-hidden="true" /> {drafting ? "Generating" : "Generate with AI"}
          </Button>
        ) : null
      }
      contentClassName="space-y-5"
    >
      <ReadOnlyNotice canEdit={editable} resource="this SWOT" />
      <div className="grid gap-5 lg:grid-cols-2">
        {SWOT_KEYS.map((key) =>
          editable ? (
            <div key={key} className="space-y-2">
              <FormField label={SWOT[key]} htmlFor={`swot-${key}`} hint={SWOT_HINT[key]}>
                <Textarea id={`swot-${key}`} rows={4} maxLength={2000} disabled={drafting} value={swot[key]} onChange={(event) => setDraft({ ...swot, [key]: event.target.value })} />
              </FormField>
              <Button size="sm" variant="ghost" disabled={drafting} aria-label={`Generate ${SWOT[key]} with AI`} onClick={() => void generate([key])}>Generate this part</Button>
            </div>
          ) : (
            <div key={key} className="text-sm">
              <h3 className="font-semibold">{SWOT[key]}</h3>
              <p className="whitespace-pre-line">{swot[key] || "Nothing written yet."}</p>
            </div>
          ),
        )}
      </div>
      <InlineError>{error}</InlineError>
      {editable ? (
        <Button
          disabled={busy !== null || !draft}
          onClick={() => void run("swot", "SWOT saved", (state) => saveSwot(state, job.id, swot)).then((saved) => saved && setDraft(null))}
        >
          {busy ? "Saving" : "Save SWOT Analysis"}
        </Button>
      ) : null}
    </Section>
  );
}
