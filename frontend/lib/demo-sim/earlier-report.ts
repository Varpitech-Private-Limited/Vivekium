// An older report in the 4.0 layout, read from what was recorded, as
// services/vhint/legacy.py reads it: the recorded grades stay as they are,
// nothing is graded again and what was never collected reads Not assessed.
import type { EarlierDossier, EarlierOutlook, Letter } from "@/lib/demo-backend/content/types";
import { MATCH_WORDS, type Group, type Line, type Match, type Prediction, type ReportParameter, type VHintReport } from "@/lib/vhint-report";
import { GRADES, type CandidateProfile } from "./types";

const NOT_COLLECTED = "This was not part of the earlier assessment, so it reads Not assessed.";
const CONFIDENCE_NOT_RECORDED = "The earlier report did not record how strong the evidence was for this part, so it is shown as limited.";
const NOTE = "The questions and answers of the earlier assessment, as recorded. Only questions with one correct answer say whether the answer was right.";
const LIMITS = "Based on what the candidate told us. Not a promise.";

const word = (letter: Letter): Match => MATCH_WORDS["HMPN".indexOf(letter)] ?? "Not assessed";
/** An outcome was recorded as reached, not clear or not reached, each counted as one phrase. */
const STATUS: Record<Letter, [string, Match]> = { H: ["Reached", "Highly Matching"], M: ["Reached", "Highly Matching"], P: ["Not clear", "Partly Matching"], N: ["Not reached", "Not Matching"], U: ["Not assessed", "Not assessed"] };

type Named = { name: string; grade: Match };

function parameter(head: Pick<ReportParameter, "key" | "label" | "purpose">, letter: Letter, said: Pick<ReportParameter, "remarks" | "probes">, groups: Group[], rows: Named[], chart = rows, confidence?: ReportParameter["confidence"]): ReportParameter {
  const named = (...grades: Match[]) => rows.filter((row) => grades.includes(row.grade)).map((row) => row.name);
  const missing = named("Not assessed");
  const covered = rows.map((row) => row.name).filter((name) => !missing.includes(name));
  return {
    ...head,
    grade: word(letter),
    confidence: confidence ?? "Limited evidence",
    coverage: [["Assessed", covered], ["Not assessed", missing]].flatMap(([lead, names]) => (names.length ? [`${lead}: ${(names as string[]).join(", ")}.`] : [])).join(" ") || NOT_COLLECTED,
    chart: chart.map(({ name, grade }) => ({ label: name, grade })),
    groups,
    aligned: named("Highly Matching", "Matching"),
    partial: named("Partly Matching"),
    gaps: named("Not Matching"),
    contradictions: [],
    assumptions: confidence ? [] : [CONFIDENCE_NOT_RECORDED],
    remarks: said.remarks,
    probes: said.probes,
  };
}

const outlook = (said: EarlierOutlook, signals: Prediction["signals"], unknowns: string[]): Prediction => ({
  grade: MATCH_WORDS[GRADES.indexOf(said.likelihood)],
  likelihood: said.likelihood,
  statement: `${said.line}: ${said.likelihood}`,
  rationale: said.rationale,
  signals,
  unknowns,
  probes: said.probes,
  limits: LIMITS,
});

