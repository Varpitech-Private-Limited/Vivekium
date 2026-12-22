// Demo backend routes: the Tatva Assessment's own report, its evidence trail
// and its transcript (/api/v2/assessments/reports and transcripts), read from
// the same sample assessment as the V-HINT Analysis. Shapes:
// backend/app/api/assessment_reports.py; types: components/functional-skills-report.tsx,
// components/report-citations.tsx, components/assessment-transcript.tsx.
// A link id is the application id. Words only.
import type { FunctionalReport, RatingGrade, ReportDimension } from "@/components/functional-skills-report";
import type { ReportCitations } from "@/components/report-citations";
import type { Transcript } from "@/components/assessment-transcript";
import { findCandidate, findJob } from "@/lib/demo-sim/actions";
import { mustHaveEvidence, type SkillEvidence } from "@/lib/demo-sim/assessment";
import { aiMatch, setupOf, visibleJobs } from "@/lib/demo-sim/hiring";
import { getState } from "@/lib/demo-sim/store";
import { PARAMETERS, type Application, type DemoState, type Grade, type Turn } from "@/lib/demo-sim/types";
import { findStaff, holds } from "@/lib/demo-sim/workspace";
import { NARRATIVES } from "../content";
import { refuse, route } from "../router";
import { signedIn } from "../session";
import { requireSession } from "./auth";

const BASE = "/api/v2/assessments";
const NOT_READY = "The report is not ready yet.";

/** The demo's grade words in the report's own words. */
const WORD: Record<Grade, RatingGrade> = { "Very High": "Highly Matching", High: "Matching", Medium: "Partly Matching", Low: "Not Matching" };
const SHOWN: Record<SkillEvidence["status"], { grade: RatingGrade; remark: string }> = {
  Demonstrated: { grade: "Matching", remark: "Shown with worked examples in the answers." },
  "Partly shown": { grade: "Partly Matching", remark: "On the resume, but did not come up in the answers." },
  "Not shown": { grade: "Not Matching", remark: "Not shown in the answers or the resume." },
};

/** The application a person may read: the candidate's own, or one on a job the staff member sees. */
function readable(state: DemoState, linkId: string): Application {
  requireSession();
  const who = signedIn();
  const application = state.applications.find((item) => item.id === linkId);
  if (!application) throw refuse(404, "Application not found");
  if (who?.portal === "candidate") {
    if (application.candidateId !== who.personaId) throw refuse(404, "Application not found");
    return application;
  }
  const member = findStaff(state, who?.personaId ?? null);
  if (!member || !visibleJobs(state, member).some((job) => job.id === application.jobId)) throw refuse(404, "Application not found");
  if (!holds(member, "view_candidate_reports")) throw refuse(403, "You do not have permission to do this.");
  return application;
}

/** Each skill's evidence: the written analysis's list where one exists, else the sample check. */
function rows(state: DemoState, application: Application, skills: string[], fallback: Grade, written?: SkillEvidence[]): ReportDimension[] {
  const profile = findCandidate(state, application.candidateId)?.profile;
  return (written ?? mustHaveEvidence(skills, profile, application.assessment.turns)).map(({ name, status }) => ({
    name,
    // A skill the conversation covered carries the parameter's own word.
    grade: status === "Demonstrated" ? WORD[fallback] : SHOWN[status].grade,
    status: "graded",
    remark: SHOWN[status].remark,
  }));
}

