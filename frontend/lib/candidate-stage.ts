/**
 * The five stages a CANDIDATE sees, and the one place a pipeline status is
 * mapped to one of them. The hiring team keeps the detailed statuses.
 */
export const CANDIDATE_STAGES = [
  "Applied",
  "In process",
  "Action needed",
  "Decision",
  "Closed",
] as const;
export type CandidateStage = (typeof CANDIDATE_STAGES)[number];

/** Every value of the backend's `PipelineStatus` (pinned by the test). */
export const STAGE_BY_STATUS: Record<string, CandidateStage> = {
  sourced: "Applied",
  applied: "Applied",
  assessment_invited: "Action needed",
  assessment_in_progress: "Action needed",
  assessment_completed: "In process",
  shortlisted: "In process",
  interview_scheduled: "Action needed",
  interview_completed: "In process",
  hold: "In process",
  offer_extended: "Decision",
  offered: "Decision",
  joined: "Closed",
  rejected: "Closed",
};

/** A status this build does not know yet reads "Applied": true of every
 *  application, and it promises nothing. */
export function candidateStage(status: string): CandidateStage {
  return STAGE_BY_STATUS[status] ?? "Applied";
}
