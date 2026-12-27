// Demo backend routes: the company's jobs. Creating, editing, the Skills, the
// posting, publishing, closing and archiving, and each job's team and access.
// The candidates of a job are in `jobs-candidates.ts`. See ../README.md.
import { demoJobApprovals, demoTeam, openTeam, seatNamed } from "@/lib/demo-sim/access";
import { findCompany } from "@/lib/demo-sim/actions";
import {
  closeJob, createJob, draftJd, draftSkills, duplicateJob, publishBlockers, publishJob, saveDetails, saveJd, saveSkills, setArchived, setupOf,
  seatOn, syncStatus,
} from "@/lib/demo-sim/hiring";
import { newSetup, type Bucket, type JobSetup } from "@/lib/demo-sim/seed-hiring";
import { saveRequisition } from "@/lib/demo-sim/intelligence";
import { getState, newId } from "@/lib/demo-sim/store";
import type { DemoState, Job } from "@/lib/demo-sim/types";
import { departmentsOf, holds, needReportsForNewJob } from "@/lib/demo-sim/workspace";
import type { HiringTeamMember } from "@/lib/types";
import type { TeamChange, WorkflowType } from "@/lib/job-access";
import { refuse, reply, route } from "../router";
import {
  MODE_OF, approvalsFor, frozenOf, isPublished, jobOut, jobsFor, markdownOf, narrativeOf, now, onJob, permissionsOn, postingOf, sectionsOf, validityOf,
} from "./jobs-shared";
import { attempt, change, fields, me } from "./workspace-shared";
import "./jobs-candidates";

const V2 = "/api/v2/assessments/jobs";

/** A recipe on one job's setup, refused as the server would refuse. */
const onSetup = (jobId: string, recipe: (setup: JobSetup, draft: DemoState) => void) =>
  change((draft) => recipe((draft.hiring.setups[jobId] ??= newSetup()), draft));

const job = (jobId: string) => jobOut(getState(), getState().jobs.find((item) => item.id === jobId) as Job);

// The list, and a new job -----------------------------------------------------

route("GET", "/jobs", ({ query }) => {
  const s = getState();
  const archived = query.get("include_archived") === "true";
  return jobsFor(s, me())
    .filter((item) => archived || !setupOf(s, item.id).archivedAt)
    .map((item) => jobOut(s, item));
});

route("GET", "/jobs/reporting-to-options", () => ({
  options: ["Engineering Manager", "Head of Engineering", "Head of Planning", "Finance Controller", "HR Head", "Chief Executive Officer"],
  other_value: "Others",
}));

// Every Northwind job has a valid status, so nothing needs tidying.
route("GET", "/jobs/setup/status-hygiene", () => ({ jobs: [], total_unresolved: 0 }));

interface Brief {
  title: string; department: string | null; grade: string | null; skills: string[]; duties: string | null; reporting_to: string | null;
  experience_min_years: number | null; experience_max_years: number | null;
}

const band = (min?: number | null, max?: number | null) => (min != null && max != null ? `${min} to ${max} years` : min != null ? `${min}+ years` : "");

/** Written from what was typed, with no model behind it, so it says it is a template (rule 6). */
route("POST", "/jobs/generate-jd", ({ body }) => {
  needReportsForNewJob(getState(), me().companyId);
  const brief = fields<Brief>(body);
  if (!brief.title?.trim()) throw refuse(422, "Give the job a title.");
  const jd = draftJd(
    { title: brief.title.trim(), department: brief.department || "hiring", reportingTo: brief.reporting_to ?? "" },
    brief.skills ?? [],
    brief.duties ?? "",
    band(brief.experience_min_years, brief.experience_max_years),
  );
  return { jd_markdown: markdownOf(jd), jd_draft_id: null, role_classification: null, credit_cost_per_report: null, generated_by_ai: false };
});

interface JobBody {
  title: string; department_id: string | null; grade: string; requirement_period: string | null; experience_min_years: number | null;
  experience_max_years: number | null; jd_markdown: string | null; reporting_to: string | null; pay_min_inr: number | null; pay_max_inr: number | null;
  work_mode: string | null; work_location: string | null; hiring_team: HiringTeamMember[];
  about_company: string | null; work_life: string | null; benefits: string | null;
  requisition: Record<string, unknown> | null;
}

