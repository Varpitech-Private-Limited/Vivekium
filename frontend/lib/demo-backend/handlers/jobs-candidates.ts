// Demo backend routes: a company's candidates. The Candidates page table, the
// pipeline, AI Matching, the databank, invitations, emails, sharing, Team review,
// resumes, background verification and the workspace search. See ../README.md.
import { announce, findCandidate, findJob, moveStage, notify, sendEmail } from "@/lib/demo-sim/actions";
import { isMatched, readinessOf, refusalOf, runMatching } from "@/lib/demo-sim/evaluation";
import { referenceCode } from "@/lib/demo-sim/format";
import { aiMatch, employersToAsk, inputsFor, reaches, setupOf } from "@/lib/demo-sim/hiring";
import { buildReport } from "@/lib/demo-sim/hiring-report";
import { textPdf } from "@/lib/demo-sim/pdf";
import { JOHN, blankProfile } from "@/lib/demo-sim/seed";
import type { EmploymentCheck, TeamReview } from "@/lib/demo-sim/seed-hiring";
import { getState, newId } from "@/lib/demo-sim/store";
import { GRADES, PARAMETERS, type Application, type Candidate, type DemoState, type Grade, type Job, type Stage } from "@/lib/demo-sim/types";
import { findStaff, type StaffMember } from "@/lib/demo-sim/workspace";
import { PIPELINE_LABELS, PIPELINE_STATUSES, type PipelineStage } from "@/lib/types";
import { hiringEvidence, projectsOf } from "../project-reading";
import { liftedBy, projectEvidenceForSkills } from "../project-skills";
import { removeBlob } from "../blobs";
import { UNREADABLE, profileFrom, readUpload, type TakenResume } from "../resume-reading";
import { DemoRefusal, file, refuse, reply, route } from "../router";
import { sharingOf } from "./candidate-assessment";
import { demoConsentLabel } from "./retention-period";
import { photoOf } from "./candidate-profile";
import { CREDITS_WAITING, WRITING_FAILED } from "./candidate-misc";
import { integrityHold, invitationRefusal, jobsFor, now, onJob, permissionsOn } from "./jobs-shared";
import { change, fields, me } from "./workspace-shared";

// The product's twelve stages over the demo's five ---------------------------------

/** The demo stage each product stage lives in. On hold stays wherever it paused. */
const STAGE_FOR: Record<PipelineStage, Stage | null> = {
  sourced: "Applied", applied: "Applied", assessment_invited: "Action needed", assessment_in_progress: "Action needed",
  assessment_completed: "Decision", shortlisted: "Decision", interview_scheduled: "Decision", interview_completed: "Decision",
  offer_extended: "Decision", joined: "Closed", rejected: "Closed", hold: null,
};

function derived(app: Application): PipelineStage {
  if (app.stage === "Action needed") return app.assessment.status === "in progress" ? "assessment_in_progress" : "assessment_invited";
  if (app.stage === "Decision") return app.assessment.status === "complete" ? "assessment_completed" : "shortlisted";
  if (app.stage === "Closed") return app.outcome === "Selected" ? "joined" : "rejected";
  return "applied";
}

/** The finer stage the team set, while the demo stage still agrees with it; otherwise what the stage says. */
export function statusOf(s: DemoState, app: Application): PipelineStage {
  const kept = s.hiring.statuses?.[app.id];
  if (kept === "hold" && app.stage !== "Closed") return kept;
  if (kept && STAGE_FOR[kept] === (app.stage === "In process" ? "Applied" : app.stage)) return kept;
  return derived(app);
}

/** `hiring_pipeline.allowed_transitions`: forward edges, plus Not proceeding and On hold from anywhere open. */
const FORWARD: Partial<Record<PipelineStage, PipelineStage[]>> = {
  sourced: ["applied", "assessment_invited"], applied: ["assessment_invited", "shortlisted"], assessment_invited: ["assessment_in_progress", "assessment_completed"],
  assessment_in_progress: ["assessment_completed"], assessment_completed: ["shortlisted"], shortlisted: ["interview_scheduled", "offer_extended"],
  interview_scheduled: ["interview_completed"], interview_completed: ["offer_extended", "interview_scheduled"], offer_extended: ["joined"],
  hold: ["shortlisted"],
};
const SYSTEM_ONLY: PipelineStage[] = ["assessment_in_progress", "assessment_completed"];
const NOT_IN_MENU: PipelineStage[] = [...SYSTEM_ONLY];

export function allowedFrom(status: PipelineStage): PipelineStage[] {
  if (status === "joined" || status === "rejected") return [];
  return [...new Set([...(FORWARD[status] ?? []), "rejected", "hold"] as PipelineStage[])].filter((item) => item !== status);
}

const optionsFrom = (status: PipelineStage) =>
  PIPELINE_STATUSES.filter((stage) => allowedFrom(status).includes(stage) && !NOT_IN_MENU.includes(stage)).map((stage) => ({ status: stage, label: PIPELINE_LABELS[stage] }));

/** `hiring_pipeline.DECISION_ACTIONS` and `DECISION_LABELS` (section 10). */
const DECISION_ACTIONS: Array<[PipelineStage, string]> = [
  ["shortlisted", "Shortlist"], ["interview_scheduled", "Interview"], ["interview_completed", "Interview done"],
  ["offer_extended", "Offer"], ["joined", "Joined"], ["hold", "Hold"], ["rejected", "Not shortlisted"],
];
const DECISION_LABELS: Partial<Record<PipelineStage, string>> = {
  shortlisted: "Shortlisted", hold: "On hold", rejected: "Not shortlisted", interview_scheduled: "Interview",
  interview_completed: "Interview done", offer_extended: "Offer", joined: "Joined",
};
const decisionOptions = (status: PipelineStage) =>
  DECISION_ACTIONS.filter(([stage]) => allowedFrom(status).includes(stage)).map(([stage, label]) => ({ status: stage, label }));

/** What each move takes (`transition_capability`). */
const capabilityFor = (target: string) => (["shortlisted", "hold", "rejected"].includes(target) ? "decide_profile" : "update_pipeline_status");

const SYSTEM_REFUSAL =
  "An application moves to Assessment in progress when the candidate opens the assessment, and to Assessment completed when its V-HINT Analysis is written. Neither can be set by hand.";

const first = (name: string) => name.split(" ")[0];

/** Tell the candidate about a move the demo's five stages do not see, as the product's lifecycle email does. */
function tell(draft: DemoState, app: Application, status: PipelineStage): boolean {
  const job = findJob(draft, app.jobId);
  const candidate = findCandidate(draft, app.candidateId);
  const company = draft.companies.find((item) => item.id === job?.companyId);
  if (!job || !candidate || !company || status === "sourced") return false;
  notify(draft, candidate.id, PIPELINE_LABELS[status], `${job.title} at ${company.name}.`, "/portal/applications");
  if (candidate.id === JOHN && !draft.candidateSettings.emailUpdates) return false;
  sendEmail(draft, {
    to: candidate.profile.email, toName: candidate.profile.name, from: company.name, template: "outreach",
    data: { subject: `${job.title}: ${PIPELINE_LABELS[status]}`, body: `Hello ${first(candidate.profile.name)},\n\nYour application for ${job.title} has moved on: ${PIPELINE_LABELS[status]}.\n\n${company.name}` },
  });
  return true;
}

