// What every candidate route needs: who is signed in, their applications, and
// how the demo's five stages read as the product's pipeline statuses.
import { getState, update } from "@/lib/demo-sim/store";
import { findCandidate, findCompany, findJob } from "@/lib/demo-sim/actions";
import { setupOf } from "@/lib/demo-sim/hiring";
import { blankProfile } from "@/lib/demo-sim/seed";
import type { Application, Candidate, DemoState, Job, Stage } from "@/lib/demo-sim/types";
import { PIPELINE_LABELS, type PipelineStage, type PortalJob } from "@/lib/types";
import { DemoRefusal, refuse } from "../router";
import { companySlug } from "./workspace-shared";
import { signedIn } from "../session";
import { requireSession } from "./auth";

const DAY = 86_400_000;
export const now = () => new Date().toISOString();
export const addDays = (iso: string, days: number) => new Date(new Date(iso).getTime() + days * DAY).toISOString();

/** The signed-in candidate's id, or the refusal the server gives anyone else. */
export function myId(): string {
  requireSession();
  const who = signedIn();
  if (who?.portal !== "candidate") throw refuse(403, "This page is for candidates.");
  return who.personaId;
}

export function me(state: DemoState = getState()): Candidate {
  const id = myId();
  const candidate = findCandidate(state, id);
  if (candidate) return candidate;
  // A sample person whose profile was deleted starts again from nothing, as
  // somebody returning to the product does.
  const persona = state.personas.find((item) => item.id === id && item.portal === "candidate");
  if (!persona) throw refuse(404, "Your profile was not found.");
  const fresh: Candidate = { id, profile: blankProfile(persona.name, persona.email) };
  if (state !== getState()) {
    state.candidates.unshift(fresh);
    return fresh;
  }
  update((draft) => {
    draft.candidates.unshift(structuredClone(fresh));
  });
  return findCandidate(getState(), id) ?? fresh;
}

/** One of my applications; anyone else's reads as not found. */
export function myApplication(state: DemoState, linkId: string): Application {
  const id = myId();
  const application = state.applications.find((item) => item.id === linkId && item.candidateId === id);
  if (!application) throw refuse(404, "Not found");
  return application;
}

export const mine = (state: DemoState): Application[] => {
  const id = myId();
  return state.applications.filter((item) => item.candidateId === id);
};

/** The posting window: thirty days live, then five days of grace (spec 2.2). */
export function postingWindow(job: Job) {
  const start = job.postedAt || now();
  const end = addDays(start, 30);
  const grace = addDays(start, 35);
  const status =
    job.status === "Open" && Date.now() <= new Date(end).getTime()
      ? "active"
      : job.status === "Draft"
        ? "scheduled"
        : Date.now() <= new Date(grace).getTime()
          ? "grace_period"
          : "closed";
  return { start, end, grace, status } as const;
}

/** The job as the candidate portal shows it: no skill tiers, no pay, no grades of anyone. */
export function portalJob(state: DemoState, job: Job): PortalJob & Record<string, unknown> {
  const company = findCompany(state, job.companyId);
  const application = state.applications.find((item) => item.jobId === job.id && item.candidateId === signedIn()?.personaId);
  return {
    id: job.id,
    title: job.title,
    department: job.department,
    company_name: company?.name,
    tenant_name: company?.name,
    company_slug: company ? companySlug(company) : null,
    status: job.status === "Open" ? "published" : job.status.toLowerCase(),
    jd_json: { ...job.jd, location: job.location, work_mode: job.mode },
    assessment_grade: setupOf(state, job.id).grade || null,
    company_about: company?.about ?? null,
    company_culture: company?.culture ?? null,
    company_industry: company?.industry ?? null,
    company_benefits: company?.benefits ?? null,
    already_applied: Boolean(application),
    application_id: application?.id ?? null,
  };
}

/** Jobs a candidate may open: published ones, and any they already applied to. */
export function visibleJob(state: DemoState, jobId: string): Job {
  const job = findJob(state, jobId);
  const applied = job && state.applications.some((item) => item.jobId === job.id && item.candidateId === signedIn()?.personaId);
  if (!job || (job.status !== "Open" && !applied)) throw refuse(404, "Job not found");
  return job;
}

/** The pipeline status a demo stage stands for, as the product names it. */
export function pipelineStatus(state: DemoState, application: Application): PipelineStage {
  const { stage, assessment, outcome } = application;
  switch (stage) {
    case "Applied":
      return "applied";
    case "In process":
      return assessment.status === "complete" ? "assessment_completed" : "shortlisted";
    case "Action needed":
      return assessment.status === "in progress" ? "assessment_in_progress" : "assessment_invited";
    case "Decision": {
      const choice = state.hiring.decisions[application.id]?.choice ?? "";
      if (choice.startsWith("Proceed")) return "shortlisted";
      if (choice === "Hold") return "hold";
      return "assessment_completed";
    }
    case "Closed":
      return outcome === "Selected" ? "joined" : "rejected";
  }
}

const HISTORY_STATUS: Record<Stage, PipelineStage> = {
  Applied: "applied",
  "In process": "shortlisted",
  "Action needed": "assessment_invited",
  Decision: "assessment_completed",
  Closed: "rejected",
};

/** The status history, oldest first, in the product's own labels. */
export function timeline(state: DemoState, application: Application) {
  return application.history.map((entry, index) => {
    const last = index === application.history.length - 1;
    const status = last ? pipelineStatus(state, application) : HISTORY_STATUS[entry.stage];
    return { status, label: PIPELINE_LABELS[status], at: entry.at };
  });
}

/** An old demo address, as the product page it stands for. */
export function productPath(href: string | null): string | null {
  if (!href) return null;
  return href
    .replace(/^\/demo-sim\/candidate\/assessment\/([^/?#]+)/, "/portal/assessments/$1")
    .replace(/^\/demo-sim\/candidate\/applications/, "/portal/applications")
    .replace(/^\/demo-sim\/candidate\/messages\?thread=/, "/portal/messages?conversation=")
    .replace(/^\/demo-sim\/candidate\/messages/, "/portal/messages")
    .replace(/^\/demo-sim\/candidate\/profile/, "/portal/profile")
    .replace(/^\/demo-sim\/candidate\/jobs\/([^/?#]+)/, "/apply/$1")
    .replace(/^\/demo-sim\/candidate\/?$/, "/portal");
}

/**
 * Change the demo data, or refuse as the server would. The sample actions
 * throw a plain Error with the sentence a person reads; that becomes a 409
 * carrying the same sentence, and nothing is saved.
 */
export function change<T>(recipe: (draft: DemoState) => T): T {
  let result: T | undefined;
  try {
    update((draft) => {
      result = recipe(draft);
    });
  } catch (error) {
    if (error instanceof DemoRefusal) throw error;
    throw refuse(409, error instanceof Error ? error.message : String(error));
  }
  return result as T;
}

/** A required field of a multipart or JSON body, as a trimmed string. */
export function field(source: FormData | null | undefined, body: unknown, key: string): string {
  const fromForm = source?.get(key);
  if (typeof fromForm === "string") return fromForm.trim();
  const value = body && typeof body === "object" ? (body as Record<string, unknown>)[key] : undefined;
  return typeof value === "string" ? value.trim() : value === undefined || value === null ? "" : String(value);
}