function checkPay(given: Partial<JobBody>) {
  if (given.pay_min_inr != null && given.pay_max_inr != null && given.pay_min_inr > given.pay_max_inr) {
    throw refuse(422, "The lowest pay is above the highest pay.");
  }
}

route("POST", "/jobs", async ({ body }) => {
  const member = me();
  if (!holds(member, "create_job")) throw refuse(403, "Your role does not create jobs.");
  needReportsForNewJob(getState(), member.companyId);
  const given = fields<JobBody>(body);
  if (!given.title?.trim()) throw refuse(422, "Give the job a title.");
  if (!given.grade) throw refuse(422, "Choose the job level.");
  checkPay(given);
  const markdown = given.jd_markdown?.trim() ?? "";
  const parsed = sectionsOf(markdown);
  const company = findCompany(getState(), member.companyId);
  let id = "";
  await change((draft) => {
    id = createJob(
      draft,
      {
        title: given.title!.trim(),
        department: given.department_id ?? "",
        location: given.work_location?.trim() || company?.location || "India",
        mode: MODE_OF[given.work_mode ?? ""] ?? "Hybrid",
        grade: given.grade!,
        period: given.requirement_period ?? "",
        reportingTo: given.reporting_to ?? "",
      },
      {
        description: parsed.description ?? "",
        responsibilities: parsed.responsibilities ?? [],
        education: parsed.education ?? "",
        experience_years: band(given.experience_min_years, given.experience_max_years) || (parsed.experience_years ?? ""),
        skills: parsed.skills ?? [],
      },
    );
    Object.assign(draft.hiring.setups[id], {
      jdMarkdown: markdown || undefined,
      experience: [given.experience_min_years ?? null, given.experience_max_years ?? null],
      pay: [given.pay_min_inr ?? null, given.pay_max_inr ?? null],
      workMode: given.work_mode ?? null,
      location: given.work_location?.trim() || null,
      hiringTeam: given.hiring_team ?? [],
    });
    openTeam(draft, id, given.hiring_team ?? []);
    // The Intelligence Dashboard reads the requisition the Create job page sends with the draft.
    if (given.requisition) saveRequisition(draft, member, id, given.requisition);
  });
  return reply(201, job(id));
});

// One job -------------------------------------------------------------------------

route("GET", "/jobs/:id", async ({ params }) => {
  const { s, job: found } = await onJob(params.id);
  return jobOut(s, found);
});

route("GET", "/jobs/:id/access", async ({ params }) => {
  const { s, member, job: found } = await onJob(params.id);
  const seat = seatOn(s, member, found.id);
  return { permissions: await permissionsOn(s, member, found), job_role: seat?.role ?? null, reach: seat ? "assigned" : "company" };
});

route("PATCH", "/jobs/:id/jd", async ({ params, body }) => {
  await onJob(params.id, "edit_job_description");
  const markdown = String(fields<{ jd_markdown: string }>(body).jd_markdown ?? "");
  const parsed = sectionsOf(markdown);
  await change((draft) => {
    saveJd(draft, params.id, {
      description: parsed.description ?? "",
      responsibilities: parsed.responsibilities ?? [],
      education: parsed.education ?? "",
      experience_years: parsed.experience_years || (draft.jobs.find((item) => item.id === params.id)?.jd.experience_years ?? ""),
    });
    const found = draft.jobs.find((item) => item.id === params.id);
    if (found && parsed.skills?.length) found.jd.skills = parsed.skills;
    draft.hiring.setups[params.id].jdMarkdown = markdown;
  });
  return job(params.id);
});

