"use client";

// The two sets of fields a new job and an existing one share.
import * as React from "react";

import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { workspace, type JobDetails } from "@/lib/demo-sim/hiring";
import { JOB_GRADES } from "@/lib/demo-sim/seed-hiring";
import { useDemo } from "@/lib/demo-sim/store";
import type { Job } from "@/lib/demo-sim/types";
import { departmentsOf } from "@/lib/demo-sim/workspace";
import { SELECT, toLines } from "./use-action";

const MODES: Job["mode"][] = ["Office", "Hybrid", "Remote"];
const PERIODS = ["Immediately", "Within one month", "Within three months", "Within six months"];
const NEEDED = { title: "a job title", department: "a department", location: "a location" } as const;
type Needed = keyof typeof NEEDED;

const missing = (details: JobDetails, key: Needed) => (details[key].trim() ? null : `Enter ${NEEDED[key]}.`);
export const detailsProblem = (details: JobDetails) => (Object.keys(NEEDED) as Needed[]).some((key) => missing(details, key));

export function JobDetailsFields({ details, onChange, checked }: { details: JobDetails; onChange: (next: JobDetails) => void; checked: boolean }) {
  const state = useDemo();
  // A job keeps its department after the company removes it from the list.
  const departments = [...new Set([...departmentsOf(state, workspace(state).company?.id ?? ""), details.department])].filter(Boolean);
  const text = (key: "title" | "location" | "reportingTo", label: string) => (
    <FormField label={label} htmlFor={`job-${key}`} required={key !== "reportingTo"} error={checked && key !== "reportingTo" ? missing(details, key) : null}>
      <Input id={`job-${key}`} maxLength={120} value={details[key]} onChange={(event) => onChange({ ...details, [key]: event.target.value })} />
    </FormField>
  );
  const choose = (key: "mode" | "grade" | "period", label: string, options: readonly string[]) => (
    <FormField label={label} htmlFor={`job-${key}`}>
      <select id={`job-${key}`} className={SELECT} value={details[key]} onChange={(event) => onChange({ ...details, [key]: event.target.value })}>
        {options.map((option) => <option key={option}>{option}</option>)}
      </select>
    </FormField>
  );
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {text("title", "Job title")}
      <FormField label="Department" htmlFor="job-department" required hint="Your Super Admin adds departments on the Departments and Staff page." error={checked ? missing(details, "department") : null}>
        <select id="job-department" className={SELECT} value={details.department} onChange={(event) => onChange({ ...details, department: event.target.value })}>
          <option value="" disabled>{departments.length ? "Choose a department" : "No departments yet"}</option>
          {departments.map((name) => <option key={name}>{name}</option>)}
        </select>
      </FormField>
      {text("location", "Location")}
      {choose("mode", "Way of working", MODES)}
      {choose("grade", "Job level", JOB_GRADES)}
      {choose("period", "Requirement period", PERIODS)}
      {text("reportingTo", "Reporting to")}
    </div>
  );
}

export function JdFields({ jd, onChange, checked }: { jd: Job["jd"]; onChange: (next: Job["jd"]) => void; checked: boolean }) {
  // Kept as typed, so a new line is not removed before anything is written on it.
  const [list, setList] = React.useState(jd.responsibilities.join("\n"));
  return (
    <div className="space-y-4">
      <FormField label="About this role" htmlFor="jd-description" required error={checked && !jd.description.trim() ? "Write what the role is for." : null}>
        <Textarea id="jd-description" rows={5} maxLength={4000} value={jd.description} onChange={(event) => onChange({ ...jd, description: event.target.value })} />
      </FormField>
      <FormField label="Responsibilities" htmlFor="jd-responsibilities" hint="One on each line.">
        <Textarea
          id="jd-responsibilities"
          rows={6}
          maxLength={4000}
          value={list}
          onChange={(event) => {
            setList(event.target.value);
            onChange({ ...jd, responsibilities: toLines(event.target.value) });
          }}
        />
      </FormField>
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Education" htmlFor="jd-education">
          <Input id="jd-education" maxLength={200} value={jd.education} onChange={(event) => onChange({ ...jd, education: event.target.value })} />
        </FormField>
        <FormField label="Experience" htmlFor="jd-experience">
          <Input id="jd-experience" maxLength={80} value={jd.experience_years} onChange={(event) => onChange({ ...jd, experience_years: event.target.value })} />
        </FormField>
      </div>
    </div>
  );
}