export function earlierReport(dossier: EarlierDossier, profile: CandidateProfile, skills: { must: string[]; nice: string[]; behavioural: string[] }, outcomes: string[], recommendation: string): Pick<VHintReport, "from_earlier_assessment" | "candidate" | "overall" | "parameters" | "joining" | "stay" | "transcript"> {
  const line = (name: string): Line => {
    const [letter, finding, resume] = dossier.skills[name] ?? ["U", NOT_COLLECTED];
    return {
      name,
      grade: word(letter),
      finding,
      evidence: letter === "U" ? [] : [
        { source: "Assessment", status: "Observed in assessment", text: "Shown in the assessment answers." },
        ...(resume ? [{ source: "Resume", status: "Candidate-reported", text: "Stated on the resume." } as const] : []),
      ],
    };
  };
  const group = (key: string, label: string, [letter, remarks]: [Letter, string], lines: Line[] = []): Group => ({ key, label, grade: word(letter), remarks, lines });
  const { job } = dossier;
  const must = group("must_have", "Must-have", job.must, skills.must.map(line));
  const capabilities = group("capabilities", "Capabilities", job.capabilities, [
    ...skills.behavioural.map(line),
    ...job.background.map(([name, letter, finding]): Line => ({ name, grade: word(letter), finding, evidence: [] })),
  ]);
  const first = [must, ...(skills.nice.length ? [group("nice_to_have", "Nice-to-have", job.nice ?? ["U", NOT_COLLECTED], skills.nice.map(line))] : []), capabilities];
  const areas = (said: EarlierDossier["functional"]) => said.areas.map(([label, letter, remarks]) => group(label.toLowerCase().replaceAll(" ", "_"), label, [letter, remarks]));
  const rows = (groups: Group[]): Named[] => groups.map(({ label, grade }) => ({ name: label, grade }));
  const [functional, business] = [areas(dossier.functional), areas(dossier.business)];
  const results = outcomes.map((name, index): Line => {
    const [status, grade] = STATUS[dossier.outcomes.results[index][0]];
    return { name, grade, finding: `${status}. ${dossier.outcomes.results[index][1]}`, evidence: [] };
  });
  const { grades } = dossier;
  const parameters = [
    parameter({ key: "job_requirements", label: "Job-based Requirements", purpose: "How the evidence meets what this job asks for: the Must-have and Nice-to-have skills and the capabilities." }, grades.job, job, first, first.flatMap((item) => item.lines), rows(first), "Moderate evidence"),
    parameter({ key: "functional_alignment", label: "Functional Alignment", purpose: "How the experience fits the function's work, practices and stakeholders." }, grades.functional, dossier.functional, functional, rows(functional)),
    parameter({ key: "business_match", label: "Business Match", purpose: "How the experience fits the business, its priorities and the way it works." }, grades.business, dossier.business, business, rows(business)),
    parameter({ key: "performance_outcomes", label: "Performance Outcomes", purpose: "Whether the evidence supports the outcomes this job has to deliver." }, grades.outcomes, dossier.outcomes, [{ key: "outcomes", label: "Outcomes of the job", grade: word(grades.outcomes), remarks: "", lines: results }], results),
  ];
  const graded: Named[] = [...parameters.map(({ label, grade }) => ({ name: label, grade })), ...must.lines];
  const named = (...wanted: Match[]) => graded.filter((row) => wanted.includes(row.grade)).map((row) => row.name);
  const { noticePeriod, workMode } = profile.preferences;
  let number = 0;
  return {
    from_earlier_assessment: true,
    candidate: {
      name: profile.name,
      headline: null,
      facts: [["Expected pay, as stated", "Not answered"], ["Notice period, as stated", noticePeriod], ["Preferred way of working", workMode]].map(([label, value]) => ({ label, value })),
    },
    overall: {
      grade: word(grades.overall),
      recommendation,
      narrative: dossier.narrative,
      confidence: parameters[0].confidence,
      radar: parameters.map(({ key, label, grade }) => ({ key, label, grade })),
      strengths: named("Highly Matching", "Matching"),
      gaps: named("Partly Matching", "Not Matching"),
      focus: dossier.focus,
      must_have_note: must.lines.some(({ grade }) => grade === "Not Matching") ? "At least one Must-have skill reads Not Matching." : null,
    },
    parameters,
    joining: outlook(dossier.joining, dossier.joining.signals, ["Pay expectation: not answered."]),
    stay: outlook(dossier.stay, dossier.stay.signals, []),
    transcript: {
      note: NOTE,
      sections: dossier.asked.map(({ key, label, items }) => ({
        key,
        label,
        items: items.map(({ kind, question, answer, result, right, remark }) => ({
          number: (number += 1), kind, question, answer, case_title: null, situation: null, code: null, answer_code: null, result: result ?? null, correct_answer: right ?? null, explanation: remark,
        })),
      })),
    },
  };
}
