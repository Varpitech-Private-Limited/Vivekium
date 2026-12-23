// What a matching run reads on one job, and the cycles the sample data starts
// with. Types only are imported, so `seed.ts` can use it while it loads.
import type { EvaluationCycle } from "./seed-hiring";
import type { WorkspaceExtras } from "./seed-workspace";
import type { DemoState } from "./types";

/** The inputs of one job, as text two moments can be compared by. */
export function evaluationInputs(s: DemoState, jobId: string): Record<string, string> {
  const job = s.jobs.find((item) => item.id === jobId);
  const setup = s.hiring.setups[jobId];
  if (!job || !setup) return {};
  const company = s.companies.find((item) => item.id === job.companyId);
  const workspace = s.workspaces.find((item) => item.companyId === job.companyId) as WorkspaceExtras | undefined;
  const { grade, outcomes, payMin, payMax, joinStay } = setup.analysis;
  return {
    company: JSON.stringify([company?.industry, company?.location, company?.about, workspace?.employeeBand]),
    job: JSON.stringify([job.title, job.department, job.jd]),
    skills: JSON.stringify(setup.skills),
    leadership: JSON.stringify(
      s.leadership
        .filter((item) => item.companyId === job.companyId && (item.department === null || item.department === job.department))
        .map((item) => [item.id, item.goals, item.requirements, item.ideal])
        .sort(),
    ),
    settings: JSON.stringify([grade, outcomes, payMin, payMax, joinStay]),
  };
}

/** A cycle of the job as it stands. */
export function cycleNow(s: DemoState, jobId: string, version: number, at: string): EvaluationCycle {
  const job = s.jobs.find((item) => item.id === jobId)!;
  const { skills, analysis, grade, reportingTo } = s.hiring.setups[jobId];
  const company = s.companies.find((item) => item.id === job.companyId)?.name ?? "";
  return { version, at, inputs: evaluationInputs(s, jobId), kept: structuredClone({ job, setup: { skills, analysis, grade, reportingTo }, company }) };
}

/** Cycles for the jobs already matched, each holding the applications its run
 *  read. On `changed` the leadership input was saved again after the run. */
export function seedCycles(state: DemoState, changed: string[] = []): DemoState {
  const { hiring } = state;
  hiring.cycles = {};
  hiring.matchedIn = {};
  for (const [jobId, at] of Object.entries(hiring.matchRuns ?? {})) {
    if (!hiring.setups[jobId] || !state.jobs.some((job) => job.id === jobId)) continue;
    const cycle = cycleNow(state, jobId, 1, at);
    if (changed.includes(jobId)) cycle.inputs.leadership = "as it was at the run";
    hiring.cycles[jobId] = [cycle];
    for (const app of state.applications) if (app.jobId === jobId && app.appliedAt <= at) hiring.matchedIn[app.id] = 1;
  }
  return state;
}
