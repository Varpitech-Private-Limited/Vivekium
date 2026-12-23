// What a candidate's projects show for the skills of a job, by the product's
// rule (services/projects/skills.py): a lookup of what was found in the files.
// It can explain a skill or support it. A candidate with no project, or with
// none that bears on a skill, gets nothing here, and that means nothing: no
// caller may lower a grade for it.
import type { Evidence } from "@/lib/vhint-report";
import { SAYS } from "./project-files";
import { projectOut, type ProjectRow } from "./project-reading";
import { IN_USE, mentionsPay, opened, speaksForThem, type Unit } from "./project-record";
import tables from "./project-tables.json";

/** One finding that bears on one skill; the shape of `project_evidence_for_skills`. */
export interface ProjectEvidence {
  skill: string;
  project_id: string;
  /** The candidate's own name for it: for a person to read, never to group by. */
  project: string;
  statement: string;
  path: string;
  /** What the history shows about who did the work. */
  contribution: string | null;
  ownership_claim: string;
}

const EACH = 4;

// ── Whether a text bears on a skill (services/hiring/ontology.py) ───────────

const normal = (text: string) => text.trim().toLowerCase().replace(/[\s_\-/]+/g, " ");
const alike = (term: string) => new Set([term, ...tables.skill_groups.filter((group) => group.includes(term)).flat()]);
const holds = (text: string, term: string) => new RegExp(`(?<![a-z0-9])${term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![a-z0-9])`).test(text);

function matches(wanted: string, text: string): boolean {
  const [term, within] = [normal(wanted), normal(text)];
  if (!term || !within) return false;
  const named = (word: string) => [...alike(word)].some((same) => holds(within, same));
  const words = term.split(" ").filter((word) => word && !tables.skill_noise.includes(word));
  return named(term) || (words.length > 0 && words.every(named));
}

/** Files show "cash flow" and never "modelling", so a skill is also looked up without its activity words. */
function bearsOn(skill: string, unit: Unit): boolean {
  if (unit.unit_type === "technology" && matches(unit.statement.replace(IN_USE, ""), skill)) return true;
  const text = opened([unit.statement, ...(unit.names ?? []), unit.excerpt ?? ""].join(" . "));
  const subject = normal(skill).split(" ").filter((word) => !tables.skill_activity.includes(word)).join(" ");
  return matches(skill, text) || (subject !== "" && matches(subject, text));
}

/** The findings of a project; a prepared one holds only what its record shows. */
const unitsOf = ({ live, reading }: ProjectRow): Unit[] =>
  live?.units ?? [
    ...reading.technologies.map((name) => ({ unit_type: "technology", statement: name + IN_USE, source_path: "" })),
    ...reading.findings.map(({ kind, statement, names, path, location }) => ({ unit_type: kind, statement, names, source_path: path, source_detail: location ?? undefined })),
  ];

/** Every project already read, and by `before` when that is given, against each skill in turn. */
export function projectEvidenceForSkills(rows: ProjectRow[], skills: string[], before = Infinity): ProjectEvidence[] {
  const ready = rows.filter((row) => {
    const { understood, processed_at } = projectOut(row);
    return understood && Date.parse(processed_at!) <= before;
  });
  return skills.flatMap((skill) =>
    ready.flatMap((row) =>
      unitsOf(row)
        .filter((unit) => bearsOn(skill, unit))
        .map((unit) => ({
          skill,
          project_id: row.id,
          project: row.name,
          // A heading or a passage is the candidate's own prose, so only what it is gets said.
          statement: unit.names?.length && !tables.prose.includes(unit.statement) ? `${unit.statement}: ${unit.names.join(", ")}` : unit.statement,
          path: [unit.source_path, unit.source_detail].filter(Boolean).join(", "),
          contribution: row.reading.contribution,
          ownership_claim: SAYS.ownership,
        }))
        .filter(({ statement }) => !mentionsPay(statement) && !mentionsPay(opened(statement)))
        .slice(0, EACH),
    ),
  );
}

/** The skills a project may lift from "not shown" to "some": never for work whose history names only others, nor for a copy. */
export const liftedBy = (evidence: ProjectEvidence[]): string[] => [
  ...new Set(evidence.filter((item) => speaksForThem(item.contribution)).map((item) => item.skill)),
];

/** A name or a finding the report may not repeat: it states a score or a place on the paper. */
const UNFIT = /[%\u2014]|\b(score|percent|percentile|rating)|\d\s*(\/|out of)\s*\d|\b(question|option)\s+\w\b/i;

/** The rows of the report for one skill: what the files show, then the claim that the work is theirs. */
export function projectRows(evidence: ProjectEvidence[], skill: string): Evidence[] {
  const about = evidence.filter((item) => item.skill === skill);
  return [...new Set(about.map((item) => item.project_id))].slice(0, 2).flatMap((id) => {
    const items = about.filter((item) => item.project_id === id);
    const [{ project, contribution, ownership_claim }] = items;
    const name = UNFIT.test(project) ? "A project" : `The project "${project.replace(/"/g, "'")}"`;
    const shown = [...new Set(items.map((item) => item.statement))].filter((text) => !UNFIT.test(text)).slice(0, 3);
    const place = items.map((item) => item.path).find((path) => path && !UNFIT.test(path));
    return [
      { source: "Project", status: "Document-supported", text: `${name}: ${shown.join("; ") || `its files bear on ${skill}`}.${place ? ` Read in ${place}.` : ""} ${contribution ?? ""}`.trim() },
      { source: "Project", status: "Candidate-reported", text: `${name}: ${ownership_claim}` },
    ] satisfies Evidence[];
  });
}
