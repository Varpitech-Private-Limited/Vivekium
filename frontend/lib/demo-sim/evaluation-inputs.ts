// What a matching run reads on one job, and the cycles the sample data starts
// with. Types only are imported, so `seed.ts` can use it while it loads.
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

/** Cycles for the jobs the sample data already matched. On `changed` the
 *  leadership input was saved again after the run. */
export function seedCycles(state: DemoState, changed: string[]): DemoState {
  for (const [jobId, at] of Object.entries(state.hiring.matchRuns ?? {})) {
    const inputs = evaluationInputs(state, jobId);
    if (changed.includes(jobId)) inputs.leadership = "as it was at the run";
    (state.hiring.cycles ??= {})[jobId] = { version: 1, at, inputs };
  }
  return state;
}
