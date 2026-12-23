// What the product's model writes about a project (services/projects/
// ai_reasoning.py), composed here from the record alone: every sentence is
// built around one finding, so it names only a file, a technology or a name
// that was read, or something that was looked for and not found.
// shortcut: the candidate's own claims are not weighed one by one, which needs
// a reader of prose; add claim_assessments if the demo ever has a model.
import type { ProjectUnderstood } from "@/components/project-understood";
import { SAYS } from "./project-files";
import { mentionsPay, screened } from "./project-record";

type Found = ProjectUnderstood["findings"][number];

export interface Interpretation {
  summary: string | null;
  capabilities: string[];
  synthesis: string | null;
  validation_areas: string[];
  evidence_strength: "Strong" | "Moderate" | "Limited" | "Insufficient";
}

/** For each kind of finding, what the work does and what to ask about it, the most telling first.
 *  `$n` is its names and `$p` its file; a part in [ ] is left out when it has no names. */
const TOLD: [about: RegExp, does: string, ask: string][] = [
  [/^REST API endpoints$/, "answers requests at $n", "Ask what $p does when a request is wrong or comes twice."],
  [/^Machine learning model training$/, "trains a machine learning model", "Ask how the model in $p was tested on data it had not seen."],
  [/^Statistical analysis$/, "tests a question with statistics", "Ask why the method in $p fits the data, and what would have changed the conclusion."],
  [/^Numerical simulation$/, "simulates how a system behaves", "Ask how the simulation in $p was compared with a measurement."],
  [/^Clocked digital logic$/, "describes clocked digital logic", "Ask how the timing in $p was checked."],
  [/^Sensor or device control$/, "controls a sensor or a device", "Ask how the code in $p was tried on a real device."],
  [/^Machine tool movements$/, "moves a machine tool", "Ask how the movements in $p were checked before the first cut."],
  [/^Cloud infrastructure/, "sets up cloud infrastructure[: $n]", "Ask what the setup in $p costs to run and how it is taken down."],
  [/^Kubernetes/, "deploys on Kubernetes", "Ask how a bad release made from $p is taken back."],
  [/^Several services/, "runs several services together[: $n]", "Ask what a user would notice if one of the services in $p stopped."],
  [/^Spreadsheet formulas$/, "calculates with $n", "Ask them to follow one result in $p back to the figures it comes from."],
  [/^Pivot tables$|^Spreadsheet charts$/, "sums up figures for a reader", "Ask which decision the summary in $p was made for."],
  [/^Business process model$/, "models the steps $n", "Ask what the people who do the steps in $p said about the model."],
  [/^Parts in|^3D model objects|^Solid named/, "models $n in 3D", "Ask which load, fit or material decided the shape in $p."],
  [/^Assembly of/, "puts several parts together in 3D", "Ask how the fit between the parts in $p was checked."],
  [/^3D model/, "models a part in 3D", "Ask which load, fit or material decided the shape in $p."],
  [/^Building model elements/, "models a building with $n", "Ask how the model in $p was checked against the site."],
  [/^Building/, "models a building", "Ask how the model in $p was checked against the site."],
  [/^Drawing layers/, "draws the layers $n", "Ask what a workshop or a site would still need beside the drawing in $p."],
  [/^Drawing/, "makes a technical drawing", "Ask what a workshop or a site would still need beside the drawing in $p."],
  [/^Circuit components/, "designs a circuit with $n", "Ask why the main parts in $p were chosen and how the board was tested."],
  [/^Map data$/, "places $n on a map", "Ask how the places in $p were measured."],
  [/^Database queries$/, "reads or writes a database", "Ask how the queries in $p would hold up with far more records."],
  [/^Data cleaning/, "cleans and reshapes data", "Ask what was wrong with the data before the steps in $p, and how that was found."],
  [/^Sign-in or access/, "deals with sign-in or access", "Ask how the code in $p decides who may see what."],
  [/^Calls to another service/, "calls another service", "Ask what the code in $p does when the other service does not answer."],
  [/^Asynchronous or parallel/, "does work at the same time or without waiting", "Ask what can go wrong when the work in $p overlaps."],
  [/^Input validation$/, "checks what it is given", "Ask which wrong input the checks in $p were written for."],
  [/ source code$/, "defines $n", "Ask them to explain the choices behind $n in $p, and what they would write differently now."],
  [/^REST API description$/, "describes an API for $n", "Ask who the API described in $p is for."],
  [/^Continuous integration/, "runs automated steps[ named $n]", "Ask what the automated steps in $p have caught so far."],
  [/^Error handling$/, "handles errors", "Ask which failure the error handling in $p has caught in use."],
  [/^Spreadsheet sheet$/, "keeps a sheet with $n", "Ask where the figures in $p come from and who checks them."],
  [/^Data table$/, "holds data on $n", "Ask how the data in $p was collected and what is missing from it."],
  [/^(Document section|Document page|Written document|Notebook explanation|Presentation slide|Project README)$/, "has a written part[ about $n]", "Ask them to defend the main point of $p to somebody who disagrees."],
];
const WRITTEN = TOLD.length - 1;

