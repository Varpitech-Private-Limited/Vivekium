import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { CANDIDATE_STAGES, STAGE_BY_STATUS, candidateStage } from "./candidate-stage";

/** The backend enum itself, so a status added there fails here. */
function backendStatuses(): string[] {
  const source = readFileSync(
    join(__dirname, "../../backend/app/models/enums.py"),
    "utf-8",
  );
  const body = source.split("class PipelineStatus(")[1].split(/\nclass /)[0];
  return [...body.matchAll(/^ {4}\w+ = "(\w+)"/gm)].map((match) => match[1]);
}

describe("candidate stages", () => {
  it("maps exactly the statuses the backend stores", () => {
    const statuses = backendStatuses();
    expect(statuses).toHaveLength(13);
    expect(Object.keys(STAGE_BY_STATUS).sort()).toEqual([...statuses].sort());
  });

  it("uses the five stages and no other, and each one is reachable", () => {
    expect(CANDIDATE_STAGES).toEqual([
      "Applied",
      "In process",
      "Action needed",
      "Decision",
      "Closed",
    ]);
    expect(new Set(Object.values(STAGE_BY_STATUS))).toEqual(new Set(CANDIDATE_STAGES));
  });

  it.each([
    ["sourced", "Applied"],
    ["applied", "Applied"],
    ["assessment_invited", "Action needed"],
    ["assessment_in_progress", "Action needed"],
    ["assessment_completed", "In process"],
    ["shortlisted", "In process"],
    ["interview_scheduled", "Action needed"],
    ["interview_completed", "In process"],
    ["hold", "In process"],
    ["offer_extended", "Decision"],
    ["offered", "Decision"],
    ["joined", "Closed"],
    ["rejected", "Closed"],
  ])("%s reads as %s", (status, stage) => {
    expect(candidateStage(status)).toBe(stage);
  });

  it("claims nothing for a status it does not know", () => {
    expect(candidateStage("brand_new_status")).toBe("Applied");
  });
});