/** One move, written the way the demo writes every stage change (email, notification, history). */
function moveTo(draft: DemoState, appId: string, target: PipelineStage, remarks: string | null, by: string): boolean {
  const app = draft.applications.find((item) => item.id === appId);
  if (!app) throw new Error("Not found");
  const stage = STAGE_FOR[target] ?? app.stage;
  let emailed: boolean;
  if (stage !== app.stage) {
    const before = draft.emails.length;
    moveStage(draft, app.id, stage, target === "joined" ? "Selected" : target === "rejected" ? "Not proceeding" : null);
    emailed = draft.emails.length > before;
  } else {
    emailed = tell(draft, app, target);
  }
  (draft.hiring.statuses ??= {})[app.id] = target;
  ((draft.hiring.moves ??= {})[app.id] ??= []).push({ status: target, at: now(), remarks, by });
  return emailed;
}

const HISTORY_STATUS: Record<Stage, PipelineStage | null> = {
  Applied: "applied", "In process": null, "Action needed": "assessment_invited", Decision: "assessment_completed", Closed: "rejected",
};

function timelineOf(s: DemoState, app: Application) {
  const events = [
    ...app.history.flatMap((item) => {
      let status = HISTORY_STATUS[item.stage];
      if (item.stage === "Applied" && s.hiring.sources?.[app.id]) status = "sourced";
      if (item.stage === "Decision" && app.assessment.status !== "complete") status = null;
      if (item.stage === "Closed" && app.outcome === "Selected") status = "joined";
      return status ? [{ status, at: item.at }] : [];
    }),
    ...(s.hiring.moves?.[app.id] ?? []).map(({ status, at }) => ({ status, at })),
  ].sort((a, b) => a.at.localeCompare(b.at));
  return events
    .filter((item, index) => events[index - 1]?.status !== item.status)
    .map((item) => ({ ...item, label: PIPELINE_LABELS[item.status] }));
}

function statusOut(s: DemoState, app: Application, emailed = false) {
  const status = statusOf(s, app);
  const timeline = timelineOf(s, app);
  return {
    link_id: app.id, status, stage_label: PIPELINE_LABELS[status], status_updated_at: timeline.at(-1)?.at ?? app.appliedAt,
    allowed_transitions: allowedFrom(status), timeline, email_queued: emailed,
  };
}

/** An application on a job this person reaches, and a 403 unless they may do `capability` on that job. */
async function onLink(linkId: string, capability?: string, sentence?: string) {
  const app = getState().applications.find((item) => item.id === linkId);
  if (!app) throw refuse(404, "Not found");
  return { app, ...(await onJob(app.jobId, capability, sentence)) };
}

async function changeStatus(linkId: string, target: string, remarks: string | null) {
  const { app, s, member } = await onLink(linkId);
  if (!(PIPELINE_STATUSES as readonly string[]).includes(target)) throw refuse(422, "Choose one of the pipeline stages.");
  const to = target as PipelineStage;
  if (SYSTEM_ONLY.includes(to)) throw refuse(409, SYSTEM_REFUSAL);
  if (!(await permissionsOn(s, member, findJob(s, app.jobId)!)).includes(capabilityFor(to))) throw refuse(403, "Your role on this job does not make this move.");
  const held = integrityHold(s, app);
  if (held) throw refuse(403, held);
  const current = statusOf(s, app);
  if (!allowedFrom(current).includes(to)) {
    const open = allowedFrom(current).map((item) => PIPELINE_LABELS[item]).join(", ");
    throw refuse(409, `This application is at ${PIPELINE_LABELS[current]}. From here it can move to ${open || "nothing else"}.`);
  }
  if (to === "assessment_invited") {
    const refused = invitationRefusal(setupOf(s, app.jobId));
    if (refused) throw refuse(409, refused);
    if (!isMatched(s, app)) throw refuse(409, NOT_MATCHED);
  }
  let emailed = false;
  await change((draft) => {
    emailed = moveTo(draft, linkId, to, remarks?.trim() || null, member.name);
  });
  const fresh = getState();
  return statusOut(fresh, fresh.applications.find((item) => item.id === linkId)!, emailed);
}

// The Candidates table ---------------------------------------------------------------

const WORD: Record<Grade, string> = { "Very High": "Highly Matching", High: "Matching", Medium: "Partly Matching", Low: "Not Matching" };
const SOURCE_LABEL = { applied: "Applied", sourced: "Sourced", databank: "Databank" } as const;
const NOTICE: Record<string, string> = {
  Immediate: "Immediate", "Maximum of 30 Days": "Within 30 days", "Maximum of 60 Days": "Within 60 days", "Maximum of 90 Days": "Within 90 days",
};

export const referenceOf = (app: Application, job: Job) => referenceCode(job.companyId, job.id, app.candidateId);

const sourceOf = (s: DemoState, app: Application) => s.hiring.sources?.[app.id] ?? "applied";

/** `evaluation_cycles.NOT_MATCHED_DETAIL`: why nobody is invited before a run has matched them. */
const NOT_MATCHED =
  "Run AI Matching first. The assessment is written from the job details a matching run keeps, and no run has matched this application yet.";

function matchOf(s: DemoState, app: Application, candidate: Candidate | undefined) {
  if (!isMatched(s, app)) return null;
  const { setup } = inputsFor(s, app);
  const evidence = candidate ? projectEvidenceForSkills(projectsOf(candidate), setup.skills.must) : [];
  const lifted = liftedBy(evidence);
  const match = aiMatch(setup, candidate, lifted);
  return { ...match, lifted: lifted.filter((skill) => !match.shown.includes(skill)), inProjects: [...new Set(evidence.map((item) => item.skill))] };
}

/** Somebody who applied, or who registered, signs in with their address. A resume the team added has no account. */
const hasAccount = (s: DemoState, candidateId: string) =>
  s.personas.some((item) => item.id === candidateId) || s.applications.some((app) => app.candidateId === candidateId && sourceOf(s, app) === "applied");

