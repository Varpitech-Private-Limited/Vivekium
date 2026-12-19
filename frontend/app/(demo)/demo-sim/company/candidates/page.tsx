"use client";

import * as React from "react";

import { Input } from "@/components/ui/input";
import { findCandidate } from "@/lib/demo-sim/actions";
import { workspace } from "@/lib/demo-sim/hiring";
import { useDemo } from "@/lib/demo-sim/store";
import { GRADES, STAGES } from "@/lib/demo-sim/types";
import { DemoPage } from "../../_components/demo-shell";
import { Funnel, Pipeline } from "../jobs/_parts/pipeline";
import { SELECT } from "../jobs/_parts/use-action";

const ANY = "Any";
const NONE = "Not assessed";

/** Everyone the company can act on, across all of its jobs. */
export default function CandidatesPage() {
  const state = useDemo();
  const { jobs } = workspace(state);
  const [query, setQuery] = React.useState("");
  const [job, setJob] = React.useState(ANY);
  const [stage, setStage] = React.useState(ANY);
  const [grade, setGrade] = React.useState(ANY);

  const all = state.applications.filter((item) => jobs.some((row) => row.id === item.jobId));
  const shown = all.filter((item) => {
    const profile = findCandidate(state, item.candidateId)?.profile;
    const text = `${profile?.name} ${profile?.headline} ${profile?.city} ${profile?.skills.join(" ")}`.toLowerCase();
    return (
      (job === ANY || item.jobId === job) &&
      (stage === ANY || item.stage === stage) &&
      (grade === ANY || (item.assessment.report?.overall ?? NONE) === grade) &&
      text.includes(query.trim().toLowerCase())
    );
  });

  return (
    <DemoPage title="Candidates" description="Everyone who applied, across all of your jobs. Open the analysis, write to people and move them forward.">
      <div className="space-y-6">
        <Funnel applications={all} />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Input type="search" aria-label="Search candidates" placeholder="Name, skill or city" value={query} onChange={(event) => setQuery(event.target.value)} />
          <select aria-label="Filter by job" className={SELECT} value={job} onChange={(event) => setJob(event.target.value)}>
            <option value={ANY}>All jobs</option>
            {jobs.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select>
          <select aria-label="Filter by stage" className={SELECT} value={stage} onChange={(event) => setStage(event.target.value)}>
            <option value={ANY}>All stages</option>
            {STAGES.map((item) => <option key={item}>{item}</option>)}
          </select>
          <select aria-label="Filter by overall analysis" className={SELECT} value={grade} onChange={(event) => setGrade(event.target.value)}>
            <option value={ANY}>Any overall analysis</option>
            {[...GRADES, NONE].map((item) => <option key={item}>{item}</option>)}
          </select>
        </div>
        <Pipeline
          applications={shown}
          showJob
          empty={all.length ? { title: "No candidates match", description: "Change the search or a filter." } : { title: "No candidates yet", description: "People appear here as soon as they apply to one of your jobs." }}
        />
      </div>
    </DemoPage>
  );
}
