"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";

import { InlineError, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { createJob, draftJd, workspace, type JobDetails } from "@/lib/demo-sim/hiring";
import { JOB_GRADES } from "@/lib/demo-sim/seed-hiring";
import { latency, useDemo } from "@/lib/demo-sim/store";
import type { Job } from "@/lib/demo-sim/types";
import { holds } from "@/lib/demo-sim/workspace";
import { DemoPage } from "../../../_components/demo-shell";
import { detailsProblem, JdFields, JobDetailsFields } from "../_parts/job-fields";
import { useAction } from "../_parts/use-action";

const START: JobDetails = { title: "", department: "", location: "", mode: "Hybrid", grade: JOB_GRADES[0], period: "Within three months", reportingTo: "" };
const EMPTY: Job["jd"] = { description: "", responsibilities: [], education: "", experience_years: "", skills: [] };

/** Details, a JD drafted from a short brief, then edited and saved. */
export default function NewJobPage() {
  const { me } = workspace(useDemo());
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [details, setDetails] = React.useState(START);
  const [skills, setSkills] = React.useState("");
  const [experience, setExperience] = React.useState("");
  const [brief, setBrief] = React.useState("");
  const [jd, setJd] = React.useState(EMPTY);
  const [drafts, setDrafts] = React.useState(0);
  const [step, setStep] = React.useState<string | null>(null);
  const [checked, setChecked] = React.useState(false);

  const list = [...new Set(skills.split(/[,\n]/).map((skill) => skill.trim()).filter(Boolean))].slice(0, 5);
  const noSkills = checked && list.length === 0;

  const generate = async () => {
    setChecked(true);
    if (detailsProblem(details) || list.length === 0) return;
    setStep("Reading your brief");
    await latency();
    setStep("Writing the description");
    await latency();
    setJd(draftJd(details, list, brief, experience.trim()));
    setDrafts(drafts + 1);
    setStep(null);
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (detailsProblem(details) || list.length === 0 || !jd.description.trim()) return;
    let id = "";
    const saved = await run("save", "Draft saved", (draft) => {
      id = createJob(draft, details, { ...jd, skills: list, experience_years: jd.experience_years || experience.trim() || "Open" });
    });
    if (saved) router.push(`/demo-sim/company/jobs/${id}`);
  };

  return (
    <DemoPage title="Create a job" description="Draft the description, edit it and save the draft. The SWOT, the skills, the leaders and publishing follow on the job page.">
      {holds(me, "create_job") ? (
        <form onSubmit={save} noValidate className="max-w-4xl space-y-6">
          <Section title="Position"><JobDetailsFields details={details} onChange={setDetails} checked={checked} /></Section>
          <Section title="Draft with AI" description="Give the skills and a short brief. The draft is written for you, then you edit it. In this demo it is put together from your own words." contentClassName="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField label="Skills" htmlFor="new-skills" required hint="Up to five, separated by commas." error={noSkills ? "Enter at least one skill." : null}>
                <Input id="new-skills" value={skills} maxLength={300} onChange={(event) => setSkills(event.target.value)} />
              </FormField>
              <FormField label="Years of experience" htmlFor="new-experience" hint="For example, 4 to 8 years.">
                <Input id="new-experience" value={experience} maxLength={60} onChange={(event) => setExperience(event.target.value)} />
              </FormField>
            </div>
            <FormField label="Brief" htmlFor="new-brief" hint="One or two sentences on what this person will own.">
              <Textarea id="new-brief" rows={3} maxLength={1000} value={brief} onChange={(event) => setBrief(event.target.value)} />
            </FormField>
            <div className="flex flex-wrap items-center gap-3">
              <Button type="button" variant="outline" disabled={step !== null} onClick={() => void generate()}><Sparkles aria-hidden="true" /> {step ? "Drafting" : drafts ? "Draft again" : "Generate with AI"}</Button>
              <p role="status" className="text-sm">{step ?? (drafts ? "Draft ready. Read it and change anything that is wrong." : "")}</p>
            </div>
          </Section>
          {/* A fresh draft replaces what the fields hold. */}
          <Section title="Job description" description="Write it yourself or edit the draft."><JdFields key={drafts} jd={jd} onChange={setJd} checked={checked} /></Section>
          <InlineError>{checked && (detailsProblem(details) || noSkills || !jd.description.trim()) ? "Some answers above are missing." : error}</InlineError>
          <Button type="submit" size="lg" disabled={busy !== null || step !== null}>{busy ? "Saving" : "Save draft"}</Button>
        </form>
      ) : (
        <ReadOnlyNotice canEdit={false} resource="this company's jobs" />
      )}
    </DemoPage>
  );
}