function rowOf(s: DemoState, job: Job, app: Application) {
  const candidate = findCandidate(s, app.candidateId);
  const profile = candidate?.profile;
  const setup = setupOf(s, job.id);
  const status = statusOf(s, app);
  const source = sourceOf(s, app);
  const match = matchOf(s, app, candidate);
  const report = app.assessment.report;
  const { read } = sharingOf(app);
  const withheld = Boolean(setup.closedAt) || read !== null;
  const old = Boolean(setup.renewedAt && app.appliedAt < setup.renewedAt);
  const { must, nice } = inputsFor(s, app).setup.skills;
  const listOf = (skill: string) => (must.includes(skill) ? "must_have" : nice.includes(skill) ? "nice_to_have" : null);
  const failed = app.assessment.unwritten === "failed";
  const finished = Boolean(report) && !withheld;
  const invited = app.assessment.status !== "not invited";
  const progress: [string, string | null] = finished
    ? ["finished", null]
    : !invited
      ? ["not_invited", "Not invited"]
      : app.assessment.status === "invited"
        ? ["invited", `Invitation sent ${app.appliedAt.slice(8, 10).replace(/^0/, "")} ${new Date(app.appliedAt).toLocaleString("en-GB", { month: "short" })} ${app.appliedAt.slice(0, 4)}`]
        : app.assessment.status === "in progress"
          ? ["in_progress", "In progress"]
          : withheld
            ? ["completed", read ?? "This job is closed, so its V-HINT Analysis is no longer available."]
            : app.assessment.unwritten === "credits"
              ? ["waiting_credits", CREDITS_WAITING]
              : failed
              ? ["failed", "Report failed"]
              : ["writing", "Report being written"];
  return {
    link_id: app.id,
    candidate_id: app.candidateId,
    full_name: profile?.name ?? "Candidate",
    reference_code: referenceOf(app, job),
    email: profile?.email ?? null,
    source: source === "databank" ? "databank" : "fresh",
    archived_at: null,
    profile_id: app.id,
    has_resume: Boolean(profile?.resume),
    resume_filename: profile?.resume?.fileName ?? null,
    resume_mime_type: profile?.resume ? "application/pdf" : null,
    has_report: finished,
    source_type: source,
    source_type_label: SOURCE_LABEL[source],
    applicant_label: status === "sourced" ? `${SOURCE_LABEL[source]}, not an applicant` : null,
    profile_age: old ? "old" : "new",
    profile_age_label: old ? "Old Profile" : "New Profile",
    review_charged: true,
    vhint_grade: finished && report ? report.overall : null,
    // Likely to join, from the finished report, as the server reads its join word.
    join_grade: finished && report ? (buildReport(s, app)?.joining.grade ?? null) : null,
    compensation_label: profile?.preferences.expectedSalary ? "Matching" : "Not stated",
    progress_state: progress[0],
    progress: progress[1],
    consent_label: demoConsentLabel(s, app),
    can_send_assessment: !invited && ["applied", "sourced"].includes(status) && Boolean(match),
    // Every demo email is delivered.
    can_send_again: false,
    can_correct_email: app.assessment.status === "invited" && !hasAccount(s, app.candidateId) && invitationRefusal(setup) === null,
    can_compare: finished,
    status,
    decision_label: DECISION_LABELS[status] ?? null,
    decision_options: finished ? decisionOptions(status) : [],
    expected_pay: profile?.preferences.expectedSalary || null,
    notice_period: profile?.preferences.noticePeriod || null,
    // Course, institute and year, as the server's profile facts read a row.
    education: profile?.education[0] ? [profile.education[0].degree, profile.education[0].school, profile.education[0].to].filter(Boolean).join(", ") : null,
    ai_match_status: match ? "scored" : "pending",
    ai_match_label: match ? WORD[match.grade] : null,
    ai_match_status_word: match ? null : "Not checked yet",
    evidence_tags: match
      ? [
          ...match.shown.map((text) => ({ text, polarity: "positive" as const })),
          ...match.lifted.map((text) => ({ text, polarity: "positive" as const, source: "project" as const })),
          ...must.filter((skill) => !match.shown.includes(skill) && !match.lifted.includes(skill)).map((text) => ({ text, polarity: "negative" as const })),
        ].map((tag, index) => ({ ...tag, skill_group: listOf(tag.text), shown_in_row: index < 3 }))
      : [],
    provenance: match
      ? ["Resume check against the job's Must-have skills.", ...(match.inProjects.length ? [`Projects: ${match.inProjects.join(", ").replace(/, ([^,]*)$/, " and $1")}, seen in the project files the candidate added.`] : [])]
      : ["AI Matching has not read this resume yet. Run AI Matching to check it."],
    ai_match_stale: false,
    validation_answers: [
      { key: "notice_period", question: "What is your notice period?", answer: profile?.preferences.noticePeriod || null, group: "Application" },
      { key: "expected_salary", question: "What is your expected salary?", answer: profile?.preferences.expectedSalary || null, group: "Application" },
      { key: "work_mode", question: "Which work mode do you prefer?", answer: profile?.preferences.workMode || null, group: "Application" },
      { key: "verification", question: "May we verify your previous employment?", answer: profile?.preferences.verification || null, group: "Application" },
    ],
  };
}

/** Section 10's order: finished by V-HINT grade, then under process, then not invited by AI Match. */
const rank = (s: DemoState, job: Job, app: Application) => {
  const report = app.assessment.report;
  const withheld = Boolean(setupOf(s, job.id).closedAt) || sharingOf(app).read !== null;
  if (report && !withheld) return GRADES.indexOf(report.overall);
  if (app.assessment.status !== "not invited") return 10;
  const match = matchOf(s, app, findCandidate(s, app.candidateId));
  return match ? 20 + GRADES.indexOf(match.grade) : 30;
};

const PAGE = 10;

route("GET", "/jobs/:id/candidates", async ({ params, query }) => {
  const { s, job } = await onJob(params.id, "view_review_screen", "Your role on this job does not open candidate profiles.");
  const all = s.applications.filter((app) => app.jobId === job.id);
  const search = query.get("search")?.trim().toLowerCase();
  const rows = all
    .sort((a, b) => rank(s, job, a) - rank(s, job, b) || (findCandidate(s, a.candidateId)?.profile.name ?? "").localeCompare(findCandidate(s, b.candidateId)?.profile.name ?? ""))
    .map((app) => rowOf(s, job, app))
    .filter((row) =>
      (!query.get("ai_match") || row.ai_match_label === query.get("ai_match")) &&
      (!query.get("source_type") || row.source_type === query.get("source_type")) &&
      (!query.get("status") || row.status === query.get("status")) &&
      (!query.get("profile_age") || row.profile_age === query.get("profile_age")) &&
      (!search || `${row.full_name} ${row.email} ${row.reference_code}`.toLowerCase().includes(search)),
    );
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const page = Math.min(Math.max(1, Number(query.get("page")) || 1), pages);
  const shown = rows.slice((page - 1) * PAGE, page * PAGE);
  return {
    job_id: job.id,
    results: shown,
    total: rows.length,
    page,
    page_size: PAGE,
    total_pages: pages,
    has_next: page < pages,
    has_previous: page > 1,
    range_start: rows.length ? (page - 1) * PAGE + 1 : 0,
    range_end: (page - 1) * PAGE + shown.length,
    under_process: rows.filter((row) => row.progress_state !== "finished" && row.progress_state !== "not_invited").length,
  };
});

// Reopening an Old Profile is free in the demo; the record is kept by the server only.
route("POST", "/jobs/:id/candidates/:link/review", async ({ params }) => {
  await onLink(params.link, "view_review_screen");
  return { profile_age: "new", charged: false, subunits_charged: 0 };
});

route("GET", "/pipeline/jobs/:id/candidate-pipeline", async ({ params }) => {
  const { s, job } = await onJob(params.id);
  const statuses = s.applications.filter((app) => app.jobId === job.id).map((app) => statusOf(s, app));
  return {
    job_id: job.id,
    stages: PIPELINE_STATUSES.map((status) => ({ status, label: PIPELINE_LABELS[status], count: statuses.filter((item) => item === status).length })),
    total: statuses.length,
  };
});

route("POST", "/pipeline/applications/:link/change-status", ({ params, body }) => {
  const given = fields<{ status: string; remarks: string | null }>(body);
  return changeStatus(params.link, String(given.status ?? ""), given.remarks ?? null);
});

// Extra time for a candidate who needs it (`api/assessment_extra_time.py`): only
// the minutes are kept, never a reason, and the report says "Extra time given".
const EXTRA_TIME_MAX = 180;

function extraTimeOut(app: Application) {
  const minutes = app.assessment.extraMinutes ?? 0;
  return { extra_minutes: minutes, extra_time_given: minutes > 0, label: minutes ? "Extra time given" : null, editable: app.assessment.status === "invited" };
}

async function invitedApplication(link: string): Promise<Application> {
  const app = getState().applications.find((item) => item.id === link);
  if (!app) throw refuse(404, "Assessment not found");
  await onJob(app.jobId, "send_outreach", "Your role on this job does not change a candidate's time.");
  if (app.assessment.status === "not invited") throw refuse(404, "Assessment not found");
  return app;
}