route("PATCH", "/jobs/:id", async ({ params, body }) => {
  const { s, job: found } = await onJob(params.id, "edit_job_description");
  const given = fields<JobBody>(body);
  checkPay(given);
  const setup = setupOf(s, found.id);
  const { frozen, frozen_reason } = frozenOf(s, found.id);
  const department = given.department_id === undefined ? found.department : given.department_id ?? "";
  const touchesFrozen =
    (given.title !== undefined && given.title !== found.title) ||
    (given.grade !== undefined && given.grade !== setup.grade) ||
    given.experience_min_years !== undefined || given.experience_max_years !== undefined;
  if (frozen && touchesFrozen) throw refuse(409, frozen_reason);
  await change((draft) => {
    const details = {
      title: given.title?.trim() || found.title,
      department,
      location: given.work_location?.trim() || found.location,
      mode: MODE_OF[given.work_mode ?? ""] ?? found.mode,
      grade: given.grade ?? setup.grade,
      period: given.requirement_period ?? setup.period,
      reportingTo: setup.reportingTo,
    };
    const target = draft.jobs.find((item) => item.id === found.id)!;
    const own = draft.hiring.setups[found.id];
    if (frozen) {
      // The company sections and the facts stay editable on a frozen job.
      if (department !== target.department && !departmentsOf(draft, target.companyId).includes(department)) {
        throw new Error("Choose one of your company's departments. Your Super Admin adds them on the Hiring Team page.");
      }
      Object.assign(target, { department, location: details.location, mode: details.mode });
      own.period = details.period;
    } else {
      saveDetails(draft, found.id, details);
      if (given.experience_min_years !== undefined || given.experience_max_years !== undefined) {
        own.experience = [given.experience_min_years ?? null, given.experience_max_years ?? null];
      }
    }
    if (given.pay_min_inr !== undefined || given.pay_max_inr !== undefined) own.pay = [given.pay_min_inr ?? null, given.pay_max_inr ?? null];
    if (given.work_mode !== undefined) own.workMode = given.work_mode;
    if (given.work_location !== undefined) own.location = given.work_location?.trim() || null;
    if (given.hiring_team !== undefined) {
      own.hiringTeam = given.hiring_team;
      seatNamed(draft, found.id, given.hiring_team);
    }
    const sections = { ...(own.sections ?? {}) };
    for (const key of ["about_company", "work_life", "benefits"] as const) {
      if (given[key] === undefined) continue;
      const text = given[key]?.trim();
      // The same text as the company's is no override.
      if (!text || text === narrativeOf(draft, target, { ...own, sections: {} })[key]) delete sections[key];
      else sections[key] = text;
    }
    own.sections = sections;
  });
  return job(found.id);
});

route("POST", "/jobs/:id/publish", async ({ params }) => {
  await onJob(params.id, "publish_job", "Your role on this job does not publish it.");
  await change((draft) => publishJob(draft, params.id));
  return job(params.id);
});

route("POST", "/jobs/:id/close", async ({ params, body }) => {
  const { s } = await onJob(params.id, "close_job", "Your role on this job does not close it.");
  const setup = setupOf(s, params.id);
  if (!setup.publishedAt) throw refuse(409, "Only a published job can be closed.");
  if (setup.closedAt) throw refuse(409, "This job is already closed.");
  const reason = fields<{ reason: string | null }>(body).reason?.trim() || null;
  await change((draft) => {
    closeJob(draft, params.id);
    draft.hiring.setups[params.id].closedReason = reason;
  });
  return job(params.id);
});

// Hold, remove the hold or the close, activate as new (build document section 9) ----
// The server's sentences (`services/job_lifecycle.py`), rendered verbatim by the job page.
export const OVER_DETAIL =
  "30 days are over for this job, so it will be activated as a new job. Your existing candidates will be available, and new V-HINT reports will use credits.";
const NOT_OVER_DETAIL = "This job still has days left. Remove the hold or the close to continue it.";

const LIFECYCLE: Record<string, (setup: JobSetup) => void> = {
  "put-on-hold": (setup) => {
    if (!setup.publishedAt) throw refuse(409, "This job has never been published, so there is nothing to hold.");
    if (setup.heldAt) throw refuse(409, "This job is already on hold.");
    setup.heldAt = now();
  },
  "remove-hold": (setup) => {
    if (!setup.heldAt) throw refuse(409, "This job is not on hold.");
    if (validityOf(setup).state === "over") throw refuse(409, OVER_DETAIL);
    setup.heldAt = null;
  },
  "remove-close": (setup) => {
    if (!setup.closedAt) throw refuse(409, "This job is not closed.");
    if (validityOf(setup).state === "over") throw refuse(409, OVER_DETAIL);
    setup.closedAt = null;
    setup.closedReason = null;
  },
};

for (const [action, apply] of Object.entries(LIFECYCLE)) {
  route("POST", `/jobs/:id/${action}`, async ({ params }) => {
    await onJob(params.id, "close_job", "Your role on this job does not hold or close it.");
    await change((draft) => {
      const setup = draft.hiring.setups[params.id] ??= newSetup();
      apply(setup);
      syncStatus(draft.jobs.find((item) => item.id === params.id)!, setup);
    });
    return job(params.id);
  });
}

