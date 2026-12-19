// Counts for the company dashboard, read from the same applications the
// candidate and hiring pages change.
import { currentJobs } from "./hiring";
import type { DemoState } from "./types";

export interface JobVolumes {
  id: string;
  title: string;
  applied: number;
  invited: number;
  deciding: number;
  selected: number;
}

/** For the person viewing the workspace. */
export const jobVolumes = (s: DemoState): JobVolumes[] =>
  currentJobs(s).map((job) => {
    const people = s.applications.filter((item) => item.jobId === job.id);
    return {
      id: job.id,
      title: job.title,
      applied: people.length,
      invited: people.filter((item) => item.assessment.status !== "not invited").length,
      deciding: people.filter((item) => item.stage === "Decision").length,
      selected: people.filter((item) => item.outcome === "Selected").length,
    };
  });