route("GET", "/pipeline/applications/:link/assessment/extra-time", async ({ params }) => extraTimeOut(await invitedApplication(params.link)));

route("PUT", "/pipeline/applications/:link/assessment/extra-time", async ({ params, body }) => {
  const app = await invitedApplication(params.link);
  const minutes = Number(fields<{ extra_minutes: number }>(body).extra_minutes);
  if (!Number.isInteger(minutes) || minutes < 0 || minutes > EXTRA_TIME_MAX) throw refuse(422, `Allow 0 to ${EXTRA_TIME_MAX} extra minutes.`);
  if (app.assessment.status !== "invited") throw refuse(409, "The conversation has started, so its time can no longer change.");
  let out = extraTimeOut(app);
  await change((draft) => {
    const target = draft.applications.find((item) => item.id === app.id)!;
    target.assessment.extraMinutes = minutes || undefined;
    out = extraTimeOut(target);
  });
  return out;
});

/** Send Assessment Invitations: everyone chosen who is at Application received. */
route("POST", "/pipeline/jobs/:id/select-candidates", async ({ params, body }) => {
  const { s, member } = await onJob(params.id, "send_outreach", "Your role on this job does not invite candidates to the assessment.");
  const refused = invitationRefusal(setupOf(s, params.id));
  if (refused) throw refuse(409, refused);
  const ready: string[] = [];
  const skipped: { link_id: string; name?: string; reason: string }[] = [];
  for (const id of new Set(fields<{ link_ids: string[] }>(body).link_ids ?? [])) {
    const app = s.applications.find((item) => item.id === id);
    if (!app || findJob(s, app.jobId)?.companyId !== member.companyId) {
      skipped.push({ link_id: id, reason: "Application not found" });
    } else if (app.jobId !== params.id) {
      skipped.push({ link_id: id, reason: "Application belongs to another job" });
    } else {
      const status = statusOf(s, app);
      // One assessment email per candidate per job; databank candidates too (section 10).
      const reason =
        app.assessment.status !== "not invited"
          ? ALREADY_SENT
          : !["applied", "sourced"].includes(status)
            ? `Already at stage '${PIPELINE_LABELS[status]}'`
            : isMatched(s, app)
              ? null
              : NOT_MATCHED;
      if (reason === null) ready.push(id);
      else skipped.push({ link_id: id, name: findCandidate(s, app.candidateId)?.profile.name, reason });
    }
  }
  // Sending uses no credits (section 10).
  await change((draft) => {
    ready.forEach((id) => moveTo(draft, id, "assessment_invited", null, member.name));
  });
  return { invited: ready.length, skipped };
});

const ALREADY_SENT = "The assessment email was already sent to this candidate for this job.";

// Select all: every candidate the email can go to, best AI Match first.
route("GET", "/jobs/:id/candidates/invitable", async ({ params }) => {
  const { s, job } = await onJob(params.id, "send_outreach", "Your role on this job does not invite candidates to the assessment.");
  return {
    link_ids: s.applications
      .filter((app) => app.jobId === job.id)
      .sort((a, b) => rank(s, job, a) - rank(s, job, b))
      .map((app) => rowOf(s, job, app))
      .filter((row) => row.can_send_assessment)
      .map((row) => row.link_id),
  };
});

// Compare candidates: 2 to 10 finished, Overall Analysis then name, no rank.
route("GET", "/jobs/:id/candidates/compare", async ({ params, query }) => {
  const { s, job } = await onJob(params.id, "view_candidate_reports", "Your role on this job does not open reports.");
  const ids = [...new Set(query.getAll("link_ids"))];
  if (ids.length < 2 || ids.length > 10) throw refuse(422, "Choose 2 to 10 candidates with a finished V-HINT Analysis.");
  const rows = ids.map((id) => {
    const app = s.applications.find((item) => item.id === id && item.jobId === job.id);
    const row = app ? rowOf(s, job, app) : null;
    if (!app || !row?.vhint_grade) throw refuse(422, "Only candidates with a finished V-HINT Analysis can be compared.");
    return { link_id: id, report_link_id: id, full_name: row.full_name, vhint_grade: row.vhint_grade, reason: (app.assessment.report?.summary ?? "").split(". ")[0] };
  });
  return { results: rows.sort((a, b) => GRADES.indexOf(a.vhint_grade as never) - GRADES.indexOf(b.vhint_grade as never) || a.full_name.localeCompare(b.full_name)) };
});

// Correct the address and send the assessment email again (`assessment_invitations.resend_invitation`).
// Every demo email is delivered, so it never goes again to the same address.
route("POST", "/pipeline/applications/:link/assessment-email", async ({ params, body }) => {
  const { s, job, app } = await onLink(params.link, "send_outreach");
  const email = (fields<{ email: string }>(body).email ?? "").trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw refuse(422, "Enter a valid email address.");
  const { status } = app.assessment;
  if (status === "not invited") throw refuse(409, "No assessment email has been sent to this candidate yet.");
  if (status !== "invited") throw refuse(409, "This candidate has already started the assessment.");
  const refused = invitationRefusal(setupOf(s, job.id));
  if (refused) throw refuse(409, refused);
  const same = (candidate: Candidate) => candidate.profile.email.toLowerCase() === email.toLowerCase();
  if (s.candidates.some((item) => item.id === app.candidateId && same(item))) {
    throw refuse(409, "The email service accepted the assessment email for this candidate, so it cannot be sent again.");
  }
  if (hasAccount(s, app.candidateId)) {
    throw refuse(409, "This candidate has already created a Vivekium account with this email, so it can no longer be changed.");
  }
  const holder = s.candidates.find(same);
  if (holder && s.applications.some((item) => item.jobId === job.id && item.candidateId === holder.id)) {
    throw refuse(409, "Another candidate on this job already uses this email address.");
  }
  await change((draft) => {
    const target = draft.applications.find((item) => item.id === app.id)!;
    if (holder) target.candidateId = holder.id;
    else draft.candidates.find((item) => item.id === app.candidateId)!.profile.email = email;
    announce(draft, target);
  });
  return { queued: true };
});

// Try again for a failed report.
route("POST", "/api/v2/vhint/links/:link/retry", async ({ params }) => {
  const { app } = await onLink(params.link, "view_candidate_reports");
  if (app.assessment.unwritten !== "failed") throw refuse(409, "This report has not failed.");
  await change((draft) => {
    const target = draft.applications.find((item) => item.id === app.id);
    if (target) target.assessment.unwritten = "writing";
  });
  return { message: "The report is being prepared again." };
});

// AI Matching: the resume check, words only -----------------------------------

route("GET", "/jobs/:id/evaluation-readiness", async ({ params }) => {
  const { s, job } = await onJob(params.id, "view_company_jobs");
  return readinessOf(s, job);
});

route("POST", "/matching/jobs/:id/run", async ({ params, body }) => {
  const { s, job } = await onJob(params.id, "trigger_matching", "Your role on this job does not run AI Matching.");
  const readiness = readinessOf(s, job);
  if (!readiness.ready) return reply(409, { detail: refusalOf(readiness), readiness });
  const count = s.applications.filter((app) => app.jobId === params.id).length;
  await change((draft) => runMatching(draft, params.id, now(), Boolean(fields<{ new_cycle: boolean }>(body).new_cycle)));
  return { candidate_count: count, task_id: `match-${params.id}-${Date.now()}` };
});

