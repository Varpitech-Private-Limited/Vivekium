// One person's paper for one job. The written papers of this folder are pools;
// the counts are the product's (backend/app/services/assessment_paper/
// blueprint.py). A paper takes from the pool of its field first, asks about
// every requirement and expected outcome, builds four situations on facts from
// the person and the company, fills the rest with questions written around the
// job's own requirements, and passes over what this person has met before.
import type { Job } from "@/lib/demo-sim/types";
import type { JobSetup } from "@/lib/demo-sim/seed-hiring";
import { OUTCOME_SKILLS } from "./areas";
import { CODE_READING } from "./code-reading";
import type { FactKind, Facts } from "./facts";
import { isItRole } from "./it-role";
import { EARLY_LIBRARY } from "./library-early";
import { SENIOR_LIBRARY } from "./library-senior";
import { sameQuestion, sameSkill, visibleText } from "./same";
import { arrange, buildPaper, type ChoiceQuestion, type DemoPaper, type Written } from "./types";

export interface Shape {
  single: number;
  reading: number;
  multi: number;
  cases: number;
  coding: number;
}
export function shapeOf(level: string, it: boolean): Shape {
  if (level !== "Entry Level" && level !== "Junior") return { single: 6, reading: 0, multi: 4, cases: 20, coding: 0 };
  return it ? { single: 4, reading: 6, multi: 5, cases: 13, coding: 2 } : { single: 10, reading: 0, multi: 5, cases: 15, coding: 0 };
}

export interface Brief {
  job: Pick<Job, "id" | "title" | "department">;
  setup: Pick<JobSetup, "grade" | "skills" | "analysis">;
  facts: Facts;
  /** The texts of every question and situation this person has met in another paper. */
  seen: string[];
  /** Whose paper it is, so that each has an order of its own. */
  person: string;
}
export interface Pools {
  /** The papers of the job's own field; none when no field fits it. */
  own: DemoPaper | null;
  /** Papers of the same kind of work, for code to read and to write. */
  related: DemoPaper[];
  /** The paper for any field, when everything else is used up. */
  general: DemoPaper;
}

export const itJob = ({ title, department }: Brief["job"], { must, nice, behavioural }: JobSetup["skills"]) => isItRole(title, department, [...must, ...nice, ...behavioural]);

const PERSONAL = 4;
const CODE = "Reading and writing code";
type Kind = keyof Shape;

const unitsOf = (paper: DemoPaper): Written[] =>
  paper.questions
    .filter(({ casePart }) => (casePart ?? 1) === 1)
    .map((first) => ({
      questions: first.caseId ? paper.questions.filter(({ caseId }) => caseId === first.caseId) : [first],
      situation: paper.cases.find(({ id }) => id === first.caseId),
    }));

function kindOf({ questions: [first] }: Written): Kind {
  if (first.type === "coding") return "coding";
  if (first.type === "case_single") return "cases";
  return first.type === "mcq_multi" ? "multi" : first.code ? "reading" : "single";
}

/** A table as sentences: a paper without code to read has no block to show it in. */
function inWords(table: string): string {
  const [head, ...rows] = table.split("\n").filter((line) => line.trim()).map((line) => line.trim().split(/\s{2,}/));
  if (head.length > 2 && rows.every((row) => row.length === head.length)) return rows.map(([name, ...cells]) => `${name}: ${cells.map((cell, index) => `${head[index + 1]} ${cell}`).join("; ")}`).join("\n");
  return [head, ...rows].map((row) => (row.length === 2 ? row.join(": ") : row.join("; "))).join("\n");
}

/** The unit as this kind of job may be asked it, or null when it needs code to be read. */
function readable(unit: Written, it: boolean): Written | null {
  const [first] = unit.questions;
  if (first.type === "coding" || !first.code) return unit;
  if (first.code.language !== "plaintext" ? it : it && !/\btable\b/i.test(first.prompt)) return unit;
  if (first.code.language !== "plaintext") return null;
  return { ...unit, questions: [{ ...first, prompt: `${first.prompt}\n\n${inWords(first.code.text)}`, code: null }] };
}

/** Put the job's own words into the slots of a library unit. */
function filled(unit: Written, slots: Record<string, string>): Written {
  const text = JSON.stringify(unit).replace(/\{(skill|title|fact)\}/g, (_, name: string) => JSON.stringify(slots[name]).slice(1, -1));
  return JSON.parse(text) as Written;
}

