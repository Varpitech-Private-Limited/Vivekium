"use client";

import * as React from "react";

import { Section } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { findCandidate } from "@/lib/demo-sim/actions";
import { act } from "@/lib/demo-sim/store";
import type { CandidateProfile, Education, Experience, Preferences, Project } from "@/lib/demo-sim/types";
import { DemoPage } from "../../_components/demo-shell";
import { RecordEditor, type RecordField } from "../../_components/record-editor";
import { ResumeCard } from "../../_components/resume-card";
import { useCandidate } from "../../_components/use-candidate";

type Personal = Pick<CandidateProfile, "name" | "headline" | "email" | "phone" | "city" | "summary">;

const PERSONAL: RecordField<keyof Personal>[] = [
  { key: "name", label: "Full name", required: true },
  { key: "headline", label: "What you do" },
  { key: "email", label: "Email", type: "email", required: true },
  { key: "phone", label: "Phone", type: "tel" },
  { key: "city", label: "City you live in", required: true },
  { key: "summary", label: "About you", type: "long" },
];
const EXPERIENCE: RecordField<keyof Experience>[] = [
  { key: "company", label: "Company", required: true },
  { key: "title", label: "Job title", required: true },
  { key: "from", label: "Started", required: true, hint: "For example, Apr 2022" },
  { key: "to", label: "Ended", required: true, hint: "Write Present if you still work here" },
  { key: "location", label: "Location" },
  { key: "work", label: "What you did", type: "long" },
];
const EDUCATION: RecordField<keyof Education>[] = [
  { key: "degree", label: "Qualification", required: true },
  { key: "school", label: "School or university", required: true },
  { key: "from", label: "Started" },
  { key: "to", label: "Finished" },
];
const PROJECTS: RecordField<keyof Project>[] = [
  { key: "name", label: "Project", required: true },
  { key: "role", label: "Your role" },
  { key: "link", label: "Where to see it" },
  { key: "about", label: "What it does", type: "long" },
];
const PREFERENCES: RecordField<keyof Preferences>[] = [
  { key: "currentSalary", label: "Current annual salary" },
  { key: "expectedSalary", label: "Expected annual salary" },
  { key: "noticePeriod", label: "Notice period", options: ["Immediately Available (0 days)", "Maximum of 15 Days", "Maximum of 30 Days", "Maximum of 45 Days", "Maximum of 60 Days", "Maximum of 90 Days"] },
  { key: "workMode", label: "Way of working", options: ["Office", "Hybrid", "Remote", "Any"] },
  { key: "shift", label: "Shift", options: ["Day shift", "Night shift", "Rotating", "Any"] },
  { key: "searchStatus", label: "Are you looking?", options: ["Actively looking", "Open to the right role", "Not looking"] },
  { key: "verification", label: "Willing to have past employment confirmed", options: ["Yes", "No"] },
];

export default function ProfilePage() {
  const { candidate } = useCandidate();
  const { profile } = candidate;

  const save = (change: Partial<CandidateProfile>) =>
    act((draft) => {
      const person = findCandidate(draft, candidate.id);
      if (!person) return;
      // Emails are kept by address, so a new address takes its mail with it.
      if (change.email && change.email !== person.profile.email) {
        draft.emails.forEach((email) => {
          if (email.to === person.profile.email) email.to = change.email as string;
        });
      }
      Object.assign(person.profile, change);
    });

  return (
    <DemoPage title="My Profile" description="Your details, your main resume, and the answers reused on every application.">
      <div className="mx-auto max-w-4xl space-y-6">
        <ResumeCard candidate={candidate} />
        <RecordEditor title="Personal details" fields={PERSONAL} rows={[profile]} onSave={([row]) => save(row)} />
        <RecordEditor title="Experience" fields={EXPERIENCE} rows={profile.experience} addLabel="Add a job" empty="No jobs added yet." onSave={(experience) => save({ experience })} />
        <RecordEditor title="Education" fields={EDUCATION} rows={profile.education} addLabel="Add a qualification" empty="No qualifications added yet." onSave={(education) => save({ education })} />
        <RecordEditor
          title="Skills"
          fields={[{ key: "skills", label: "Your skills", type: "long", hint: "Separate each skill with a comma" }]}
          rows={[{ skills: profile.skills.join(", ") }]}
          onSave={([row]) => save({ skills: row.skills.split(",").map((skill) => skill.trim()).filter(Boolean) })}
        />
        <RecordEditor title="Projects" fields={PROJECTS} rows={profile.projects} addLabel="Add a project" empty="No projects added yet." onSave={(projects) => save({ projects })} />
        <RecordEditor title="Preferences" description="What you are looking for next." fields={PREFERENCES} rows={[profile.preferences]} onSave={([preferences]) => save({ preferences })} />
        <Section title="Background verification" description="Started by a company after it has chosen you, and only with your consent.">
          {profile.experience.length === 0 ? (
            <p className="text-sm">Add your past jobs above. Your last two employers can then confirm them.</p>
          ) : (
            <ul className="divide-y divide-border text-sm">
              {profile.experience.slice(0, 2).map((job) => (
                <li key={`${job.company}-${job.from}`} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <span className="font-medium">{job.company}</span>
                  <Badge variant="muted">{profile.preferences.verification === "No" ? "You have not agreed" : "Not started"}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>
    </DemoPage>
  );
}