route("GET", "/matching/jobs/:id/tasks/:task", async ({ params }) => {
  const { s } = await onJob(params.id);
  const count = s.applications.filter((app) => app.jobId === params.id).length;
  return {
    task_id: params.task,
    state: "SUCCESS",
    done: true,
    stages: [
      { key: "read", label: "Reading the resumes", detail: "Every resume on this job was read again.", status: "done" },
      { key: "match", label: "Checking the Must-have skills", detail: "Each resume was checked against the job's saved skills.", status: "done" },
      { key: "rank", label: "Placing the candidates", detail: "The table is in its new order.", status: "done" },
    ],
    candidate_count: count,
    scored_count: count,
    degraded: false,
    degraded_reasons: [],
  };
});

// The databank: resumes the team adds for people who have not applied --------------------

/** The end of the address given to a resume that names none, as the product gives it. */
const NO_EMAIL = "@placeholder.invalid";

/** How long one batch may read files (`DATABANK_SECONDS`). */
const BATCH_MS = 75_000;

/** Each file on its own: one that does not open costs that file only. The person is who the resume says it is. */
route("POST", "/jobs/:id/candidates/databank", async ({ params, form }) => {
  const { s, job } = await onJob(params.id, "upload_resumes", "Your role on this job does not add candidate profiles.");
  if (!setupOf(s, job.id).publishedAt) throw refuse(409, "Publish this job first. Resumes can be uploaded only after the job is published.");
  const uploads = (form?.getAll("upload_ids") ?? []).map(String);
  if (uploads.length === 0) throw refuse(400, "Select at least one resume file.");
  if (uploads.length > 25) throw refuse(400, `Upload up to 25 resumes at a time. You selected ${uploads.length}.`);
  const deadline = Date.now() + BATCH_MS;
  const results: { filename: string; ok: boolean; identified?: boolean; email?: string; error?: string }[] = [];
  for (const upload of uploads) {
    if (Date.now() >= deadline) {
      results.push({ filename: "resume", ok: false, error: "Not read yet, because this batch ran out of time. Upload this file again." });
      continue;
    }
    let taken: TakenResume;
    try {
      taken = await readUpload(upload);
    } catch (error) {
      results.push({ filename: "resume", ok: false, error: error instanceof DemoRefusal ? error.message : "This file could not be processed. Please retry it." });
      continue;
    }
    const { filename, read } = taken;
    removeBlob(taken.key);
    if (!read) {
      results.push({ filename, ok: false, error: UNREADABLE });
      continue;
    }
    const identified = Boolean(read.email);
    const email = read.email ?? `databank+${newId("file").slice(5)}${NO_EMAIL}`;
    let error: string | undefined;
    await change((draft) => {
      const at = now();
      let candidate = draft.candidates.find((item) => item.profile.email.toLowerCase() === email);
      if (candidate && draft.applications.some((item) => item.jobId === job.id && item.candidateId === candidate!.id)) {
        error = "This candidate is already linked to this job.";
        return;
      }
      if (!candidate) {
        const profile = { ...blankProfile(read.name ?? filename.replace(/\.[^.]+$/, ""), email), ...profileFrom(read), phone: read.phone ?? "" };
        candidate = { id: newId("cand"), profile: { ...profile, resume: { fileName: filename, updatedAt: at } } };
        draft.candidates.push(candidate);
      }
      const appId = newId("app");
      draft.applications.unshift({
        id: appId, jobId: job.id, candidateId: candidate.id, stage: "Applied", outcome: null, appliedAt: at,
        history: [{ stage: "Applied", at, note: "Added from the databank." }],
        assessment: { status: "not invited", consentedAt: null, reportDownload: false, joinStay: null, turns: [], report: null },
      });
      (draft.hiring.sources ??= {})[appId] = "databank";
      (draft.hiring.statuses ??= {})[appId] = "sourced";
    });
    results.push({ filename, ok: !error, identified, email, error });
  }
  const created = results.filter((item) => item.ok).length;
  return { received: uploads.length, created, failed: uploads.length - created, results };
});

/** What the AI is doing with each resume just uploaded. The demo reads a resume
 * while it is uploaded, so nothing is ever still being read. */
route("GET", "/jobs/:id/candidates/databank/reading", async ({ params }) => {
  await onJob(params.id, "upload_resumes", "Your role on this job does not add candidate profiles.");
  return { readings: [] };
});

/** Invite sourced people to apply. Applying stays theirs to do. */
route("POST", "/jobs/:id/candidates/databank/invite", async ({ params, body }) => {
  const { s, job, member } = await onJob(params.id, "send_outreach", "Your role on this job does not contact candidates.");
  const ids = fields<{ link_ids: string[] }>(body).link_ids ?? [];
  const company = s.companies.find((item) => item.id === job.companyId);
  const results = ids.map((id) => {
    const app = s.applications.find((item) => item.id === id && item.jobId === job.id);
    if (!app || statusOf(s, app) !== "sourced") return { link_id: id, invited: false, reason: "Only a sourced candidate who has not applied can be invited to apply." };
    if (findCandidate(s, app.candidateId)?.profile.email.endsWith(NO_EMAIL)) return { link_id: id, invited: false, reason: "No email address was found on this resume, so there is nowhere to send the invitation. Add one on the candidate before inviting them." };
    return { link_id: id, invited: true, reason: null };
  });
  await change((draft) => {
    for (const { link_id, invited } of results) {
      if (!invited) continue;
      const app = draft.applications.find((item) => item.id === link_id)!;
      const candidate = findCandidate(draft, app.candidateId);
      (draft.hiring.applyInvites ??= {})[link_id] = now();
      if (candidate && company) {
        sendEmail(draft, {
          to: candidate.profile.email, toName: candidate.profile.name, from: company.name, template: "outreach",
          data: { subject: `An invitation to apply for ${job.title}`, body: `Hello ${first(candidate.profile.name)},\n\n${member.name} at ${company.name} thinks you would suit the ${job.title} role. If it interests you, you can apply from the job's page.\n\n${company.name}` },
        });
      }
    }
  });
  const invited = results.filter((item) => item.invited).length;
  return { invited, skipped: results.length - invited, results };
});

// The candidate panels (`/dashboard/...`) -------------------------------------------------

const QUESTION: Record<string, string> = {
  "Job-based requirements": "Can they do the work this job needs first?",
  "Functional alignment": "Do they fit how the teams around this role work?",
  "Business match": "Do they connect their work to what the company is trying to do?",
  "Performance outcomes": "Have they delivered results like the ones this role is judged on?",
};

const DISPOSITIONS = ["cleared", "escalated", "overridden", "rejected"];