const textsOf = ({ questions, situation }: Written) => [...questions.map(visibleText), ...(situation ? [situation.situation] : [])];
/** Every text of a finished paper, to be passed over in the person's next one. */
export const paperTexts = (paper: DemoPaper) => unitsOf(paper).flatMap(textsOf);

export function composePaper({ job, setup, facts, seen, person }: Brief, { own, related, general }: Pools): DemoPaper {
  const { must, nice, behavioural } = setup.skills;
  const it = itJob(job, setup.skills);
  const early = setup.grade === "Entry Level" || setup.grade === "Junior";
  const shape = shapeOf(setup.grade, it);
  const library = early ? EARLY_LIBRARY : SENIOR_LIBRARY;
  const required = [...new Set([...must, ...nice, ...behavioural])];
  const seed = `${person}/${job.id}`;

  const chosen: Written[] = [];
  const met = [...seen];
  // How many of the texts met so far each unit was compared with; a unit met once stays met.
  const compared = new Map<Written, number>();
  const fresh = (unit: Written): boolean => {
    const from = compared.get(unit) ?? 0;
    if (textsOf(unit).some((text) => met.slice(from).some((other) => sameQuestion(text, other)))) compared.set(unit, Infinity);
    else if (from < met.length) compared.set(unit, met.length);
    return compared.get(unit) !== Infinity;
  };
  const take = (unit: Written) => {
    chosen.push(unit);
    met.push(...textsOf(unit));
  };

  // What still has to be asked. A must-have needs more than a question of
  // knowledge; an outcome is shown by the skills behind it.
  const asked = (names: string[], deep = false) =>
    chosen.some(({ questions }) => questions.some(({ skill, section }) => (!deep || section !== "conceptual") && names.some((name) => sameSkill(skill, name))));
  const outcomes = setup.analysis.outcomes.flatMap((text) => (OUTCOME_SKILLS[text] ? [OUTCOME_SKILLS[text]] : []));
  const open = (kind: Kind) => [
    ...(kind === "cases" || kind === "coding" ? must.filter((name) => !asked([name], true)).map((name) => [name]) : []),
    ...required.filter((name) => !asked([name])).map((name) => [name]),
    ...outcomes.filter((skills) => !chosen.some(({ questions }) => questions.some(({ skill }) => skills.includes(skill)))),
  ];
  const answers = (unit: Written, names: string[]) => unit.questions.some(({ skill }) => names.some((name) => sameSkill(skill, name)));
  const leastAsked = (names = required) => {
    if (!names.length) return required[0] ?? job.title;
    const count = (name: string) => chosen.flatMap(({ questions }) => questions).filter(({ skill }) => sameSkill(skill, name)).length;
    return names.reduce((least, name) => (count(name) < count(least) ? name : least));
  };

  const ready = (units: Written[]) => units.flatMap((unit) => readable(unit, it) ?? []);
  const field = ready(own ? unitsOf(own) : []).filter((unit) => fresh(unit));
  /** Code from another paper goes by the job's own skill, or by the one that every IT job has. */
  const code = it && early
    ? ready([...CODE_READING, ...related.flatMap(unitsOf)])
        .filter((unit) => ["reading", "coding"].includes(kindOf(unit)))
        .map((unit) => ({ ...unit, questions: unit.questions.map((question) => ({ ...question, skill: required.find((name) => sameSkill(question.skill, name)) ?? CODE })) }))
        .sort((a, b) => Number(a.questions[0].skill === CODE) - Number(b.questions[0].skill === CODE))
    : [];
  const spare = ready(unitsOf(general));
  const inOwnWords = new Map<string, Written[]>();
  /** The library's units of a kind, asked about one of the job's requirements. */
  function written(kind: Kind, skill: string): Written[] {
    const units = { multi: library.multis, single: library.singles, cases: library.cases, reading: [], coding: [] }[kind];
    const key = `${kind}/${skill}`;
    if (!inOwnWords.has(key)) inOwnWords.set(key, units.map((unit) => filled(unit, { skill, title: job.title })));
    return inOwnWords.get(key)!;
  }

  /** The next unit of a kind that is no longer than the room left for it. */
  function next(kind: Kind, room: number, linked: boolean): Written {
    const fits = (unit: Written) => kindOf(unit) === kind && unit.questions.length <= room && fresh(unit);
    const needs = open(kind);
    const gain = (unit: Written) => needs.filter((names) => answers(unit, names)).length;
    const candidates = field.filter(fits);
    const best = candidates.reduce<Written | null>((top, unit) => (!top || gain(unit) > gain(top) ? unit : top), null);
    const long = linked ? candidates.filter(({ questions }) => questions.length > 1) : [];
    if (long.length) return long.reduce((top, unit) => (gain(unit) > gain(top) ? unit : top));
    if (best && gain(best)) return best;
    // A need that no question of the field meets is asked about in the job's own words.
    const alone = needs.find((names) => !field.some((unit) => answers(unit, names) && fresh(unit)));
    if (best && !alone) return best;
    // Knowledge is asked about the skills of the trade, as the server plans it.
    const mine = written(kind, alone?.[0] ?? leastAsked(kind === "cases" ? required : [...must, ...nice]));
    const found = [...mine].sort((a, b) => (linked ? b.questions.length - a.questions.length : 0)).find(fits) ?? best ?? code.find(fits) ?? spare.find(fits);
    if (found) return found;
    // shortcut: with every question of its kind used up, a person meets one again; write more units when a visitor can apply to so many jobs.
    const here = chosen.flatMap(textsOf);
    const again = [...mine, ...field, ...code, ...spare].find((unit) => kindOf(unit) === kind && unit.questions.length <= room && !textsOf(unit).some((text) => here.some((other) => sameQuestion(text, other))));
    if (!again) throw new Error(`No question of the kind ${kind} is left for ${job.title}.`);
    return again;
  }
  function fill(kind: Kind, room: number) {
    for (let left = room, first = true; left > 0; first = false) {
      const unit = next(kind, left, kind === "cases" && first);
      take(unit);
      left -= unit.questions.length;
    }
  }

  fill("coding", shape.coding);
  // Situations built on the person's and the company's own facts, each on a
  // requirement that the field's questions would leave out.
  const personal: Written[] = [];
  const kinds = (Object.keys(library.personal) as FactKind[]).filter((kind) => facts[kind].length);
  for (let turn = 0; kinds.length && personal.length < PERSONAL && turn < PERSONAL * 3; turn += 1) {
    const kind = kinds[turn % kinds.length];
    const lines = arrange(`${seed}/${kind}`, facts[kind]);
    const need = open("cases").find((names) => !field.some((unit) => kindOf(unit) === "cases" && answers(unit, names)));
    const slots = { skill: need?.[0] ?? leastAsked(), title: job.title, fact: lines[personal.length % lines.length] };
    const unit = library.personal[kind].map((item) => filled(item, slots)).find((item) => fresh(item));
    if (!unit) continue;
    take(unit);
    personal.push(unit);
  }
  fill("cases", shape.cases - personal.length);
  fill("reading", shape.reading);
  fill("multi", shape.multi);
  fill("single", shape.single);

  const of = (kind: Kind) => chosen.filter((unit) => kindOf(unit) === kind);
  const cases = of("cases").filter((unit) => !personal.includes(unit)).sort((a, b) => b.questions.length - a.questions.length);
  const paper = buildPaper(`paper-${job.id}`, job.title, own?.role ?? library.role, [...conceptual(of("multi"), of("reading"), of("single")), ...cases, ...personal, ...of("coding")]);
  return { ...paper, questions: dealt(paper, seed) };
}

