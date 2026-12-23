// What a finished paper says of one job: the grade of every skill on its list,
// of every working area and of the whole. The rules are the server's
// (backend/app/services/vhint/grading.py): a skill has one reading, from all
// its answers, wherever it is named; what no question was about is Not
// assessed and left out of every mean; a must-have that was not shown holds
// the whole at Medium, and one that was not assessed holds it at High.
import type { AnswerPayload } from "@/lib/assessment/contracts";
import { GRADES, PARAMETERS, type Grade, type Report } from "@/lib/demo-sim/types";
import type { JobSetup } from "@/lib/demo-sim/seed-hiring";
import { AREAS, OUTCOME_SKILLS, SKILL_AREAS, type Area } from "./areas";
import { shareOf } from "./index";
import { sameSkill } from "./same";
import type { DemoPaper, PaperEntry } from "./types";

type Answers = Record<string, AnswerPayload | null>;

/** INTERNAL. `share` is the part of the worth that was earned, null when nothing was asked. Never shown to anyone. */
interface Reading {
  share: number | null;
  grade: Grade | null;
}
export interface SkillReading extends Reading {
  name: string;
  /** Every question on this skill; empty when there was none. */
  asked: PaperEntry[];
}
export interface GroupReading extends Reading {
  key: string;
  lines: SkillReading[];
  /** The questions its own grade is read from. */
  asked: PaperEntry[];
}
export interface PaperReading {
  overall: Grade;
  /** Every answer together, before a must-have holds the grade back. */
  inAll: Grade;
  /** In the report's order: the job's requirements, then the three read by working area. */
  parameters: (Reading & { groups: GroupReading[] })[];
}

/** How much each parameter weighs at a level (V-38), in the report's order. */
const EMPHASIS: Record<string, number[]> = {
  "Entry Level": [3, 2, 1, 2],
  Junior: [3, 3, 1, 2],
  Managerial: [2, 3, 2, 3],
  Leadership: [1, 2, 3, 3],
  CXO: [1, 2, 3, 3],
};

/** The areas a question speaks to: its own where it was written for any skill, and those of its skill otherwise. */
export const areasOf = ({ skill, areas }: PaperEntry): Area[] | undefined => areas ?? SKILL_AREAS[skill];

const gradeOf = (share: number): Grade => GRADES[share >= 0.8 ? 0 : share >= 0.6 ? 1 : share >= 0.35 ? 2 : 3];
const graded = (share: number | null): Reading => ({ share, grade: share === null ? null : gradeOf(share) });
const atMost = (grade: Grade, ceiling: Grade) => GRADES[Math.max(GRADES.indexOf(grade), GRADES.indexOf(ceiling))];
const unique = <T>(items: T[]) => [...new Set(items)];

function mean(parts: Reading[], weights = parts.map(() => 1)): number | null {
  const known = parts.flatMap(({ share }, index) => (share === null ? [] : [[share * weights[index], weights[index]]]));
  return known.length ? known.reduce((sum, [share]) => sum + share, 0) / known.reduce((sum, [, weight]) => sum + weight, 0) : null;
}

export function readPaper(paper: DemoPaper, answers: Answers, { skills, analysis, grade: level }: JobSetup): PaperReading {
  const required = [...skills.must, ...skills.nice, ...skills.behavioural];
  /** The name a skill goes by in the whole report: the job's own, where the job lists it. */
  const known = ({ skill }: PaperEntry) => required.find((name) => name === skill) ?? required.find((name) => sameSkill(skill, name)) ?? skill;
  const read = (name: string): SkillReading => {
    const asked = paper.questions.filter(({ skill }) => (required.includes(name) ? sameSkill(skill, name) : skill === name));
    return { name, asked, ...graded(shareOf(asked, answers)) };
  };
  const lists = ([["must_have", skills.must], ["nice_to_have", skills.nice], ["capabilities", skills.behavioural]] as const)
    .filter(([, names]) => names.length)
    .map(([key, names]): GroupReading => {
      const lines = names.map(read);
      return { key, lines, asked: lines.flatMap(({ asked }) => asked), ...graded(mean(lines)) };
    });
  const area = (key: Area): GroupReading => {
    const asked = paper.questions.filter((question) => areasOf(question)?.includes(key));
    // A skill keeps its one grade here, and shows only the answers about this area, as on the server.
    const lines = unique(asked.map(known)).map((name) => ({ ...read(name), asked: asked.filter((question) => known(question) === name) }));
    return { key, lines, asked, ...graded(shareOf(asked, answers)) };
  };
  const outcomes = analysis.outcomes.filter((text) => text.trim()).map((name): SkillReading => {
    const asked = paper.questions.filter(({ skill }) => OUTCOME_SKILLS[name]?.includes(skill));
    return { name, asked, ...graded(shareOf(asked, answers)) };
  });
  const [functional, business, results] = Object.values(AREAS).map((keys) => keys.map(area));
  if (outcomes.length) results.push({ key: "expected_outcomes", lines: outcomes, asked: outcomes.flatMap(({ asked }) => asked), ...graded(mean(outcomes)) });
  const parameters = [lists, functional, business, results].map((groups) => ({ groups, ...graded(mean(groups)) }));
  const must = skills.must.map(read);
  const ceiling: Grade = must.some(({ grade }) => grade === "Low") ? "Medium" : must.some(({ grade }) => !grade) ? "High" : "Very High";
  const [job] = parameters;
  job.grade = job.grade && atMost(job.grade, ceiling);
  const [whole, all] = [mean(parameters, EMPHASIS[analysis.grade || level] ?? EMPHASIS.Junior), shareOf(paper.questions, answers)];
  if (whole === null || all === null) throw new Error(`No question of the paper ${paper.key} can be read for this job.`);
  return { overall: atMost(gradeOf(whole), ceiling), inAll: gradeOf(all), parameters };
}

const SUMMARIES: Record<Grade, string> = {
  "Very High": "Sound answers across the paper, with strong judgement in the cases.",
  High: "Mostly sound answers. A few of the choices are worth asking about in person.",
  Medium: "Some sound answers and some gaps. Ask about the questions that did not go well.",
  Low: "Few sound answers, or many left open. Speak to the candidate before deciding.",
};
const NOTES: Record<Grade, string> = {
  "Very High": "The answers in this area were sound almost throughout.",
  High: "Most answers in this area were sound.",
  Medium: "Answers in this area were mixed.",
  Low: "Few answers in this area were sound.",
};

/** The short record a finished paper leaves on the application. A candidate
 *  may read these words, so they never name the list a skill is on. */
export function paperReport({ overall, parameters }: PaperReading): Report {
  const held = parameters[0].groups.some(({ key, lines }) => key === "must_have" && lines.some(({ grade }) => grade === "Low"));
  return {
    overall,
    summary: held ? `${SUMMARIES[overall]} Not every skill this role needs was shown.` : SUMMARIES[overall],
    parameters: Object.fromEntries(PARAMETERS.map((name, index) => {
      const { grade } = parameters[index];
      return [name, { grade, note: grade ? NOTES[grade] : "The assessment had no question in this area." }];
    })) as Report["parameters"],
  };
}
