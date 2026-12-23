// What the readers found in, one evidence record out: the rules of
// services/projects/evidence.py and contribution.py. The same files always
// give the same record, and the golden files hold it to the product's.
import type { ProjectUnderstood } from "@/components/project-understood";
import { LIMITS, pattern, SAYS, type ReadFile } from "./project-files";
import tables from "./project-tables.json";

export interface Unit {
  unit_type: string;
  statement: string;
  source_path: string;
  source_detail?: string;
  names?: string[];
  excerpt?: string;
  also_in?: string[];
}

// ── Screening ───────────────────────────────────────────────────────────────

/** Identifiers and lists split into their words: `loadCash_flow` is `load Cash flow`. */
export const opened = (text: string) => text.replace(/(?<=[a-z0-9])(?=[A-Z])|[_\-/,]+|(?<=\w)\.(?=\w)/g, " ");

const visible = (text: string) => text.replace(/(?![\n\t])[\p{Cf}\p{Cc}\u115f\u1160\u3164\uffa0\u2065\u180b-\u180f\ufe00-\ufe0f\ufff0-\ufff8\u{e0000}-\u{e0fff}\u034f\u17b4\u17b5]/gu, "");
/** The ways a text is matched. shortcut: a letter of another alphabet drawn like a
 *  Latin one is not folded here, because no model reads this text in the demo. */
const forms = (text: string) => {
  const plain = visible(text).normalize("NFKD").replace(/\p{Mn}/gu, "").replace(/\s+/g, " ");
  return [plain, opened(plain)];
};
const REFUSED = tables.refused_words.map((row) => pattern(row));
const PAY = tables.pay.map((row) => pattern(row));

/** What may be kept of a text from a file, or null when it reads like an instruction, a credential or abuse. */
export const screened = (text: string): string | null =>
  forms(text).some((form) => REFUSED.some((refused) => refused.test(form))) ? null : visible(text);
/** Whether a text states or names somebody's pay. */
export const mentionsPay = (text: string) => [text, ...forms(text)].some((form) => PAY.some((pay) => pay.test(form)));

// ── Units ───────────────────────────────────────────────────────────────────

const PER_STATEMENT = 12;
const PER_FILE = 6;
const FURTHER_FILES = 4;
export const IN_USE = " in use";

/** The findings in the product's order, and how many names were left out. */
export function buildUnits(files: ReadFile[]): { units: Unit[]; screenedOut: number } {
  let screenedOut = 0;
  const one = (text: string): string => {
    const kept = text && screened(text);
    if (kept === null) screenedOut += 1;
    return kept || "";
  };
  const groups = new Map<string, Unit[]>();
  const add = (unit: Unit, most: number) => {
    const key = `${unit.unit_type} ${unit.statement}`;
    const group = groups.get(key) ?? groups.set(key, []).get(key)!;
    const sameFile = group.filter((other) => other.source_path === unit.source_path).length;
    if (group.length < most && sameFile < Math.min(most, PER_FILE)) {
      const names = (unit.names ?? []).map(one).filter(Boolean);
      const excerpt = one(unit.excerpt ?? "");
      group.push({
        unit_type: unit.unit_type, statement: unit.statement, source_path: unit.source_path,
        ...(unit.source_detail && { source_detail: unit.source_detail }), ...(names.length && { names }), ...(excerpt && { excerpt }),
      });
    } else if (!sameFile && (group[0].also_in ?? []).length < FURTHER_FILES) {
      group[0].also_in = [...(group[0].also_in ?? []), unit.source_path];
    }
  };
  for (const file of files) {
    const source_path = one(file.path) || SAYS.unnamed_file;
    file.technologies.forEach((name) => add({ unit_type: "technology", statement: name + IN_USE, source_path }, 1));
    for (const { kind, statement, location, names, excerpt } of file.findings) {
      add({ unit_type: kind, statement, source_path, source_detail: location ?? undefined, names, excerpt }, PER_STATEMENT);
    }
  }
  const priority = tables.priority as Record<string, number>;
  const ranked = [...groups.values()].flatMap((group) => group.map((unit, turn) => ({ unit, turn })));
  ranked.sort((a, b) => a.turn - b.turn || priority[a.unit.unit_type] - priority[b.unit.unit_type] || (a.unit.statement < b.unit.statement ? -1 : a.unit.statement > b.unit.statement ? 1 : 0));
  return { units: ranked.slice(0, LIMITS.max_evidence_units).map(({ unit }) => unit), screenedOut };
}