/** After its 30 days: a new draft with a new reference, linked to the earlier job, carrying its candidates. */
route("POST", "/jobs/:id/activate-as-new", async ({ params }) => {
  const { member } = await onJob(params.id, "close_job", "Your role on this job does not activate it as a new job.");
  if (!holds(member, "create_job")) throw refuse(403, "Your role does not create jobs.");
  if (validityOf(setupOf(getState(), params.id)).state !== "over") throw refuse(409, NOT_OVER_DETAIL);
  needReportsForNewJob(getState(), member.companyId);
  let id = "";
  await change((draft) => {
    const earlier = draft.jobs.find((item) => item.id === params.id)!;
    id = duplicateJob(draft, params.id);
    draft.jobs.find((item) => item.id === id)!.title = earlier.title;
    Object.assign(draft.hiring.setups[id], { heldAt: null, renewedAt: null, closedReason: null, previousJobId: params.id });
    const at = now();
    for (const carried of draft.applications.filter((item) => item.jobId === params.id)) {
      draft.applications.push({
        id: newId("app"), jobId: id, candidateId: carried.candidateId, stage: "Applied", outcome: null, appliedAt: at,
        history: [{ stage: "Applied", at, note: "From the earlier job" }],
        assessment: { status: "not invited", consentedAt: null, reportDownload: false, joinStay: null, turns: [], report: null },
      });
    }
  });
  return reply(201, job(id));
});

// Archive and restore, the one route the Jobs page builds from `/jobs/{id}/{action}`.
const ARCHIVE: Record<string, boolean> = { archive: true, restore: false };

async function setArchive(jobId: string, action: string) {
  if (!(action in ARCHIVE)) throw refuse(404, "Not found");
  await onJob(jobId, "delete_job", "Your role on this job does not archive it.");
  await change((draft) => setArchived(draft, jobId, ARCHIVE[action]));
  return job(jobId);
}

// What candidates read, before they read it ------------------------------------------

route("GET", `${V2}/:id/setup`, async ({ params }) => {
  const { s, job: found } = await onJob(params.id);
  const setup = setupOf(s, found.id);
  const missing = publishBlockers(found, setup);
  const published = isPublished(setup);
  const lock = frozenOf(s, found.id);
  return {
    job_id: found.id,
    jd_ready: Boolean(found.jd.description.trim()),
    skills_draft_status: "drafted",
    skills_saved: setup.skillsSaved,
    skills_locked: lock.frozen,
    grade_locked: lock.frozen,
    published,
    ready_for_candidates: published,
    publish_blocked_reason: published ? null : setup.archivedAt ? "Restore this job before publishing it." : missing.length ? `Before this job can be published, ${missing.join("; ")}.` : null,
    ...lock,
  };
});

route("GET", `${V2}/:id/posting-preview`, async ({ params }) => {
  const { s, job: found } = await onJob(params.id);
  const out = jobOut(s, found);
  const setup = setupOf(s, found.id);
  const missing = publishBlockers(found, setup);
  return {
    job_id: found.id,
    title: found.title,
    department: found.department,
    job_level: out.grade,
    pay_min_inr: out.pay_min_inr,
    pay_max_inr: out.pay_max_inr,
    work_mode: out.work_mode,
    work_location: out.work_location,
    experience_band: band(out.experience_min_years, out.experience_max_years) || null,
    jd_markdown: out.jd_markdown,
    company_name: findCompany(s, found.companyId)?.name ?? null,
    about_company: out.about_company,
    work_life: out.work_life,
    benefits: out.benefits,
    skills_saved: setup.skillsSaved,
    published: isPublished(setup),
    public_application_url: out.public_application_url,
    publish_blocked_reason: isPublished(setup) || !missing.length ? null : `Before this job can be published, ${missing.join("; ")}.`,
    ...frozenOf(s, found.id),
  };
});

// The Skills ---------------------------------------------------------------------------

const BUCKET_OF: Record<string, Bucket> = { must_have: "must", nice_to_have: "nice", behavioural: "behavioural" };
const BUCKET_NAME: Record<Bucket, string> = { must: "must_have", nice: "nice_to_have", behavioural: "behavioural" };
const BUCKET_CAPABILITY: Record<Bucket, string> = { must: "edit_must_have_skills", nice: "edit_nice_to_have_skills", behavioural: "edit_behavioural_competencies" };
const MAX = 5;