/** `chosen` places spread evenly over `total`, as the server spreads them. */
const spread = (total: number, count: number) => new Set(Array.from({ length: count }, (_, index) => Math.floor((index * total) / count)));

function conceptual(multi: Written[], reading: Written[], single: Written[]): Written[] {
  const total = multi.length + reading.length + single.length;
  const several = spread(total, multi.length);
  const code = spread(total - multi.length, reading.length);
  let place = 0;
  return Array.from({ length: total }, (_, index) => {
    if (several.has(index)) return multi.shift()!;
    return code.has(place++) ? reading.shift()! : single.shift()!;
  });
}

/** Deal the place of the right option from a shuffled pack, so that none of the four holds more than its share. */
function dealt(paper: DemoPaper, seed: string): DemoPaper["questions"] {
  const packs = Object.fromEntries(
    (["mcq_single", "case_single"] as const).map((type) => [type, arrange(`${seed}/${type}`, paper.questions.filter((question) => question.type === type).map((_, index) => index % 4))])
  );
  return paper.questions.map((question) => {
    if (question.type === "coding" || question.type === "mcq_multi") return question;
    const best = (option: ChoiceQuestion["options"][number]) => option.correct || option.level === "strongest";
    const options = question.options.filter((option) => !best(option));
    options.splice(packs[question.type].pop()!, 0, question.options.find(best)!);
    return { ...question, options: options.map((option, place) => ({ ...option, id: "abcd"[place] })) };
  });
}
