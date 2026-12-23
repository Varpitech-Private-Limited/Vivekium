// What a finished paper says about the skills on a job's own list. The paper
// is written for a level and a subject, so some skills have no question that
// names them; those are read from the nearest answers and held a little lower.
import type { AnswerPayload } from "@/lib/assessment/contracts";
import { GRADES, type CandidateProfile, type Grade, type Report } from "@/lib/demo-sim/types";
import { gradeAnswers } from "./index";
import type { DemoPaper, PaperEntry } from "./types";

type Answers = Record<string, AnswerPayload | null>;

export interface SkillReading {
  name: string;
  grade: Grade;
  /** The questions that name this skill; empty when none did. */
  asked: PaperEntry[];
  onResume: boolean;
}

/** Whether a question's subject is this skill: the same name, or one inside the other, as "Integrity" is in "Controls and integrity". */
export function sameSkill(subject: string, name: string): boolean {
  const [a, b] = [subject, name].map((text) => ` ${text.toLowerCase().replace(/[^a-z0-9+#.]+/g, " ").trim()} `);
  return a.includes(b) || b.includes(a);
}

const lower = (a: Grade, b: Grade) => GRADES[Math.max(GRADES.indexOf(a), GRADES.indexOf(b))];

/** `work` is read from the questions on the job itself, `conduct` from the case studies. */
export function readSkills(paper: DemoPaper, answers: Answers, names: string[], kind: "work" | "conduct", profile: CandidateProfile | undefined): SkillReading[] {
  const resume = JSON.stringify([profile?.skills, profile?.experience]).toLowerCase();
  const near = paper.questions.filter((question) => (kind === "work" ? question.topic === 0 : question.section === "case_study"));
  return names.map((name) => {
    const asked = paper.questions.filter((question) => sameSkill(question.skill, name));
    const onResume = resume.includes(name.toLowerCase());
    const grade = asked.length ? gradeAnswers(asked, answers) : lower(gradeAnswers(near, answers), kind === "conduct" || onResume ? "High" : "Medium");
    return { name, grade, asked, onResume };
  });
}

/** As in the product, a must-have skill that was not shown limits the overall word to Medium.
 * A candidate may read these words, so they never name the list a skill is on. */
export function heldBack(report: Report, mustHaves: SkillReading[]): Report {
  const missing = mustHaves.filter((item) => item.grade === "Low").length;
  if (!missing) return report;
  const note = "Not every skill this role needs was shown.";
  const first = report.parameters["Job-based requirements"];
  return {
    overall: lower(report.overall, "Medium"),
    summary: `${report.summary} ${note}`,
    parameters: { ...report.parameters, "Job-based requirements": { grade: lower(first.grade, missing === mustHaves.length ? "Low" : "Medium"), note } },
  };
}