async function skillsOut(jobId: string) {
  const { s, member, job: found } = await onJob(jobId);
  const setup = setupOf(s, jobId);
  const allowed = await permissionsOn(s, member, found);
  const lock = frozenOf(s, jobId);
  const fromJd = new Set(found.jd.skills.map((name) => name.toLowerCase()));
  const source = (name: string) => (fromJd.has(name.toLowerCase()) ? "jd" : "team");
  const buckets = Object.fromEntries(
    (Object.keys(BUCKET_NAME) as Bucket[]).map((bucket) => [
      BUCKET_NAME[bucket],
      setup.skills[bucket].map((name) => ({ id: `${BUCKET_NAME[bucket]}:${encodeURIComponent(name)}`, name, source: source(name) })),
    ]),
  );
  return {
    job_id: jobId,
    draft_status: "drafted",
    draft_error: null,
    saved: setup.skillsSaved,
    locked: lock.frozen,
    max_per_bucket: MAX,
    human_authored_names: Object.values(setup.skills).flat().filter((name) => source(name) === "team"),
    blocking_reason: setup.skills.must.length ? null : "Add at least one must-have skill before saving.",
    buckets,
    can_edit: Object.fromEntries((Object.keys(BUCKET_NAME) as Bucket[]).map((bucket) => [BUCKET_NAME[bucket], !lock.frozen && allowed.includes(BUCKET_CAPABILITY[bucket])])),
    can_save: !lock.frozen && allowed.includes("finalize_role_definition"),
    frozen_reason: lock.frozen_reason,
    draft_blocked_reason: lock.frozen_reason,
  };
}

/** Change one job's skill matrix; an edit makes it a draft again until saved. */
async function editSkills(jobId: string, bucket: Bucket, recipe: (skills: JobSetup["skills"]) => void) {
  const { s, member, job: found } = await onJob(jobId);
  if (!(await permissionsOn(s, member, found)).includes(BUCKET_CAPABILITY[bucket])) throw refuse(403, "Your role on this job does not edit these skills.");
  const { frozen_reason } = frozenOf(s, jobId);
  if (frozen_reason) throw refuse(409, frozen_reason);
  await onSetup(jobId, (setup) => {
    const before = JSON.stringify(setup.skills);
    recipe(setup.skills);
    if (JSON.stringify(setup.skills) !== before) setup.skillsSaved = false;
  });
  return skillsOut(jobId);
}

function bucketOf(name: unknown): Bucket {
  const bucket = BUCKET_OF[String(name)];
  if (!bucket) throw refuse(422, "Choose Must-have, Nice-to-have or Behavioural.");
  return bucket;
}

function skillId(id: string): { bucket: Bucket; name: string } {
  const at = id.indexOf(":");
  return { bucket: bucketOf(id.slice(0, at)), name: id.slice(at + 1) };
}

// The rules and the words of services/skills.py, `add_many`, `rename` and `move`.
const BUCKET_LABEL: Record<Bucket, string> = { must: "Must-have", nice: "Nice-to-have", behavioural: "Behavioural" };
const COUNT = ["none", "one", "two", "three", "four", "five"];
const cleanName = (name: unknown) => String(name ?? "").split(/\s+/).filter(Boolean).join(" ");
const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

function skillName(name: unknown, bucket: Bucket): string {
  const clean = cleanName(name);
  if (!clean) throw refuse(422, "A skill needs a name.");
  if (clean.length > 255) throw refuse(422, "That name is too long for a skill. Shorten it.");
  if (bucket === "behavioural" && /\b(culture|cultural)\b/i.test(clean)) {
    throw refuse(422, "Culture is not assessable as a Behavioural Competency. Cultural fit cannot be judged accurately from a single assessment, so Vivekium does not claim to measure it. Please use a competency describing an observable behaviour.");
  }
  return clean;
}

/** The same name in another bucket, or in `own` too when a rename would meet it there. */
function noClash(skills: JobSetup["skills"], name: string, elsewhere: Bucket[]) {
  for (const bucket of elsewhere) {
    const other = skills[bucket].find((item) => same(item, name));
    if (other) throw refuse(409, `"${other}" is already an entry under ${BUCKET_LABEL[bucket]} on this job.`);
  }
}

