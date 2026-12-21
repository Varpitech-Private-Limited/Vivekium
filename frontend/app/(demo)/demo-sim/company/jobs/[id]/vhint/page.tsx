"use client";

// The job's V-HINT settings, reviewed and then locked, and its analyses.
import * as React from "react";
import Link from "next/link";
import { BarChart3 } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { EmptyState, InlineError, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { RatingLabel } from "@/components/rating-label";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { joinStayBody, JoinStayFields, joinStayForm } from "@/components/vhint/join-stay-fields";
import { findCandidate } from "@/lib/demo-sim/actions";
import { draftOutcomes, missingForLock, saveAnalysis } from "@/lib/demo-sim/hiring";
import type { AnalysisSettings, JobSetup } from "@/lib/demo-sim/seed-hiring";
import { latency } from "@/lib/demo-sim/store";
import { PARAMETERS, type Job } from "@/lib/demo-sim/types";
import { holds } from "@/lib/demo-sim/workspace";
import { DemoPage } from "../../../../_components/demo-shell";
import { SELECT, useAction } from "../../_parts/use-action";
import { JobNotFound, useJob } from "../../_parts/use-job";

/** The levels the analysis settings use. Not the words an analysis is graded in. */
const JOB_LEVELS = ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"];
const WORK_MODES = ["Work from office", "Work from home", "Hybrid"];
const NUMBERS = ["one", "two", "three", "four", "five"];

export default function VHintJobPage() {
  const found = useJob();
  if (!found) return <JobNotFound />;
  const { state, me, job, setup } = found;
  const rows = state.applications.filter((item) => item.jobId === job.id && item.assessment.report);

  return (
    <DemoPage title="V-HINT Analysis" description={`${job.title}: what the analysis reads, and each candidate's result in words.`}>
      <div className="max-w-4xl space-y-6">
        <p className="text-sm"><Link className="font-medium underline underline-offset-4" href={`/demo-sim/company/jobs/${job.id}?tab=candidates`}>Back to the job</Link></p>
        <Section title="Candidates">
          {rows.length === 0 ? (
            <EmptyState icon={BarChart3} title="No V-HINT Analysis yet" description="One is written after a candidate finishes the assessment." />
          ) : (
            <ul className="space-y-3">
              {rows.map((row) => (
                <li key={row.id} className="space-y-1 rounded-lg border border-border p-4 text-sm">
                  <p className="flex flex-wrap items-center gap-2">
                    <Link className="font-semibold underline underline-offset-4" href={`/demo-sim/company/jobs/${job.id}/vhint/${row.id}`}>{findCandidate(state, row.candidateId)?.profile.name}</Link>
                    <RatingLabel label={row.assessment.report?.overall} />
                  </p>
                  <p>{PARAMETERS.map((name) => `${name}: ${row.assessment.report?.parameters[name].grade}`).join(", ")}</p>
                  {state.hiring.decisions[row.id] ? <p>Decision: {state.hiring.decisions[row.id].choice}</p> : null}
                </li>
              ))}
            </ul>
          )}
        </Section>
        {/* Saving or locking starts the fields again from what was kept. */}
        <SettingsCard key={JSON.stringify(setup.analysis)} job={job} setup={setup} mayEdit={holds(me, "edit_job_philosophy")} />
      </div>
    </DemoPage>
  );
}

function SettingsCard({ job, setup, mayEdit }: { job: Job; setup: JobSetup; mayEdit: boolean }) {
  const { busy, error, run } = useAction();
  const [draft, setDraft] = React.useState(setup.analysis);
  const [join, setJoin] = React.useState(() => joinStayForm(setup.analysis.joinStay));
  const [suggesting, setSuggesting] = React.useState(false);
  const { locked } = setup.analysis;
  const editable = mayEdit && !locked;
  const settings: AnalysisSettings = { ...draft, joinStay: joinStayBody(join) };
  const missing = missingForLock(settings);

  const text = (key: "payMin" | "payMax" | "joiningDays" | "location", label: string, type = "text") => (
    <FormField label={label} htmlFor={`vhint-${key}`}>
      <Input id={`vhint-${key}`} type={type} min={0} disabled={!editable} value={draft[key]} onChange={(event) => setDraft({ ...draft, [key]: event.target.value })} />
    </FormField>
  );
  const choose = (key: "grade" | "workMode", label: string, options: string[]) => (
    <FormField label={label} htmlFor={`vhint-${key}`}>
      <select id={`vhint-${key}`} className={SELECT} disabled={!editable} value={draft[key]} onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}>
        <option value="">Not set</option>
        {options.map((option) => <option key={option}>{option}</option>)}
      </select>
    </FormField>
  );
  const suggest = async (change: () => void) => {
    setSuggesting(true);
    await latency();
    await latency();
    change();
    setSuggesting(false);
  };

  return (
    <Section title={`Job settings: ${locked ? "Locked" : "Not locked"}`} description="Reviewed by the hiring manager, then locked so that every candidate is read in the same way." contentClassName="space-y-6">
      <ReadOnlyNotice canEdit={mayEdit} resource="the settings of this analysis" />
      {locked ? <p className="text-sm" role="status">These settings are locked. The lock cannot be removed.</p> : null}
      <div className="grid gap-4 sm:grid-cols-2">
        {choose("grade", "Job level", JOB_LEVELS)}
        {text("joiningDays", "Joining window (days)", "number")}
        {choose("workMode", "Work mode", WORK_MODES)}
        {text("location", "Work location")}
        {mayEdit ? text("payMin", "Lowest yearly pay (rupees)", "number") : null}
        {mayEdit ? text("payMax", "Highest yearly pay (rupees)", "number") : null}
      </div>
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold">Five performance outcomes</legend>
        {draft.outcomes.map((outcome, index) => (
          <Textarea
            key={index}
            rows={2}
            maxLength={200}
            aria-label={`Performance outcome ${NUMBERS[index]}`}
            disabled={!editable}
            value={outcome}
            onChange={(event) => setDraft({ ...draft, outcomes: draft.outcomes.map((old, at) => (at === index ? event.target.value : old)) })}
          />
        ))}
        {editable ? <Button variant="outline" size="sm" disabled={suggesting} onClick={() => void suggest(() => setDraft((now) => ({ ...now, outcomes: draftOutcomes(job) })))}>Suggest outcomes</Button> : null}
      </fieldset>
      <JoinStayFields
        draft={join}
        onChange={setJoin}
        canEdit={editable}
        busy={suggesting || busy !== null}
        onSuggest={editable ? () => void suggest(() => setJoin(joinStayForm({
          ...joinStayBody(join), stay_horizon_years: 3, needed_by_date: new Date(Date.now() + 90 * 86_400_000).toISOString().slice(0, 10), max_notice_days: 60, notice_buyout_allowed: false, decision_days_after_final_round: 5,
          role_offer: Object.fromEntries(Object.keys(join.offer).map((key) => [key, { level: "Partly", example: null }])),
        }))) : undefined}
      />
      <InlineError>{error}</InlineError>
      {editable ? (
        <div className="space-y-3">
          {missing.length ? <p className="text-sm">Before locking, fill in {missing.join(", ")}.</p> : null}
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy !== null} onClick={() => void run("save", "Settings saved", (state) => saveAnalysis(state, job.id, settings, false))}>{busy === "save" ? "Saving" : "Save"}</Button>
            <ConfirmButton
              variant="outline"
              destructive={false}
              disabled={busy !== null || missing.length > 0}
              title="Lock these settings?"
              description="The grade, the outcomes and the Join and Stay answers can no longer change. The lock cannot be removed."
              confirmLabel="Confirm and lock"
              onConfirm={() => void run("lock", "Settings locked", (state) => saveAnalysis(state, job.id, settings, true))}
            >
              Confirm and lock
            </ConfirmButton>
          </div>
        </div>
      ) : null}
    </Section>
  );
}