route("GET", "/dashboard/jobs/:id/candidates/:link/profile", async ({ params }) => {
  const { app, job, s } = await onLink(params.link, "view_detailed_analysis", "Your role on this job does not read candidate reports.");
  const { read } = sharingOf(app);
  if (read) throw refuse(403, read);
  const report = app.assessment.report;
  const finding = s.hiring.findings?.[app.id];
  if (!report || setupOf(getState(), job.id).closedAt) {
    throw refuse(404, "There is no Candidate Evidence for this candidate yet. It is written once the Tatva Assessment is complete.");
  }
  const candidate = findCandidate(getState(), app.candidateId);
  return {
    artifact: "ready_pick_profile",
    evaluation_id: app.id,
    candidate_name: candidate?.profile.name ?? "Candidate",
    system_id: referenceOf(app, job),
    why_this_candidate: report.summary,
    dimensions: PARAMETERS.map((name) => ({
      dimension: name.toLowerCase().replace(/[^a-z]+/g, "_"), label: name, question: QUESTION[name],
      rating: report.parameters[name].grade, rated: report.parameters[name].grade !== null, insufficient_evidence: report.parameters[name].grade === null, evidence_refs: [report.parameters[name].note],
    })),
    category_ratings: {},
    overall_rating: report.overall,
    capped_by_must_have: false,
    confidence: null,
    insufficient_dimensions: [],
    authenticity_findings: [],
    open_flags: finding ? [{ gate: "G3_integrity", blocking: false, reasons: finding.reasons }] : [],
    under_integrity_review: Boolean(finding && !finding.disposition),
    needs_human_review: Boolean(finding),
    scorecard_version: null,
    evaluated_at: app.history.find((item) => item.stage === "Decision")?.at ?? null,
    scoring_mode: null,
  };
});

async function stageOptions(linkId: string) {
  const { app, s, member, job } = await onLink(linkId);
  const status = statusOf(s, app);
  const allowed = await permissionsOn(s, member, job);
  const locked = integrityHold(s, app);
  const can = !locked && allowed.includes("update_pipeline_status");
  return {
    stage: status, stage_label: PIPELINE_LABELS[status], stored_status: status, allowed_transitions: can ? optionsFrom(status) : [],
    can_move: can,
    // `STAGE_DISABLED_REASON` of api/dashboard.py.
    disabled_reason: can ? null : locked ?? "Moving a candidate through the pipeline is not part of this role. Ask the assigned Recruiter or an HR Manager.",
    // Without the consent only the person who can lift the lock is told of the finding.
    under_integrity_review: locked !== null && (!sharingOf(app).read || allowed.includes("integrity_disposition")),
  };
}

route("GET", "/dashboard/jobs/:id/candidates/:link/stage", ({ params }) => stageOptions(params.link));

route("POST", "/dashboard/jobs/:id/candidates/:link/stage", async ({ params, body }) => {
  await onLink(params.link, "update_pipeline_status", "Your role on this job does not make this move.");
  await changeStatus(params.link, String(fields<{ status: string }>(body).status ?? ""), null);
  return stageOptions(params.link);
});

route("POST", "/dashboard/jobs/:id/candidates/:link/integrity-disposition", async ({ params, body }) => {
  const { app } = await onLink(params.link, "integrity_disposition", "Your role does not decide integrity findings.");
  const { disposition } = fields<{ disposition: string }>(body);
  if (!disposition || !DISPOSITIONS.includes(disposition)) throw refuse(422, `Unknown disposition; expected one of [${DISPOSITIONS.map((item) => `'${item}'`).join(", ")}]`);
  if (!app.assessment.report) throw refuse(404, "Not found");
  await change((draft) => {
    const finding = draft.hiring.findings?.[app.id];
    if (finding) finding.disposition = disposition;
  });
  return { disposition, under_integrity_review: false, stage: await stageOptions(app.id) };
});

// Lifecycle emails --------------------------------------------------------------------------

const EMAIL_TEXT: Record<string, (role: string) => { subject: string; body: string }> = {
  application_confirmation: (role) => ({ subject: `We have your application for ${role}`, body: `Thank you for applying for ${role}. The hiring team is reading every application, and you will hear from us as soon as there is news.` }),
  shortlist: (role) => ({ subject: `You are shortlisted for ${role}`, body: `The team would like to meet you for the next round for ${role}. We will write with times shortly.` }),
  rejected: (role) => ({ subject: `About your application for ${role}`, body: `Thank you for your time on ${role}. We have decided not to take your application further, and we wish you well with your search.` }),
  hold: (role) => ({ subject: `Your application for ${role} is on hold`, body: `The hiring for ${role} is paused for now. Your application stays with us, and we will write as soon as it moves.` }),
  question_bank_reminder: (role) => ({ subject: `${role} needs a review`, body: `The setup for ${role} is waiting for a review before more candidates are invited.` }),
};

route("POST", "/emails/draft", async ({ body }) => {
  const given = fields<{ email_type: string; link_ids: string[] }>(body);
  const type = String(given.email_type ?? "");
  if (!EMAIL_TEXT[type]) throw refuse(422, "Choose one of the email types.");
  const drafts = [];
  const skipped = [];
  for (const id of given.link_ids ?? []) {
    try {
      const { app, s, job } = await onLink(id, "send_outreach", "Your role on this job does not contact candidates.");
      const candidate = findCandidate(s, app.candidateId);
      const company = s.companies.find((item) => item.id === job.companyId);
      const words = EMAIL_TEXT[type](job.title);
      drafts.push({
        link_id: id, candidate_id: app.candidateId, recipient_email: candidate?.profile.email ?? null, candidate_name: candidate?.profile.name ?? null,
        email_type: type, subject: words.subject, body: `Hello ${first(candidate?.profile.name ?? "there")},\n\n${words.body}\n\n${company?.name ?? ""}`.trim(),
        generated_by_ai: false,
      });
    } catch (error) {
      skipped.push({ link_id: id, reason: error instanceof Error ? error.message : "Not available." });
    }
  }
  return { email_type: type, drafts, skipped };
});

route("POST", "/emails/send", async ({ body }) => {
  const given = fields<{ email_type: string; messages: { link_id: string; subject: string; body: string }[] }>(body);
  const sendable: { app: Application; subject: string; text: string }[] = [];
  const skipped = [];
  for (const message of given.messages ?? []) {
    try {
      const { app } = await onLink(message.link_id, "send_outreach", "Your role on this job does not contact candidates.");
      if (!message.subject?.trim() || !message.body?.trim()) throw new Error("A subject and a message are both needed.");
      sendable.push({ app, subject: message.subject.trim(), text: message.body.trim() });
    } catch (error) {
      skipped.push({ link_id: message.link_id, reason: error instanceof Error ? error.message : "Not available." });
    }
  }
  await change((draft) => {
    for (const { app, subject, text } of sendable) {
      const candidate = findCandidate(draft, app.candidateId);
      const job = findJob(draft, app.jobId);
      const company = draft.companies.find((item) => item.id === job?.companyId);
      if (!candidate || !company) continue;
      sendEmail(draft, { to: candidate.profile.email, toName: candidate.profile.name, from: company.name, template: "outreach", data: { subject, body: text } });
    }
  });
  return { queued: sendable.length, skipped };
});

// Sharing with a colleague on the job ------------------------------------------------------

route("POST", "/applications/:link/share", async ({ params, body }) => {
  const given = fields<{ item: "profile" | "report"; user_id: string }>(body);
  const needs = given.item === "report" ? "share_reports" : "share_profiles";
  const { app, s, job, member } = await onLink(params.link, needs, "Your role on this job does not share this.");
  const colleague = findStaff(s, given.user_id ?? null);
  if (!colleague || colleague.status !== "active" || !reaches(s, colleague, job)) throw refuse(422, "Choose somebody on this job's team.");
  const readable = await permissionsOn(s, colleague, job);
  if (!readable.includes(given.item === "report" ? "view_candidate_reports" : "view_review_screen")) {
    throw refuse(409, `${colleague.name} may not see this on this job.`);
  }
  const candidate = findCandidate(s, app.candidateId)?.profile.name ?? "A candidate";
  const what = given.item === "report" ? "V-HINT Analysis" : "candidate profile";
  await change((draft) => {
    sendEmail(draft, {
      to: colleague.email, toName: colleague.name, from: member.name, template: "outreach",
      data: { subject: `${member.name} shared a ${what} with you`, body: `${member.name} shared ${candidate}'s ${what} for ${job.title}. Open the Candidates page to read it.` },
    });
    notify(draft, colleague.id, `${member.name} shared a ${what}`, `${candidate}, ${job.title}.`, `/org/candidates?job=${job.id}`);
  });
  return { shared: true };
});