function room(skills: JobSetup["skills"], bucket: Bucket, wanted: number) {
  const fits = MAX - skills[bucket].length;
  if (wanted <= fits) return;
  throw refuse(409, fits <= 0
    ? `${BUCKET_LABEL[bucket]} already holds ${COUNT[MAX]} skills, the most a bucket can hold. Remove one first. Nothing was added.`
    : `${BUCKET_LABEL[bucket]} can take ${COUNT[fits]} more skill${fits === 1 ? "" : "s"} (the limit is ${COUNT[MAX]}). Nothing was added.`);
}

const BUCKETS = Object.keys(BUCKET_LABEL) as Bucket[];
const others = (bucket: Bucket) => BUCKETS.filter((item) => item !== bucket);

/** A name the bucket already holds is left as it is; a list that does not fit is refused whole. */
const addTo = (skills: JobSetup["skills"], bucket: Bucket, names: string[]) => {
  const wanted = names.filter(cleanName).map((name) => skillName(name, bucket)).filter((name, index, all) => all.findIndex((item) => same(item, name)) === index);
  if (!wanted.length) throw refuse(422, "Add at least one name.");
  wanted.forEach((name) => noClash(skills, name, others(bucket)));
  const added = wanted.filter((name) => !skills[bucket].some((item) => same(item, name)));
  room(skills, bucket, added.length);
  skills[bucket].push(...added);
};

route("GET", `${V2}/:id/skills`, ({ params }) => skillsOut(params.id));

route("POST", `${V2}/:id/skills`, ({ params, body }) => {
  const given = fields<{ bucket: string; name: string }>(body);
  const bucket = bucketOf(given.bucket);
  return editSkills(params.id, bucket, (skills) => addTo(skills, bucket, [String(given.name ?? "")]));
});

route("POST", `${V2}/:id/skills/bulk`, ({ params, body }) => {
  const given = fields<{ bucket: string; names: string[] }>(body);
  const bucket = bucketOf(given.bucket);
  return editSkills(params.id, bucket, (skills) => addTo(skills, bucket, given.names ?? []));
});

route("PATCH", `${V2}/:id/skills/:skill`, ({ params, body }) => {
  const { bucket, name } = skillId(params.skill);
  const given = fields<{ name: string; bucket: string }>(body);
  return editSkills(params.id, bucket, (skills) => {
    const index = skills[bucket].indexOf(name);
    if (index < 0) throw refuse(404, "That skill is not on this job.");
    const target = given.bucket ? bucketOf(given.bucket) : bucket;
    let held = name;
    if (given.name !== undefined && given.name !== null) {
      held = skillName(given.name, bucket);
      noClash({ ...skills, [bucket]: skills[bucket].filter((_, at) => at !== index) }, held, [bucket, ...others(bucket)]);
      skills[bucket][index] = held;
    }
    if (target !== bucket) {
      skillName(held, target);
      room(skills, target, 1);
      noClash(skills, held, [target]);
      skills[bucket].splice(index, 1);
      skills[target].push(held);
    }
  });
});

route("DELETE", `${V2}/:id/skills/:skill`, ({ params }) => {
  const { bucket, name } = skillId(params.skill);
  return editSkills(params.id, bucket, (skills) => {
    skills[bucket] = skills[bucket].filter((item) => item !== name);
  });
});

route("POST", `${V2}/:id/skills/draft`, async ({ params }) => {
  const { job: found } = await onJob(params.id);
  return editSkills(params.id, "must", (skills) => Object.assign(skills, draftSkills(found)));
});

route("POST", `${V2}/:id/skills/save`, async ({ params }) => {
  await onJob(params.id, "finalize_role_definition", "Your role on this job does not save the skills.");
  await change((draft) => saveSkills(draft, params.id, setupOf(draft, params.id).skills));
  return skillsOut(params.id);
});

// Assessment records after a job closes (`services/job_assessment_retention.py`) -----------

const WITHHELD = "This job is closed, so its assessment records are no longer available here. They are retained for a short period and can be retrieved only through the assessment dispute process.";
const PURGED = "This job is closed and its assessment records have been permanently deleted. There is no way to retrieve them.";

