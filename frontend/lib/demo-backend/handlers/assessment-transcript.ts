// Demo backend route: the questions and answers of one assessment
// (/api/v2/assessments/transcripts). Shape: backend/app/api/assessment_reports.py;
// type: components/assessment-transcript.tsx. A link id is the application id.
import type { Transcript } from "@/components/assessment-transcript";
import { findCandidate, findJob } from "@/lib/demo-sim/actions";
import { visibleJobs } from "@/lib/demo-sim/hiring";
import { buildReport } from "@/lib/demo-sim/hiring-report";
import { getState } from "@/lib/demo-sim/store";
import type { Application, DemoState } from "@/lib/demo-sim/types";
import { isInterviewItem } from "@/lib/vhint-report";
import { findStaff } from "@/lib/demo-sim/workspace";
import { refuse, route } from "../router";
import { signedIn } from "../session";
import { requireSession } from "./auth";
import { sharingOf } from "./candidate-assessment";
import { mayOn } from "./jobs-shared";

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
  if (!mayOn(state, member, linkId, "view_detailed_analysis")) throw refuse(403, "You do not have permission to do this.");
  const { read } = sharingOf(application);
  if (read) throw refuse(403, read);
  return application;
}

type Exchange = { domain: string; question: string; answer: string; follow_up: boolean };

/** The report's own questions and answers, or the answers so far while the assessment is running. */
function exchangesOf(state: DemoState, application: Application): Exchange[] {
  const report = buildReport(state, application);
  if (report) {
    return report.transcript.sections.flatMap((section) =>
      section.items.flatMap((item) =>
        isInterviewItem(item)
          ? [
              { domain: section.label, question: item.question, answer: item.answer, follow_up: false },
              ...(item.extra_question ? [{ domain: section.label, question: item.extra_question, answer: item.extra_answer || "No response recorded", follow_up: true }] : []),
            ]
          : [
              {
                domain: item.case_title ?? section.label,
                question: item.question,
                answer: item.answer_code ? `${item.answer}\n\n${item.answer_code.text}` : item.answer,
                follow_up: false,
              },
            ],
      ),
    );
  }
  return application.assessment.turns
    .filter((turn) => turn.answer)
    .map((turn) => ({ domain: "Assessment", question: turn.question, answer: turn.answer!, follow_up: turn.kind === "followup" }));
}

route("GET", "/api/v2/assessments/transcripts/links/:id", ({ params, query }): Transcript => {
  const state = getState();
  const application = readable(state, params.id);
  const { assessment } = application;
  const limit = Math.max(1, Number(query.get("limit")) || 50);
  const offset = Math.max(0, Number(query.get("offset")) || 0);
  const exchanges = exchangesOf(state, application);
  return {
    job_candidate_link_id: application.id,
    candidate_name: findCandidate(state, application.candidateId)?.profile.name ?? null,
    job_title: findJob(state, application.jobId)?.title ?? null,
    status: assessment.status === "complete" ? "completed" : assessment.status === "in progress" ? "active" : "not_started",
    completed_at: assessment.status === "complete" ? (application.history.find((event) => event.stage === "Decision")?.at ?? null) : null,
    exchanges: exchanges.slice(offset, offset + limit).map((item, index) => ({ ...item, ordinal: offset + index + 1, criterion: null, asked_at: null })),
    total: exchanges.length,
    limit,
    offset,
  };
});