function reportOf(state: DemoState, application: Application): FunctionalReport {
  const { report } = application.assessment;
  if (!report) throw refuse(404, NOT_READY);
  const setup = setupOf(state, application.jobId);
  const narrative = NARRATIVES[application.id];
  const subs = narrative?.parameters.A.subs;
  const must = rows(state, application, setup.skills.must, report.parameters["Job-based requirements"].grade, subs?.must_have_skills.evidence);
  const nice = rows(state, application, setup.skills.nice, report.parameters["Job-based requirements"].grade, subs?.nice_to_have_skills.evidence);
  const behavioural = setup.skills.behavioural.map((name) => ({
    name,
    grade: WORD[report.parameters["Functional alignment"].grade],
    status: "graded" as const,
    remark: report.parameters["Functional alignment"].note,
  }));
  const match = aiMatch(setup, findCandidate(state, application.candidateId));
  const gaps = must.filter((row) => row.grade === "Partly Matching" || row.grade === "Not Matching");
  const probes = narrative?.parameters.A.probes ?? [];
  return {
    id: `report-${application.id}`,
    job_candidate_link_id: application.id,
    grade: setup.analysis.grade || setup.grade,
    ai_score: [],
    ai_score_snapshot: {
      status: "scored",
      grade: WORD[match.grade],
      tags: match.shown.map((text) => ({ text, polarity: "positive" as const })),
    },
    overall_grade: WORD[report.overall],
    overall_status: "graded",
    overall_summary: narrative ? narrative.overall.split("\n\n")[0] : report.summary,
    must_have: must,
    nice_to_have: nice,
    behavioural,
    technical: [],
    validation: { captured: false },
    gap_analysis: {
      focus_summary: gaps.length ? `Ask about ${gaps.map((row) => row.name).join(", ")} in the next round.` : "No must-have skill needs a follow-up.",
      must_have_cap_applied: must.some((row) => row.grade === "Not Matching"),
      groups: gaps.length
        ? [{ category: "must_have", label: "Must-have skills", items: gaps.map((row, index) => ({ name: row.name, grade: row.grade as RatingGrade, remark: row.remark, probes: probes.slice(index, index + 2) })) }]
        : [],
    },
    proctoring: null,
    proctoring_state: null,
    synthesized_at: application.history.find((event) => event.stage === "Decision")?.at ?? application.appliedAt,
    immutable: true,
    report_download_allowed: application.assessment.reportDownload,
    pdf_available: true,
    pdf_blocked_reason: null,
  };
}

route("GET", `${BASE}/reports/links/:id`, ({ params }) => {
  const state = getState();
  return reportOf(state, readable(state, params.id));
});

route("GET", `${BASE}/reports/links/:id/citations`, ({ params }): ReportCitations => {
  const state = getState();
  const application = readable(state, params.id);
  const report = reportOf(state, application);
  const answers = application.assessment.turns.filter((turn) => turn.answer);
  return {
    trail_available: true,
    statements: report.must_have.map((row) => ({
      section: "must_have",
      item: row.name,
      kind: "finding",
      text: row.remark,
      support: null,
      evidence: answers
        .filter((turn) => turn.answer!.toLowerCase().includes(row.name.toLowerCase()))
        .slice(0, 3)
        .map((turn) => ({ kind: "The candidate's answer", question: turn.question, excerpt: turn.answer!.slice(0, 600) })),
    })),
  };
});

route("GET", `${BASE}/transcripts/links/:id`, ({ params, query }): Transcript => {
  const state = getState();
  const application = readable(state, params.id);
  const { assessment } = application;
  const limit = Math.max(1, Number(query.get("limit")) || 50);
  const offset = Math.max(0, Number(query.get("offset")) || 0);
  // The written analysis holds the whole conversation; the sample turns are its fallback.
  const narrative = NARRATIVES[application.id];
  const answered: Turn[] = narrative
    ? (["A", "B", "C", "D"] as const).flatMap((key, topic) => narrative.parameters[key].qa.map((row, index): Turn => ({ topic, kind: index ? "followup" : "main", question: row.question, answer: row.answer })))
    : assessment.turns.filter((turn) => turn.answer);
  return {
    job_candidate_link_id: application.id,
    candidate_name: findCandidate(state, application.candidateId)?.profile.name ?? null,
    job_title: findJob(state, application.jobId)?.title ?? null,
    status: assessment.status === "complete" ? "completed" : assessment.status === "in progress" ? "active" : "not_started",
    completed_at: assessment.status === "complete" ? (application.history.find((event) => event.stage === "Decision")?.at ?? null) : null,
    exchanges: answered.slice(offset, offset + limit).map((turn, index) => ({
      ordinal: offset + index + 1,
      domain: PARAMETERS[turn.topic] ?? "Assessment",
      question: turn.question,
      answer: turn.answer ?? "",
      criterion: null,
      follow_up: turn.kind === "followup",
      asked_at: null,
    })),
    total: answered.length,
    limit,
    offset,
  };
});
