// When two names are one skill, and when two texts are one question.
import type { PaperEntry } from "./types";

/** Whether a question's subject is this skill: the same name, or one inside the other, as "Integrity" is in "Controls and integrity". */
export function sameSkill(subject: string, name: string): boolean {
  const [a, b] = [subject, name].map((text) => ` ${text.toLowerCase().replace(/[^a-z0-9+#.]+/g, " ").trim()} `);
  return a.includes(b) || b.includes(a);
}

/** The server's measure (assessment_paper/verify.py): the part of their words that two questions share. */
export const SAME_QUESTION = 0.6;
export const STOP = new Set(
  ("a an the of to in on at for and or but is are was were be been by with from as it its this that these those " +
    "you your what which who how when where why do does did will would should can could most best first next one").split(" ")
);

const known = new Map<string, Set<string>>();
function words(text: string): Set<string> {
  let found = known.get(text);
  if (!found) known.set(text, (found = new Set((text.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((word) => !STOP.has(word)))));
  return found;
}

export function sameQuestion(left: string, right: string): boolean {
  const [a, b] = [words(left), words(right)];
  const least = Math.min(a.size, b.size);
  if (!least || least / Math.max(a.size, b.size) < SAME_QUESTION) return false;
  let shared = 0;
  for (const word of a) if (b.has(word)) shared += 1;
  return shared / (a.size + b.size - shared) >= SAME_QUESTION;
}

/** What the candidate reads of a question, without its situation. */
export const visibleText = (question: { prompt: string } & ({ type: "coding"; constraints: string } | Pick<Exclude<PaperEntry, { type: "coding" }>, "type" | "code" | "options">)) =>
  (question.type === "coding" ? [question.prompt, question.constraints] : [question.prompt, question.code?.text ?? "", ...question.options.map(({ text }) => text)]).join("\n");