const listed = (items: string[]) => (items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`);
const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** The sentence, or null when it reads like an instruction, a credential, pay or a rating: then it is not said. */
function said(text: string): string | null {
  const plain = text.replace(/\s*\u2014\s*/g, ", ");
  return screened(plain) !== null && !mentionsPay(plain) && !/\b\d+\s*(?:\/\s*100?\b|%)|score\s*[:=]\s*\d/i.test(plain) ? plain : null;
}

/** A template with the names and the file of one finding, or null when it needs names and there are none. */
function fill(template: string, { path }: Found, names: string): string | null {
  const text = template.replace(/\[(.*?)\]/g, names ? "$1" : "");
  if (!names && text.includes("$n")) return null;
  return said(text.replace(/\$[np]/g, (slot) => (slot === "$n" ? names : path)));
}

/** The first finding of each kind, the most telling kind first. */
function tell(findings: Found[]) {
  // "Models a part in 3D" adds nothing once its parts are named: they share a question.
  const asked = new Set<string>();
  return TOLD.flatMap(([about, does, ask], kind) => {
    for (const item of findings) {
      if (!about.test(item.statement)) continue;
      // The first name of a sheet is its own; the rest are its columns.
      const own = /sheet$/.test(item.statement) && item.names.length > 1 ? item.names.slice(1) : item.names;
      const names = listed(own.slice(0, 3).map((name) => (kind === WRITTEN ? `"${name}"` : name)));
      const [doing, asking] = [fill(does, item, names), fill(ask, item, names)];
      if (doing && asking && !asked.has(asking)) {
        asked.add(asking);
        return [{ kind, path: item.path, location: item.location, doing, asking }];
      }
    }
    return [];
  });
}

/** The written part of a project's record. */
export function interpret(reading: ProjectUnderstood, gaps: string[]): Interpretation {
  const told = tell(reading.findings);
  const tests = reading.findings.find((item) => item.kind === "testing");
  const written = reading.findings.find((item) => item.kind === "documentation" || TOLD[WRITTEN][0].test(item.statement));
  const work = told.filter(({ kind }) => kind !== WRITTEN);
  const shown = (work.length ? work : told).slice(0, 3);

  const seen = (name: string) => reading.findings.some(({ statement }) => statement.startsWith(`${name} `) || statement.endsWith(` in ${name}`));
  const tools = [...reading.technologies].sort((a, b) => Number(seen(b)) - Number(seen(a))).slice(0, 3);
  const field = reading.domains[0]?.toLowerCase();
  const kind = `${/^[aeiou]/.test(field ?? "") ? "An" : "A"} ${field ? `${field} ` : ""}project${tools.length ? ` using ${listed(tools)}` : ""}`;

  const [first, second] = shown;
  const place = ({ path, location }: { path: string; location: string | null }) => (location ? `${path}, ${location}` : path);
  const sentences = [
    first && `The clearest evidence is in ${place(first)}: the work there ${first.doing}.`,
    second && `The work in ${place(second)} ${second.doing}.`,
    tests && `Automated tests were found in ${tests.path}.`,
    written && written.path !== first?.path && `The work is explained in ${written.path}.`,
    ...gaps,
    reading.files_not_read.length > 0 && reading.coverage,
  ];
  const areas = [
    ...shown.map(({ asking }) => asking),
    gaps.some((gap) => gap.startsWith("No automated tests")) && "Ask how they know that it works, because no automated tests were found.",
    first && reading.contribution !== SAYS.contribution.sole_author && `Ask which part of ${first.path} they made themselves.`,
  ];
  const fit = (items: (string | false | null | undefined)[]) => items.flatMap((item) => (item && said(item)) || []);

  const files = new Set(told.map(({ path }) => path)).size;
  return {
    summary: told.length ? said(`${kind} that ${listed(shown.map(({ doing }) => doing))}.`) : null,
    capabilities: fit(told.map(({ doing, path }) => `${capital(doing)} (${path})`)).slice(0, 12),
    synthesis: fit(sentences).slice(0, 5).join(" ") || null,
    validation_areas: fit(areas),
    // How much there is to go on, never how good the work is.
    evidence_strength: !work.length ? (told.length ? "Limited" : "Insufficient") : files < 2 ? "Limited" : work.length > 2 && tests && written ? "Strong" : "Moderate",
  };
}