// Team review: colleagues' opinions, in a decision vocabulary that is not a machine grade -----

function reviewsOut(s: DemoState, appId: string, viewer: StaffMember) {
  const reviews = s.hiring.reviews?.[appId] ?? [];
  const counts = (["pass", "hold", "reject"] as const).map((rating) => [rating, reviews.filter((item) => item.rating === rating).length] as const);
  const top = [...counts].sort((a, b) => b[1] - a[1])[0];
  return {
    reviews: reviews.map((item) => ({
      id: item.id, reviewer_user_id: item.reviewerId, reviewer_name: item.reviewerName, rating: item.rating, remarks: item.remarks,
      ai_rewritten_remarks: item.rewritten, is_current_user: item.reviewerId === viewer.id, created_at: item.at, updated_at: item.updatedAt,
    })),
    overall_rating: reviews.length ? top[0] : null,
    overall_remarks: null,
    review_count: reviews.length,
  };
}

route("GET", "/candidates/links/:link/team-reviews", async ({ params }) => {
  const { s, member } = await onLink(params.link);
  return reviewsOut(s, params.link, member);
});

route("PUT", "/candidates/links/:link/team-reviews", async ({ params, body }) => {
  const { member } = await onLink(params.link, "add_team_review_remark", "Your role on this job does not add a team review.");
  const given = fields<{ rating: TeamReview["rating"]; remarks: string; ai_rewritten_remarks: string | null }>(body);
  if (!["pass", "hold", "reject"].includes(String(given.rating))) throw refuse(422, "Choose Pass, Hold or Reject.");
  const remarks = given.remarks?.trim() ?? "";
  if (remarks.length < 3) throw refuse(422, "Write a few words on why.");
  await change((draft) => {
    const list = ((draft.hiring.reviews ??= {})[params.link] ??= []);
    const mine = list.find((item) => item.reviewerId === member.id);
    const at = now();
    if (mine) Object.assign(mine, { rating: given.rating, remarks, rewritten: given.ai_rewritten_remarks ?? null, updatedAt: at });
    else list.push({ id: newId("review"), reviewerId: member.id, reviewerName: member.name, rating: given.rating!, remarks, rewritten: given.ai_rewritten_remarks ?? null, at, updatedAt: at });
  });
  return reviewsOut(getState(), params.link, member);
});

/** Tidied by rule, with no model behind it, and it says so (`used_ai: false`). */
route("POST", "/candidates/links/:link/team-reviews/rewrite", async ({ params, body }) => {
  await onLink(params.link, "add_team_review_remark");
  const text = String(fields<{ remarks: string }>(body).remarks ?? "").trim().replace(/\s+/g, " ");
  const tidy = text.charAt(0).toUpperCase() + text.slice(1);
  return { rewritten_remarks: /[.!?]$/.test(tidy) ? tidy : `${tidy}.`, used_ai: false };
});

// Resumes, read through the authorized route ---------------------------------------------

async function resume(linkId: string, download: boolean) {
  const { app, s } = await onLink(linkId, "view_review_screen", "Your role on this job does not open candidate profiles.");
  if (download) await onLink(linkId, "download_profiles", "Your role on this job does not download candidate profiles.");
  const candidate = findCandidate(s, app.candidateId);
  if (!candidate?.profile.resume) throw refuse(404, "Resume not found");
  const name = candidate.profile.resume.fileName;
  if (candidate.id === JOHN) return file(await (await fetch("/demo/john-doe-resume.pdf")).blob(), name, "application/pdf");
  const { profile } = candidate;
  const lines = [
    profile.name, profile.headline, `${profile.city}. ${profile.email}. ${profile.phone}`, "", profile.summary, "", "Experience",
    ...profile.experience.flatMap((item) => [`${item.title}, ${item.company} (${item.from} to ${item.to})`, item.work]),
    "", "Education", ...profile.education.map((item) => `${item.degree}, ${item.school}`),
    "", "Skills", profile.skills.join(", "), "", "Sample resume of an invented person.",
  ];
  return file(textPdf(lines), name, "application/pdf");
}

for (const reading of ["resume-file", "resume-preview"]) route("GET", `/candidates/profiles/:link/${reading}`, ({ params, query }) => resume(params.link, query.get("download") === "true"));

route("GET", "/candidates/:id/photo", async ({ params }) => {
  const { candidate } = await onCandidate(params.id, "view_review_screen");
  const photo = photoOf(candidate);
  if (!photo) throw refuse(404, "Candidate not found");
  return reply(200, photo, { "Content-Type": photo.type || "image/jpeg" });
});

// Background verification: the candidate's last two employers --------------------------------

/** A candidate this person may read: one with an application on a job they reach. */
async function onCandidate(candidateId: string, capability?: string, sentence?: string) {
  const member = me();
  const s = getState();
  const app = s.applications.find((item) => item.candidateId === candidateId && reaches(s, member, findJob(s, item.jobId)!));
  const candidate = findCandidate(s, candidateId);
  if (!app || !candidate) throw refuse(404, "Not found");
  const { job } = await onJob(app.jobId, capability, sentence);
  return { s, member, candidate, job };
}

const notSent = (check: EmploymentCheck) => !check.sentAt;

function verificationStatus(check: EmploymentCheck | undefined) {
  if (!check) return "not_started";
  if (check.decision) return check.decision.verified ? "verified" : "not_verified";
  return "pending";
}

function bgvOf(s: DemoState, candidateId: string) {
  const candidate = findCandidate(s, candidateId);
  const checks = s.hiring.checks.filter((item) => item.candidateId === candidateId);
  const unasked = candidate ? employersToAsk(s, candidate) : [];
  const verifications = [
    ...checks.map((check) => ({
      id: check.id,
      employment: { id: check.id, employer_name: check.employer, designation: check.title, started_on: check.from, ended_on: check.to, hr_name: `${check.employer} HR`, hr_email: check.hrEmail },
      status: verificationStatus(check),
      conversation_id: null,
      first_sent_at: check.sentAt || null,
      responded_at: check.answeredAt,
      decided_at: check.decision?.at ?? null,
      decided_by_name: check.decision?.by ?? null,
      decision_note: check.decision?.note ?? null,
    })),
    ...unasked.map((job) => {
      const id = `unasked~${candidateId}~${encodeURIComponent(job.company)}`;
      return {
        id,
        employment: { id, employer_name: job.company, designation: job.title, started_on: job.from, ended_on: job.to, hr_name: `${job.company} HR`, hr_email: null },
        status: "not_started", conversation_id: null, first_sent_at: null, responded_at: null, decided_at: null, decided_by_name: null, decision_note: null,
      };
    }),
  ].slice(0, 2);
  const states = verifications.map((item) => item.status);
  const status = !verifications.length
    ? "not_required"
    : states.includes("not_verified") ? "not_verified"
    : states.every((item) => item === "verified") ? "verified"
    : states.every((item) => item === "not_started") ? "not_started" : "pending";
  return { candidate, verifications, status };
}

