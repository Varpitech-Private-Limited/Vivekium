"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export const TEAM_ROLES = [
  {
    id: "leaders",
    label: "CEO and business heads",
    before:
      "You meet candidates with little more than a CV and a recruiter's summary, and the opening interview is spent finding out who the person is.",
    after:
      "For a candidate who has completed the assessment, you can read a V-HINT Analysis before the meeting. You know how the candidate matches where the business is heading, what they are likely to deliver, and which questions are worth your time.",
  },
  {
    id: "hr",
    label: "CHRO and HR leaders",
    before:
      "Each function fills roles its own way, evidence is scattered across emails and spreadsheets, and an appointment that goes wrong is hard to explain afterwards.",
    after:
      "Every role across the company is assessed on the same four parameters. Once a job's V-HINT settings are locked, each completed assessment leads to a V-HINT Analysis, and background verification status is in the same place.",
  },
  {
    id: "managers",
    label: "Hiring managers",
    before:
      "You sit through interviews with candidates who were never right for the role, and you have to defend a choice built on impressions.",
    after:
      "You define what the role needs once, confirm it, and then meet candidates who already match it, with the facts for the decision in front of you.",
  },
  {
    id: "recruiters",
    label: "Recruiters",
    before:
      "You spend most of the week reading CVs, scheduling screening calls and chasing feedback, with little time left for the candidates who matter.",
    after:
      "Resumes are matched to the job description, and you can read a V-HINT Analysis for candidates who have completed the assessment. You spend your time with the strongest candidates and on moving offers forward.",
  },
] as const;

/** One panel per role in the team: their week without and with Vivekium. */
export function TeamTabs() {
  return (
    <Tabs defaultValue={TEAM_ROLES[0].id} className="mt-12">
      <TabsList
        aria-label="Roles in your team"
        className="h-auto w-full flex-wrap justify-start gap-1 rounded-xl border border-border bg-canvas p-1"
      >
        {TEAM_ROLES.map((role) => (
          <TabsTrigger
            key={role.id}
            value={role.id}
            className="min-h-11 whitespace-normal rounded-lg px-4 text-base text-ink data-[state=active]:bg-ink data-[state=active]:text-canvas"
          >
            {role.label}
          </TabsTrigger>
        ))}
      </TabsList>
      {TEAM_ROLES.map((role) => (
        <TabsContent
          key={role.id}
          value={role.id}
          forceMount
          data-reveal
          className="mt-8 data-[state=inactive]:hidden"
        >
          <dl className="grid gap-8 md:grid-cols-2 md:gap-16">
            <div className="border-t border-border pt-6">
              <dt className="font-display text-subheading text-ink">Without Vivekium</dt>
              <dd className="mt-3 text-prose-lg text-ink">{role.before}</dd>
            </div>
            <div className="border-t-2 border-teal-600 pt-6">
              <dt className="font-display text-subheading text-ink">With Vivekium</dt>
              <dd className="mt-3 text-prose-lg text-ink">{role.after}</dd>
            </div>
          </dl>
        </TabsContent>
      ))}
    </Tabs>
  );
}
