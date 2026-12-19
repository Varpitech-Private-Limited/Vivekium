"use client";

import * as React from "react";

import { EmptyState, Section } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { findCandidate } from "@/lib/demo-sim/actions";
import { useDemo } from "@/lib/demo-sim/store";
import { STAGES } from "@/lib/demo-sim/types";
import { DemoPage } from "../_components/demo-shell";

/** The company's jobs and who is in each stage, read from the same data the candidate changes. */
export default function CompanyOverview() {
  const state = useDemo();
  const me = state.personas.find((persona) => persona.id === state.session.company);
  const company = state.companies.find((item) => item.name === me?.organisation);
  const jobs = state.jobs.filter((job) => job.companyId === company?.id);

  return (
    <DemoPage title={company?.name ?? "Company"} description={me ? `You are viewing as ${me.name}, ${me.role}. ${me.about}` : undefined}>
      <div className="space-y-6">
        {jobs.length === 0 ? <EmptyState title="No jobs yet" description="Jobs this company posts appear here with their applicants." /> : null}
        {jobs.map((job) => {
          const applicants = state.applications.filter((application) => application.jobId === job.id);
          return (
            <Section key={job.id} title={job.title} description={`${job.department}, ${job.location}`}>
              {applicants.length === 0 ? <p className="text-sm">No applicants yet.</p> : null}
              <ul className="divide-y divide-border">
                {[...applicants].sort((a, b) => STAGES.indexOf(b.stage) - STAGES.indexOf(a.stage)).map((application) => {
                  const person = findCandidate(state, application.candidateId);
                  return (
                    <li key={application.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                      <span><span className="block font-semibold">{person?.profile.name}</span>{person?.profile.headline || "Profile not finished"}</span>
                      <span className="flex flex-wrap items-center gap-2">
                        {application.assessment.report ? <span>Overall analysis: <strong>{application.assessment.report.overall}</strong></span> : null}
                        <Badge variant="brand">{application.outcome ?? application.stage}</Badge>
                      </span>
                    </li>
                  );
                })}
              </ul>
            </Section>
          );
        })}
      </div>
    </DemoPage>
  );
}
