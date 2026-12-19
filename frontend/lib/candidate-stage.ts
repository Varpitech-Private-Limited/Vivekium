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

export type StageMark = "done" | "skipped" | "now" | "ahead";

/** How each stage stands. One that was passed over, as when an application
 *  closes early, is "skipped": it is never shown as done. */
export function stageMarks(current: CandidateStage, reached: readonly CandidateStage[]): StageMark[] {
  const at = CANDIDATE_STAGES.indexOf(current);
  return CANDIDATE_STAGES.map((stage, index) =>
    index === at ? "now" : index > at ? "ahead" : index === 0 || reached.includes(stage) ? "done" : "skipped",
  );
}