// ── The record ──────────────────────────────────────────────────────────────

/** Most frequent first, the first seen before a later one of the same count. */
export function mostCommon(values: string[]): string[] {
  const counted = new Map<string, number>();
  values.forEach((value) => counted.set(value, (counted.get(value) ?? 0) + 1));
  return [...counted].sort((a, b) => b[1] - a[1]).map(([value]) => value);
}

const LISTED = 60;
const SHOWN = 24;

/** What the candidate and the hiring team are shown, and the absences that mean something. */
export function buildRecord(files: ReadFile[], units: Unit[]): { reading: Omit<ProjectUnderstood, "read_from" | "contribution" | "limits">; gaps: string[] } {
  const read = files.filter((file) => file.supported);
  const missed = files.filter((file) => !file.supported);
  const domainOf = tables.domains as Record<string, string>;
  const domains = mostCommon(read.flatMap(({ label, family }) => domainOf[label] ?? (family === "source_code" && label !== "CSS" ? "Software engineering" : [])));
  const has = (kind: string) => units.some((unit) => unit.unit_type === kind);
  const note = (file: ReadFile) => ({ path: screened(file.path) || SAYS.unnamed_file, reason: file.limitation });
  const documents = read.filter((file) => file.document?.readme);
  const own = (documents.length ? documents : read.filter((file) => file.document))
    .flatMap((file) => file.findings)
    .find(({ excerpt }) => excerpt.split(/\s+/).filter(Boolean).length >= 6 && screened(excerpt));
  return {
    reading: {
      summary: null,
      own_words: own?.excerpt ?? null,
      domains,
      technologies: [...new Set(read.flatMap((file) => [...(file.family === "source_code" ? [file.label] : []), ...file.technologies]))].sort(),
      findings: units
        .filter((unit) => unit.unit_type !== "technology")
        .slice(0, SHOWN)
        .map((unit) => ({ kind: unit.unit_type, statement: unit.statement, names: unit.names ?? [], path: unit.source_path, location: unit.source_detail ?? null })),
      coverage: !missed.length
        ? "Every file in the project was read."
        : `${read.length >= missed.length ? "Most" : "Some"} of the files were read. The rest are listed with the reason.`,
      files_not_read: missed.slice(0, LISTED).map(note),
      files_read_in_part: read.filter((file) => file.limitation).slice(0, LISTED).map(note),
    },
    gaps: domains.includes("Software engineering")
      ? [
          ...(has("testing") ? [] : ["No automated tests were found in the files that were read."]),
          ...(has("documentation") ? [] : ["No README or project documentation was found in the files that were read."]),
        ]
      : [],
  };
}

// ── Who did the work ────────────────────────────────────────────────────────

const SAID = SAYS.contribution as Record<string, string>;
const tokens = (name: string) => [...new Set<string>(name.normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().match(/[a-z0-9]{2,}/g) ?? [])];

/** What the public history shows, as one sentence. Never a claim that they did or did not do it. */
export function contributionOf(history: { authors: { name: string; email: string }[]; fork: boolean } | null, person: { name: string; email: string }): string {
  if (!history) return SAID.no_history;
  const own = history.authors
    .filter(({ name }) => !name.toLowerCase().endsWith("[bot]"))
    .map(({ name, email }) => {
      if (person.email && email.toLowerCase() === person.email.toLowerCase()) return true;
      const [theirs, ours] = [tokens(name), tokens(person.name)];
      // One shared word is a common first name, not a person.
      const shared = theirs.filter((word) => ours.includes(word)).length;
      return shared >= 2 && shared === Math.min(theirs.length, ours.length);
    });
  const said = !history.authors.length ? SAID.not_available : !own.some(Boolean) ? SAID.not_named : own.every(Boolean) ? SAID.sole_author : SAID.one_of_several;
  return history.fork ? `${said} ${SAYS.copy}` : said;
}

/** Whether the work may speak for the candidate: not when the history names only others, nor for a copy. */
export const speaksForThem = (contribution: string | null) => !contribution?.startsWith(SAID.not_named) && !contribution?.endsWith(SAYS.copy);
