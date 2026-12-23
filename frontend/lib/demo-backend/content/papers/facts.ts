// What a paper may take from the person and the company: lines of the resume,
// the technologies of the projects that were read, the duties of the job, and
// what the leaders and the hiring team want from it. A line that names a
// project, an employer or somebody's pay is never used.
import type { Application, DemoState } from "@/lib/demo-sim/types";
import { inputsFor } from "@/lib/demo-sim/hiring";
import { projectOut, projectsOf } from "../../project-reading";
import { mentionsPay } from "../../project-record";
import { sameSkill } from "./same";
import type { Library } from "./types";

export type FactKind = keyof Library["personal"];
export type Facts = Record<FactKind, string[]>;

const LONGEST = 140;
const lines = (text: string) => text.split(/\n+/);
const sentence = (text: string) => text.trim().replace(/[.;,]*$/, ".");

export function factsFor(state: DemoState, application: Application): Facts {
  const { job, setup } = inputsFor(state, application);
  const candidate = state.candidates.find((person) => person.id === application.candidateId);
  const required = [...setup.skills.must, ...setup.skills.nice, ...setup.skills.behavioural];
  const rows = candidate ? projectsOf(candidate) : [];
  const names = [...rows.map((row) => row.name), ...(candidate?.profile.experience ?? []).map((role) => role.company), candidate?.profile.name ?? ""]
    .map((name) => name.trim().toLowerCase())
    .filter(Boolean);
  const fit = (texts: string[]) =>
    [...new Set(texts.map((text) => text.trim()))].filter(
      (text) => text.length > 1 && text.length <= LONGEST && !mentionsPay(text) && !names.some((name) => text.toLowerCase().includes(name))
    );
  const leaders = state.leadership.filter((input) => input.companyId === job?.companyId && (!input.department || input.department === job?.department));
  const wishes = leaders.flatMap(({ goals, requirements, ideal, notUsed }) =>
    [goals, requirements, ideal].flatMap(lines).filter((line) => !notUsed.some(({ text }) => text === line.trim()))
  );
  return {
    background: fit(candidate?.profile.skills ?? []).filter((skill) => !required.some((name) => sameSkill(skill, name))),
    project: fit(rows.flatMap((row) => projectOut(row).understood?.technologies ?? [])),
    duty: fit(job?.jd.responsibilities ?? []).map(sentence),
    // A company's own wishes differ from job to job less than its outcomes do.
    goal: fit([...setup.analysis.outcomes, ...wishes]).map(sentence),
  };
}