route("GET", "/bgv/candidates/:id", async ({ params }) => {
  const { s, candidate } = await onCandidate(params.id, "view_bgv", "Your role on this job does not read verification.");
  const { verifications, status } = bgvOf(s, candidate.id);
  return {
    candidate_id: candidate.id,
    candidate_name: candidate.profile.name,
    background: verifications.length ? "experienced" : "fresher",
    required: verifications.length > 0,
    status,
    employer_count: verifications.length,
    verified_count: verifications.filter((item) => item.status === "verified").length,
    verifications,
    offer_blocked_reason: null,
  };
});

const slug = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "employer";

/** Start: a verification row for each unasked employer, ready for its email. */
route("POST", "/bgv/candidates/:id/initiate", async ({ params }) => {
  const { s, candidate } = await onCandidate(params.id, "manage_bgv", "Your role on this job does not start verification.");
  if (candidate.id === JOHN && !s.consents.find((consent) => consent.key === "hr_contact_dpdp")?.given) {
    throw refuse(409, `${candidate.profile.name} has not agreed to their previous employers being contacted.`);
  }
  await change((draft) => {
    for (const job of employersToAsk(draft, findCandidate(draft, candidate.id)!)) {
      const token = newId("check");
      draft.hiring.checks.push({
        id: token, token, candidateId: candidate.id, employer: job.company, title: job.title, from: job.from, to: job.to,
        hrEmail: `hr@${slug(job.company)}.example`, sentAt: "", answeredAt: null, answers: {},
      });
    }
  });
  return { started: true };
});

async function onCheck(id: string, capability: string) {
  const check = getState().hiring.checks.find((item) => item.id === id);
  if (!check) throw refuse(404, "Not found");
  return { check, ...(await onCandidate(check.candidateId, capability, "Your role on this job does not manage verification.")) };
}

function draftFor(check: EmploymentCheck, candidate: Candidate, company: string, member: StaffMember) {
  return {
    verification_id: check.id,
    subject: `Employment verification for ${candidate.profile.name}`,
    body: `Hello ${check.employer} HR team,\n\n${candidate.profile.name} has named ${check.employer} as an employer (${check.title}, ${check.from} to ${check.to}) and agreed that ${company} may ask you to confirm it.\n\nThe link in this email opens a short form with a few statements to confirm.\n\nThank you,\n${member.name}\n${company}`,
    generated_by_ai: false,
  };
}

route("POST", "/bgv/verifications/:id/draft", async ({ params }) => {
  const { check, candidate, member, s, job } = await onCheck(params.id, "manage_bgv");
  return draftFor(check, candidate, s.companies.find((item) => item.id === job.companyId)?.name ?? "", member);
});

route("POST", "/bgv/verifications/:id/send", async ({ params, body }) => {
  const { check, candidate, s, job } = await onCheck(params.id, "manage_bgv");
  if (check.answeredAt) throw refuse(409, "This employer has already answered.");
  const given = fields<{ subject: string; body: string }>(body);
  if (!given.subject?.trim() || !given.body?.trim()) throw refuse(422, "A subject and a message are both needed.");
  const company = s.companies.find((item) => item.id === job.companyId)?.name ?? "";
  await change((draft) => {
    const own = draft.hiring.checks.find((item) => item.id === check.id)!;
    own.sentAt = now();
    sendEmail(draft, {
      to: own.hrEmail, toName: `${own.employer} HR`, from: company, template: "employment_check",
      data: { company, candidate: candidate.profile.name, candidateId: candidate.id, employer: own.employer, link: `/verify-employment/${own.token}` },
    });
  });
  return { sent: true };
});

route("POST", "/bgv/verifications/:id/decision", async ({ params, body }) => {
  const { check, member } = await onCheck(params.id, "manage_bgv");
  if (notSent(check)) throw refuse(409, "Send the verification request before recording a decision.");
  const given = fields<{ verified: boolean; note: string | null }>(body);
  await change((draft) => {
    const own = draft.hiring.checks.find((item) => item.id === check.id)!;
    own.decision = { verified: Boolean(given.verified), note: given.note?.trim() || null, by: member.name, at: now() };
  });
  return { decided: true };
});

const FIELD_ANSWER: Record<string, string> = { duration: "period", designation: "title", compensation: "pay" };

/** What each employer replied, shown only to those who read verification findings. */
route("GET", "/candidates/:id/bgv", async ({ params }) => {
  const { s, candidate } = await onCandidate(params.id, "view_bgv_findings", "Your role on this job does not read verification findings.");
  const inquiries = s.hiring.checks
    .filter((check) => check.candidateId === candidate.id && check.sentAt)
    .map((check) => ({
      shared: true as const,
      employer_name: check.employer,
      departmental_email: check.hrEmail,
      domain_match_result: "matched" as const,
      status: check.answeredAt ? "parsed" : "dispatched",
      inquiry_sent_at: check.sentAt,
      response_received_at: check.answeredAt,
      parsed_fields: check.answeredAt
        ? Object.fromEntries(Object.entries(FIELD_ANSWER).map(([field, key]) => [field, key in check.answers ? (check.answers[key] ? "Confirmed by the employer" : "Not confirmed by the employer") : null]))
        : null,
    }));
  const consent = s.consents.find((item) => item.key === "hr_contact_dpdp");
  return {
    inquiries,
    consent_items: consent && candidate.id === JOHN ? [{ key: consent.key, stage: "Profile", text: consent.text, consented_at: consent.history.at(-1)?.at ?? null }] : [],
  };
});

// What was read in the candidate's projects -------------------------------------------------

route("GET", "/candidates/:id/project-evidence", async ({ params }) => {
  const { candidate } = await onCandidate(params.id, "view_review_screen");
  return hiringEvidence(projectsOf(candidate));
});

/** The demo does its slow work at once, so every job it is asked about has finished. */
function finished(id: string, resourceType: string | null, resourceId: string | null) {
  const at = now();
  return {
    job_id: id, kind: resourceType ?? "work", resource_type: resourceType, resource_id: resourceId, state: "succeeded", terminal: true, stage: null,
    message: "Finished.", queued_at: at, started_at: at, heartbeat_at: at, updated_at: at, completed_at: at, attempts: 1, failure_class: null,
    next_retry_at: null, percent: null, estimate: null, can_retry: false,
  };
}

route("GET", "/job-status/resource/:type/:id", ({ params }) => {
  me();
  return finished(`status-${params.type}-${params.id}`, params.type, params.id);
});
route("POST", "/job-status/:id/retry", ({ params }) => {
  me();
  return finished(params.id, null, null);
});

// The workspace search box --------------------------------------------------------------------

route("GET", "/search", ({ query }) => {
  const member = me();
  const s = getState();
  const q = (query.get("q") ?? "").trim().toLowerCase();
  if (q.length < 2) return { jobs: [], candidates: [] };
  const jobs = jobsFor(s, member);
  const ids = new Set(jobs.map((job) => job.id));
  return {
    jobs: jobs.filter((job) => job.title.toLowerCase().includes(q)).slice(0, 8).map((job) => ({ id: job.id, title: job.title, archived: Boolean(setupOf(s, job.id).archivedAt) })),
    candidates: s.applications
      .filter((app) => ids.has(app.jobId) && `${findCandidate(s, app.candidateId)?.profile.name ?? ""}`.toLowerCase().includes(q))
      .slice(0, 8)
      .map((app) => ({ candidate_id: app.candidateId, name: findCandidate(s, app.candidateId)?.profile.name ?? "", job_id: app.jobId, job_title: findJob(s, app.jobId)?.title ?? "" })),
  };
});