function retentionOf(setup: JobSetup) {
  if (!setup.closedAt) {
    return { state: "live", closed_at: null, purge_due_at: null, purged_at: null, dispute_open: false, days_remaining: null, message: null, dispute_reason: null };
  }
  const due = Date.parse(setup.closedAt) + 30 * 86_400_000;
  const purged = Date.now() >= due;
  return {
    state: purged ? "purged" : "pending_deletion",
    closed_at: setup.closedAt,
    purge_due_at: new Date(due).toISOString(),
    purged_at: null,
    dispute_open: Boolean(setup.dispute),
    days_remaining: purged ? null : Math.max(1, Math.ceil((due - Date.now()) / 86_400_000)),
    message: purged ? PURGED : WITHHELD,
    dispute_reason: setup.dispute?.reason ?? null,
  };
}

route("GET", "/jobs/:id/assessment-retention", async ({ params }) => {
  const { s } = await onJob(params.id);
  return retentionOf(setupOf(s, params.id));
});

route("POST", "/jobs/:id/assessment-dispute", async ({ params, body }) => {
  const { s } = await onJob(params.id, "retrieve_disputed_assessment", "Only the Company Owner opens an assessment dispute.");
  if (retentionOf(setupOf(s, params.id)).state !== "pending_deletion") throw refuse(409, "There is nothing to retrieve on this job.");
  const reason = fields<{ reason: string }>(body).reason?.trim();
  if (!reason) throw refuse(422, "Say why the records are needed. The reason is kept.");
  await onSetup(params.id, (setup) => {
    setup.dispute = { reason, at: now() };
  });
  return retentionOf(setupOf(getState(), params.id));
});

route("DELETE", "/jobs/:id/assessment-dispute", async ({ params }) => {
  await onJob(params.id, "retrieve_disputed_assessment", "Only the Company Owner closes an assessment dispute.");
  await onSetup(params.id, (setup) => {
    setup.dispute = null;
  });
  return retentionOf(setupOf(getState(), params.id));
});


// The job's team and approvals (`lib/job-access-client.ts`), answered by `lib/demo-sim/access.ts` --

route("GET", "/jobs/:id/team", async ({ params }) => {
  await onJob(params.id);
  return demoTeam(params.id).team();
});

route("GET", "/jobs/:id/team/candidates", async ({ params, query }) => {
  await onJob(params.id);
  return demoTeam(params.id).candidates(query.get("q") ?? "");
});

route("GET", "/jobs/:id/team/template/:role", async ({ params }) => {
  await onJob(params.id);
  return { permissions: await attempt(() => demoTeam(params.id).template(params.role)) };
});

route("POST", "/jobs/:id/team", async ({ params, body }) => {
  await onJob(params.id);
  await attempt(() => demoTeam(params.id).add(fields<TeamChange & { user_id: string }>(body) as TeamChange & { user_id: string }));
  return reply(201, await demoTeam(params.id).team());
});

route("PATCH", "/jobs/:id/team/:assignment", async ({ params, body }) => {
  await onJob(params.id);
  await attempt(() => demoTeam(params.id).update(params.assignment, fields<TeamChange>(body) as TeamChange));
  return demoTeam(params.id).team();
});

route("DELETE", "/jobs/:id/team/:assignment", async ({ params }) => {
  await onJob(params.id);
  await attempt(() => demoTeam(params.id).remove(params.assignment));
  return reply(204);
});

route("GET", "/jobs/:id/approvers", async ({ params, query }) => {
  await onJob(params.id);
  return demoJobApprovals(params.id).approvers((query.get("workflow_type") ?? "requisition") as WorkflowType);
});

route("POST", "/jobs/:id/approvals", async ({ params, body }) => {
  const { s, member } = await onJob(params.id);
  const given = fields<{ workflow_type: WorkflowType; approver_user_ids: string[]; link_id: string }>(body);
  if (!given.approver_user_ids?.length) throw refuse(422, "Choose at least one approver.");
  await attempt(() => demoJobApprovals(params.id, given.link_id ?? null).request(given.workflow_type ?? "requisition", given.approver_user_ids!));
  const before = new Set(s.access.approvals.map((item) => item.id));
  const items = (await demoJobApprovals(params.id, given.link_id ?? null).requests()).filter((item) => !before.has(item.id)).reverse();
  return reply(201, { items: approvalsFor(getState(), member, items) });
});

for (const action of ["archive", "restore"]) route("POST", `/jobs/:id/${action}`, ({ params }) => setArchive(params.id, action));
