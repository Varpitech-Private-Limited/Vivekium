// The candidate's own profile: the profile form, the main resume, the photo,
// projects, consents, background verification and deleting the profile.
// What the hiring team reads (the profile, the preferences) is kept in step.
import { getState, update } from "@/lib/demo-sim/store";
import { deleteCandidate, findCompany, sendEmail } from "@/lib/demo-sim/actions";
import { textPdf, dataCopyLines } from "@/lib/demo-sim/pdf";
import { EMAIL, findStaff } from "@/lib/demo-sim/workspace";
import type { Candidate, Consent, DemoState } from "@/lib/demo-sim/types";
import type { AnswerValue, FormFieldDef, FormSectionDef } from "@/components/candidate-profile-form";
import { findUpload, forgetUnused, removeBlob, storedBlob } from "../blobs";
import { RepositoryRejected, repositoryOf } from "../github";
import { projectOut, projectsOf, readProject, record, resumeReadings, waiting, type ProjectRow } from "../project-reading";
import { UNREADABLE, profileFrom, readUpload, suggest, type TakenResume } from "../resume-reading";
import { file, refuse, reply, route } from "../router";
import { signedIn, signOut } from "../session";
import { claimMobile } from "./auth";
import { addDays, change, field, me, mine, myId, now } from "./candidate-common";

/** What the demo keeps on a candidate beyond the shared sample profile. */
interface Extra {
  profileForm?: { answers: Record<string, AnswerValue>; updatedAt: string };
  resumeSize?: number;
  /** The last resume uploaded here: what it suggests for the form, or why it did not open. */
  resume?: { readyAt: string; answers: Record<string, AnswerValue>; problem: string | null };
  /** The work history came from an uploaded resume, not from the sample data. */
  ownHistory?: boolean;
  photoKey?: string | null;
  projects?: ProjectRow[];
  retention?: Record<string, boolean | null | string>;
  bgv?: Inquiry[];
  employment?: Employment;
}
type Kept = Candidate & { extra?: Extra };
export const extraOf = (candidate: Candidate): Extra => ((candidate as Kept).extra ??= {});
const readExtra = (candidate: Candidate): Extra => (candidate as Kept).extra ?? {};

// ── The profile form (services/candidate_profile_form.py) ──────────────────

const NOTICE = ["Immediate", "15 days", "30 days", "45 days", "60 days", "90 days", "Serving notice period"];
const DOCUMENTS = [
  "Aadhaar card",
  "PAN card",
  "Class X and Class XII certificates",
  "Degree certificates and consolidated marksheets",
  "Relieving or experience letters from every previous employer",
  "Latest three months of pay slips",
  "Most recent Form 16 or income tax return acknowledgement",
  "Provident Fund account number or UAN",
  "Passport size photograph",
];
const SHIFTS = ["Day Shift", "Night Shift", "Rotational Shift", "As per Requirement"];
const MODES = ["Work from Office (WFO)", "Work from Home (WFH)", "Hybrid (combination of WFO and WFH)", "As per Requirement"];
const SEEKING = ["Actively Looking for a New Role", "Open to the Right Opportunity", "Not Currently Looking, Applying Speculatively"];
const BGV = ["Yes, I consent to a Background Verification check", "No"];

const f = (key: string, label: string, extra: Partial<FormFieldDef> = {}): FormFieldDef => ({ key, label, type: "text", required: false, ...extra });

const SECTIONS: FormSectionDef[] = [
  { key: "personal", title: "Personal Details", fields: [f("current_city", "Current City of Residence", { display_no: 1, required: true })] },
  {
    key: "education",
    title: "Educational Qualifications",
    description: "Complete all fields and leave blank if not applicable.",
    fields: [
      f("education", "Education", {
        type: "education_table",
        hint: "Complete all rows that apply and leave the rest blank.",
        rows: [
          { key: "class_x", label: "Class X" },
          { key: "class_xii", label: "Intermediate (Class XII)" },
          { key: "graduation", label: "Graduation" },
          { key: "post_graduation", label: "Post Graduation" },
          { key: "others", label: "Others" },
          { key: "certifications", label: "Certification(s)" },
          { key: "diploma", label: "Diploma / Vocational" },
        ],
        columns: [
          { key: "course", label: "Course / Specialisation" },
          { key: "year_of_passing", label: "Year of Passing" },
          { key: "institute", label: "Institute, Location" },
          { key: "score", label: "Score / Grade / CGPA" },
        ],
      }),
    ],
  },
  {
    key: "experience",
    title: "Work Experience",
    fields: [
      f("total_experience", "Total Years of Experience", { display_no: 20, hint: "For example: 3 Years 4 Months, or Fresher.", required: true }),
      f("last_company_name", "Last / Current Company Name", { display_no: 21 }),
      f("last_company_location", "Last / Current Company Location", { display_no: 22 }),
      f("last_designation", "Last / Current Designation or Job Title", { display_no: 23 }),
      f("date_of_joining", "Date of Joining at Last / Current Company", { type: "date", display_no: 24 }),
      f("date_of_leaving", "Date of Leaving / Last Working Day", { type: "date", display_no: 25, hint: "Leave blank if you are currently employed." }),
      f("currently_employed", "I am currently employed", { type: "checkbox" }),
    ],
  },
  {
    key: "compensation",
    title: "Compensation & Availability",
    fields: [
      f("current_ctc", "Current CTC", { display_no: 26, required: true, hint: "Annual fixed compensation in Indian rupees, for example 4,00,000." }),
      f("expected_ctc", "Expected CTC", { display_no: 27, required: true, hint: "Annual, in Indian rupees." }),
      f("notice_period", "Notice period", { type: "radio", display_no: 28, required: true, options: NOTICE }),
      f("joining_date", "Earliest joining date", { type: "date", required: true }),
      f("shift_preference", "Shift Preference", { type: "checkbox_group", display_no: 29, options: SHIFTS }),
      f("work_mode", "Preferred Work Mode", { type: "checkbox_group", display_no: 30, options: MODES }),
      f("job_seeking_status", "Current Job-Seeking Status", { type: "checkbox_group", display_no: 31, options: SEEKING }),
      f("bgv_consent", "Willingness to Undergo Background Verification (BGV)", {
        type: "radio",
        display_no: 32,
        hint: "A BGV check may be conducted by the employer prior to onboarding.",
        options: BGV,
      }),
    ],
  },
  {
    key: "documents",
    title: "Document readiness",
    fields: [
      f("documents_available", "Documents you have", { type: "checkbox_group", display_no: 33, options: DOCUMENTS }),
      f("resignation_acceptance", "Can you submit your resignation letter acceptance copy or email upon issuing the offer letter?", {
        type: "radio",
        display_no: 38,
        options: ["Yes", "No"],
      }),
    ],
  },
  {
    key: "resume",
    title: "Curriculum Vitae (CV) / Resume",
    description: "Your main resume is managed above and is reused every time you apply.",
    fields: [f("cv_updated_recently", "I confirm that my main resume is updated within the last 30 days", { type: "checkbox", display_no: 39 })],
  },
  {
    key: "declaration",
    title: "Candidate Declaration",
    fields: [
      f(
        "declaration_accepted",
        "I confirm that all information provided is accurate, complete, and true to the best of my knowledge, and I consent to my profile being shared with prospective employers for job matching.",
        { type: "checkbox", required: true },
      ),
      f("declaration_full_name", "Full Name", { required: true }),
    ],
  },
];
const FIELDS = SECTIONS.flatMap((section) => section.fields);
const DEFINITION = {
  instructions: [
    "All sections are mandatory unless marked Optional.",
    "Mention NA if any field is not applicable.",
    "Date format: DD / MM / YYYY.",
    "CTC format: Annual, in Indian Rupees.",
  ],
  sections: SECTIONS,
};

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
/** "Apr 2022" as 2022-04-01; "Present" and blanks as "". */
function isoMonth(text: string): string {
  const [month, year] = text.trim().toLowerCase().split(/\s+/);
  const index = MONTHS.indexOf(month?.slice(0, 3) ?? "");
  return index >= 0 && /^\d{4}$/.test(year ?? "") ? `${year}-${String(index + 1).padStart(2, "0")}-01` : "";
}

function totalExperience(candidate: Candidate): string {
  const starts = candidate.profile.experience.map((job) => isoMonth(job.from)).filter(Boolean).sort();
  if (!starts.length) return candidate.profile.experience.length ? "" : "Fresher";
  const months = Math.max(0, Math.round((Date.now() - new Date(starts[0]).getTime()) / (30.44 * 86_400_000)));
  return `${Math.floor(months / 12)} Years ${months % 12} Months`;
}

const pick = (options: string[], text: string) => options.filter((option) => text && option.toLowerCase().startsWith(text.toLowerCase().slice(0, 4)));

/** What the resume and the sample preferences already say, as form answers. */
export function suggestedAnswers(candidate: Candidate): Record<string, AnswerValue> {
  const { profile } = candidate;
  if (!profile.resume && !profile.experience.length) return { declaration_full_name: profile.name };
  const latest = profile.experience[0];
  const { preferences } = profile;
  const money = (text: string, fallback: string) => (/\d/.test(text) ? text : fallback);
  const days = preferences.noticePeriod.match(/\d+/)?.[0];
  const education: Record<string, Record<string, string>> = {};
  profile.education.forEach((item, index) => {
    const row = /master|mba|m\.|post/i.test(item.degree) ? "post_graduation" : index === 0 ? "graduation" : "others";
    education[row] = { course: item.degree, year_of_passing: item.to, institute: item.school };
  });
  return {
    current_city: profile.city,
    education,
    total_experience: totalExperience(candidate),
    last_company_name: latest?.company ?? "",
    last_company_location: latest?.location ?? "",
    last_designation: latest?.title ?? "",
    date_of_joining: latest ? isoMonth(latest.from) : "",
    date_of_leaving: latest && latest.to !== "Present" ? isoMonth(latest.to) : "",
    currently_employed: latest?.to === "Present",
    current_ctc: money(preferences.currentSalary, "18,00,000"),
    expected_ctc: money(preferences.expectedSalary, "24,00,000"),
    notice_period: days && NOTICE.includes(`${days} days`) ? `${days} days` : "30 days",
    joining_date: addDays(now(), 45).slice(0, 10),
    shift_preference: pick(SHIFTS, preferences.shift),
    work_mode: pick(MODES, preferences.workMode === "Hybrid" ? "Hybrid" : preferences.workMode),
    job_seeking_status: preferences.searchStatus.toLowerCase().startsWith("active") ? [SEEKING[0]] : [SEEKING[1]],
    bgv_consent: preferences.verification === "No" ? "No" : BGV[0],
    documents_available: DOCUMENTS.slice(0, 7),
    resignation_acceptance: "Yes",
    cv_updated_recently: true,
    declaration_accepted: true,
    declaration_full_name: profile.name,
  };
}

/** A sample person's form is filled; a new person's holds their name until they save it. */
const answersOf = (candidate: Candidate) => {
  const { profileForm, ownHistory } = readExtra(candidate);
  return profileForm?.answers ?? (ownHistory ? { declaration_full_name: candidate.profile.name } : suggestedAnswers(candidate));
};

const empty = (value: AnswerValue | undefined) =>
  value === undefined || value === false || value === "" || (Array.isArray(value) && value.length === 0) || (typeof value === "object" && !Array.isArray(value) && Object.keys(value).length === 0);

/** The Stage A consents (the catalogue), with this candidate's stamps. */
const CATALOGUE: { key: string; version: number; required: boolean }[] = [
  { key: "profile_retention", version: 1, required: true },
  { key: "media_and_records_access", version: 1, required: true },
  { key: "hr_contact_dpdp", version: 2, required: false },
];

function consentItem(consent: Consent | undefined, item: (typeof CATALOGUE)[number]) {
  const last = consent?.history.at(-1);
  return {
    key: item.key,
    stage: "registration",
    text: consent?.text ?? "",
    version: item.version,
    required: item.required,
    consented_at: consent?.given ? (last?.at ?? null) : null,
    consented_version: consent?.given ? item.version : null,
    wording_current: true,
    decision: consent ? (consent.given ? ("accepted" as const) : last ? ("rejected" as const) : null) : null,
    decided_at: last?.at ?? null,
  };
}

const consentItems = (state: DemoState) => CATALOGUE.map((item) => consentItem(state.consents.find((consent) => consent.key === item.key), item));

/** The profile form as `ProfileFormOut` carries it. */
export function profileFormOut(state: DemoState, candidate: Candidate) {
  const answers = answersOf(candidate);
  const missing = FIELDS.filter((item) => item.required && empty(answers[item.key])).map((item) => item.key);
  const items = consentItems(state);
  const consentMissing = items.filter((item) => item.required && item.decision !== "accepted").map((item) => item.key);
  return {
    definition: DEFINITION,
    answers,
    complete: missing.length === 0 && consentMissing.length === 0,
    missing,
    updated_at: readExtra(candidate).profileForm?.updatedAt ?? candidate.profile.resume?.updatedAt ?? null,
    consent_items: items,
    consent_missing: consentMissing,
  };
}

/** The labels of what is still outstanding, for the apply screen. */
export function profileMissingLabels(state: DemoState, candidate: Candidate): string[] {
  const out = profileFormOut(state, candidate);
  const labels = FIELDS.filter((item) => out.missing.includes(item.key)).map((item) => item.label);
  return out.consent_missing.length ? [...labels, "Your agreement to the required consents"] : labels;
}

function cleanAnswers(raw: unknown): Record<string, AnswerValue> {
  if (!raw || typeof raw !== "object") return {};
  const cleaned: Record<string, AnswerValue> = {};
  for (const item of FIELDS) {
    const value = (raw as Record<string, unknown>)[item.key];
    if (value === undefined || value === null) continue;
    if (item.type === "checkbox") cleaned[item.key] = Boolean(value);
    else if (item.type === "checkbox_group") cleaned[item.key] = Array.isArray(value) ? value.filter((v): v is string => item.options?.includes(String(v)) ?? false) : [];
    else if (item.type === "education_table") cleaned[item.key] = typeof value === "object" ? (value as Record<string, Record<string, string>>) : {};
    else if (item.type === "radio") {
      if (item.options?.includes(String(value))) cleaned[item.key] = String(value);
    } else cleaned[item.key] = String(value).slice(0, 2000).replace(/\u2014/g, "-");
  }
  return cleaned;
}

/** Keep the sample profile, which the hiring team reads, in step with the form. */
function syncProfile(candidate: Candidate, answers: Record<string, AnswerValue>) {
  const text = (key: string) => (typeof answers[key] === "string" ? (answers[key] as string) : "");
  const first = (key: string) => (Array.isArray(answers[key]) ? ((answers[key] as string[])[0] ?? "") : "");
  const { profile } = candidate;
  profile.city = text("current_city") || profile.city;
  profile.preferences = {
    ...profile.preferences,
    currentSalary: text("current_ctc") || profile.preferences.currentSalary,
    expectedSalary: text("expected_ctc") || profile.preferences.expectedSalary,
    noticePeriod: text("notice_period") || profile.preferences.noticePeriod,
    workMode: first("work_mode") || profile.preferences.workMode,
    shift: first("shift_preference") || profile.preferences.shift,
    searchStatus: first("job_seeking_status") || profile.preferences.searchStatus,
    verification: text("bgv_consent") ? (text("bgv_consent").startsWith("Yes") ? "Yes" : "No") : profile.preferences.verification,
  };
}

function giveConsent(draft: DemoState, key: string, given: boolean) {
  const consent = draft.consents.find((item) => item.key === key);
  if (!consent) throw refuse(404, "That consent is not one of ours.");
  consent.given = given;
  consent.history.push({ given, at: now() });
}

const FORM = "/portal/me/profile-form";
route("GET", FORM, () => {
  const state = getState();
  return profileFormOut(state, me(state));
});
route("PUT", FORM, ({ body }) =>
  change((draft) => {
    const candidate = me(draft);
    const sent = (body ?? {}) as { answers?: unknown; consent_keys?: unknown };
    const answers = cleanAnswers(sent.answers);
    extraOf(candidate).profileForm = { answers, updatedAt: now() };
    syncProfile(candidate, answers);
    if (Array.isArray(sent.consent_keys)) sent.consent_keys.forEach((key) => giveConsent(draft, String(key), true));
    return profileFormOut(draft, candidate);
  }),
);

route("GET", `${FORM}/autofill`, () => {
  const candidate = me();
  const { resume } = readExtra(candidate);
  if (resume) return now() < resume.readyAt ? { status: "pending", answers: {} } : { status: "ready", answers: resume.answers };
  return candidate.profile.resume ? { status: "ready", answers: suggestedAnswers(candidate) } : { status: "no_resume", answers: {} };
});

// ── Who I am ────────────────────────────────────────────────────────────────

/** The signed-in person's own record, a candidate's or a company member's: both have this page. */
function ownDetails(state: DemoState) {
  const member = findStaff(state, signedIn()?.personaId ?? null);
  if (member) return { id: member.id, role: member.role as string, details: member as { name: string; email: string; phone: string }, account: undefined };
  const candidate = me(state);
  return { id: candidate.id, role: "candidate", details: candidate.profile as { name: string; email: string; phone: string }, account: state.personas.find((item) => item.id === candidate.id) };
}
const meOut = ({ id, role, details, account }: ReturnType<typeof ownDetails>) => ({
  id,
  full_name: details.name,
  email: details.email,
  phone: account?.mobile || details.phone || null,
  role,
});

route("GET", "/portal/me", () => meOut(ownDetails(getState())));
route("PATCH", "/portal/me", ({ body }) =>
  change((draft) => {
    const own = ownDetails(draft);
    const name = field(null, body, "full_name");
    const phone = field(null, body, "phone");
    if (body && typeof body === "object" && "full_name" in body && !name) throw refuse(422, "Enter your full name.");
    if (name) {
      own.details.name = name;
      const persona = draft.personas.find((item) => item.id === own.id);
      if (persona) persona.name = name;
    }
    if (body && typeof body === "object" && "phone" in body && phone !== (meOut(own).phone ?? "")) {
      if (own.account) {
        if (!phone) throw refuse(422, "Enter your mobile number.");
        own.account.mobile = own.details.phone = claimMobile(draft, phone, own.id);
      } else own.details.phone = phone;
    }
    return meOut(own);
  }),
);

// ── The main resume ─────────────────────────────────────────────────────────

export const storedResume = (candidate: Candidate) => {
  const resume = candidate.profile.resume;
  return resume
    ? { has_resume: true, filename: resume.fileName, size_bytes: readExtra(candidate).resumeSize ?? 184_320, uploaded_at: resume.updatedAt, problem: readExtra(candidate).resume?.problem ?? null, notice: null }
    : { has_resume: false, filename: null, size_bytes: null, uploaded_at: null, problem: null, notice: null };
};

/** How long the page shows that the resume is being read. */
const READING_MS = 2_500;

/**
 * A new main resume, already read. What it says fills the profile the hiring
 * team reads, and is suggested for the form. A sample person keeps the history
 * their analyses were written from; only their file and suggestions change.
 */
export function takeResume(candidate: Candidate, { filename, size, read }: TakenResume): void {
  const at = now();
  const extra = extraOf(candidate);
  extra.ownHistory ||= !candidate.profile.experience.length;
  if (extra.ownHistory && read) Object.assign(candidate.profile, profileFrom(read), { phone: candidate.profile.phone || read.phone || "" });
  candidate.profile.resume = { fileName: filename, updatedAt: at };
  extra.resumeSize = size;
  extra.resume = {
    readyAt: new Date(Date.now() + READING_MS).toISOString(),
    answers: read ? suggest(read) : {},
    problem: read ? null : UNREADABLE,
  };
}

route("GET", "/portal/me/resume", () => storedResume(me()));
route("PUT", "/portal/me/resume", async ({ form }) => {
  const taken = await readUpload(field(form, undefined, "resume_upload_id"));
  const stored = change((draft) => {
    const candidate = me(draft);
    takeResume(candidate, taken);
    return storedResume(candidate);
  });
  removeBlob(taken.key);
  return stored;
});

// ── The photo ───────────────────────────────────────────────────────────────

route("PUT", "/portal/me/photo", ({ form }) => {
  const upload = findUpload(field(form, undefined, "photo_upload_id"));
  if (!upload) throw refuse(422, "Choose the photo again: this upload was not found.");
  if (!/^image\/(jpeg|png|webp)$/.test(upload.contentType)) throw refuse(422, "Use a JPEG, PNG or WebP photo.");
  return change((draft) => {
    extraOf(me(draft)).photoKey = upload.key;
    return { has_photo: true };
  });
});
/** The photo a candidate uploaded, for them and for a hiring team they applied to. */
export const photoOf = (candidate: Candidate): Blob | undefined => {
  const key = readExtra(candidate).photoKey;
  return key ? storedBlob(key) : undefined;
};
route("GET", "/portal/me/photo", () => {
  const blob = photoOf(me());
  if (!blob) throw refuse(404, "No photo");
  return reply(200, blob, { "Content-Type": blob.type || "image/jpeg" });
});
route("DELETE", "/portal/me/photo", () =>
  change((draft) => {
    extraOf(me(draft)).photoKey = null;
    return { has_photo: false };
  }),
);

// ── Projects ────────────────────────────────────────────────────────────────

const LIMITS = {
  max_projects: 10,
  max_files: 20,
  max_file_bytes: 25 * 1024 * 1024,
  max_total_bytes: 100 * 1024 * 1024,
  max_unpacked_bytes: 200 * 1024 * 1024,
  description_max_words: 100,
  supported_repository_hosts: ["github.com"],
};

const ownProject = (candidate: Candidate, id: string): ProjectRow => {
  const project = projectsOf(candidate).find((item) => item.id === id);
  if (!project) throw refuse(404, "Project not found");
  return project;
};

const myProjects = (): ProjectRow[] => {
  const rows = projectsOf(me());
  resumeReadings(myId(), rows);
  return rows;
};

route("GET", "/portal/me/projects", () => ({
  retention_notice:
    "Adding projects is optional. We read the files you add and keep a record of what they show. Your original files are deleted once that record is saved, and the last copy of them is gone within about two days. If a project could not be read, its files are kept until you remove it, for 30 days at most.",
  limits: LIMITS,
  projects: myProjects().map(projectOut).sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)),
}));
route("GET", "/portal/me/projects/:id", ({ params }) => projectOut(ownProject(me(), params.id)));
route("POST", "/portal/me/projects", ({ form }) => {
  if (projectsOf(me()).length >= LIMITS.max_projects) {
    throw refuse(422, `You have reached the maximum of ${LIMITS.max_projects} projects. Remove one to add another.`);
  }
  const name = field(form, undefined, "name").trim().slice(0, 160);
  const description = field(form, undefined, "description").trim();
  const link = field(form, undefined, "repository_url").trim();
  if (!name) throw refuse(422, "Give the project a name.");
  if (!description) throw refuse(422, "Describe the project in a few sentences.");
  const words = description.match(/[\p{L}\p{N}_](?:[\p{L}\p{N}_'-]*[\p{L}\p{N}_])?/gu)?.length ?? 0;
  if (words > LIMITS.description_max_words) {
    throw refuse(422, `The project description must be ${LIMITS.description_max_words} words or fewer. Yours is ${words} words.`);
  }
  const repository = link ? checked(link) : null;
  const files = (form?.getAll("file_upload_ids") ?? []).map((id) => {
    const upload = findUpload(String(id));
    if (!upload) throw refuse(422, "Attach the files again: one of the uploads was not found.");
    return upload;
  });
  if (!repository && files.length === 0) throw refuse(422, "Add a ZIP file or a public GitHub repository link.");
  if (files.length > LIMITS.max_files) throw refuse(422, `A project can include at most ${LIMITS.max_files} files.`);
  if (files.reduce((sum, item) => sum + item.sizeBytes, 0) > LIMITS.max_total_bytes) throw refuse(413, "The project upload exceeds the total size limit of 100 MB.");
  const row = change((draft) => {
    const candidate = me(draft);
    const at = now();
    const project: ProjectRow = {
      id: `proj-${crypto.randomUUID().slice(0, 8)}`,
      name,
      description,
      repository_url: repository,
      submission_kind: files.length ? (repository ? "mixed" : "files") : "repository",
      files: files.map((item) => ({ filename: item.filename, size_bytes: item.sizeBytes, family: "archive", label: "ZIP", supported: true })),
      created_at: at,
      started_at: at,
      failure: null,
      reading: record({}),
      live: waiting(files.map((item) => item.key)),
    };
    extraOf(candidate).projects = [...projectsOf(candidate), project];
    return project;
  });
  const answer = reply(201, projectOut(row));
  // After the answer, as the product's worker does.
  void readProject(myId(), row.id);
  return answer;
});

function checked(link: string): string {
  try {
    return repositoryOf(link).url;
  } catch (error) {
    if (error instanceof RepositoryRejected) throw refuse(422, error.message);
    throw error;
  }
}

route("POST", "/portal/me/projects/:id/reprocess", ({ params }) => {
  const project = ownProject(me(), params.id);
  if (!projectOut(project).status.startsWith("failed")) throw refuse(409, "This project is not awaiting a retry.");
  if (!projectOut(project).can_retry) {
    throw refuse(409, "The original files for this project are no longer held, so it cannot be reprocessed. Remove it and submit again.");
  }
  const again: ProjectRow = {
    ...project, started_at: now(), failure: null,
    ...(project.live && { live: waiting(project.live.keys, "Waiting to be read again.") }),
  };
  change((draft) => {
    const candidate = me(draft);
    extraOf(candidate).projects = projectsOf(candidate).map((item) => (item.id === project.id ? again : item));
  });
  const answer = reply(200, projectOut(again));
  void readProject(myId(), project.id);
  return answer;
});
route("DELETE", "/portal/me/projects/:id", ({ params }) =>
  change((draft) => {
    const candidate = me(draft);
    const project = ownProject(candidate, params.id);
    extraOf(candidate).projects = projectsOf(candidate).filter((item) => item.id !== project.id);
    return reply(204);
  }),
);

// ── Consents and the data copy ──────────────────────────────────────────────

route("GET", "/portal/me/consents", () => ({ items: consentItems(getState()) }));
route("PUT", "/portal/me/consents/:key", ({ params, body }) => {
  const decision = field(null, body, "decision");
  if (decision !== "accepted" && decision !== "rejected") throw refuse(422, "Choose Accept or Reject.");
  if (!CATALOGUE.some((item) => item.key === params.key)) throw refuse(404, "That consent is not one of ours.");
  return change((draft) => {
    me(draft);
    giveConsent(draft, params.key, decision === "accepted");
    return { items: consentItems(draft) };
  });
});

const RETENTION_KEYS = ["retain_assessment"] as const;
function retentionOf(state: DemoState, candidate: Candidate) {
  const kept = readExtra(candidate).retention;
  if (kept) return kept;
  const at = candidate.profile.resume ? state.candidateSettings.confirmedAt : null;
  return Object.fromEntries(RETENTION_KEYS.flatMap((key) => [[key, at ? true : null], [`${key}_updated_at`, at]]));
}
route("GET", "/portal/me/retention-consents", () => {
  const state = getState();
  return retentionOf(state, me(state));
});
route("PUT", "/portal/me/retention-consents", ({ body }) =>
  change((draft) => {
    const candidate = me(draft);
    const next = { ...retentionOf(draft, candidate) };
    for (const key of RETENTION_KEYS) {
      const value = (body as Record<string, unknown> | undefined)?.[key];
      if (typeof value === "boolean") {
        next[key] = value;
        next[`${key}_updated_at`] = now();
      }
    }
    extraOf(candidate).retention = next;
    return next;
  }),
);

route("GET", "/portal/me/data.pdf", () => {
  const state = getState();
  return file(textPdf(dataCopyLines(state, me(state))), "my-vivekium-data.pdf", "application/pdf");
});

// ── Keeping the profile (feature 8) ─────────────────────────────────────────

const YEAR = 365;
function renewal(state: DemoState) {
  const consented = state.candidateSettings.confirmedAt;
  const due = addDays(consented, YEAR);
  const needed = Date.now() >= new Date(due).getTime();
  const date = new Date(due).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
  return {
    consented_at: consented,
    renewal_due_at: due,
    stage: needed ? "reminder_due" : "active",
    renewal_needed: needed,
    message: needed
      ? "Please confirm that you want us to keep your profile. If you do not, it will be deleted."
      : `Your profile is kept until ${date}. We will ask you to confirm before then.`,
  };
}

function renew(draft: DemoState) {
  const at = now();
  draft.candidateSettings.confirmedAt = at;
  draft.candidateSettings.keepProfile = true;
  return { renewed: true, renewed_at: at, message: "Thank you. Your profile is kept for another year." };
}

route("GET", "/portal/me/consent/renewal", () => {
  me();
  return renewal(getState());
});
route("POST", "/portal/me/consent/renew", () =>
  change((draft) => {
    me(draft);
    return renew(draft);
  }),
);
// The emailed "keep my profile" link: `keep-<candidate id>`, or the person signed in.
route("POST", "/portal/consent/renew", ({ body }) =>
  change((draft) => {
    const token = field(null, body, "token");
    const named = token.startsWith("keep-") && draft.candidates.some((item) => item.id === token.slice("keep-".length));
    if (!named) {
      try {
        me(draft);
      } catch {
        throw refuse(404, "This link has expired or is not valid. Sign in and confirm from your profile instead.");
      }
    }
    return renew(draft);
  }),
);

// ── Deleting the profile (feature 7) ────────────────────────────────────────

const PHRASE = "DELETE";
route("GET", "/portal/me/deletion-notice", () => {
  me();
  return {
    heading: "Delete my profile",
    warnings: [
      "Your complete profile, including all background verification records and assessment data, will be permanently deleted.",
      "You will be immediately removed from all active job matching on the platform.",
      "Employer clients registered on the platform who were considering your profile will no longer see it.",
      "Any ongoing assessment or shortlisting process will be cancelled immediately.",
      "If you completed a background verification, that confirmed record will be permanently lost and must be obtained again from the beginning.",
      "If you return to the platform in future, you will need to complete the full profile, questionnaire, assessment and verification process again from the beginning.",
      "This action cannot be reversed under any circumstances.",
    ],
    confirmation_phrase: PHRASE,
    instruction: `Type ${PHRASE} to confirm. This cannot be undone.`,
  };
});
route("DELETE", "/portal/me", ({ body }) => {
  if (field(null, body, "confirmation") !== PHRASE) {
    throw refuse(422, `Type ${PHRASE} exactly to confirm that you want your profile permanently deleted.`);
  }
  const id = myId();
  change((draft) => {
    me(draft);
    deleteCandidate(draft, id);
  });
  forgetUnused(true);
  signOut();
  return { deleted: true, sign_in_identity_deleted: true, sign_in_identity_note: null };
});

// ── Background verification: the candidate's own inquiries (V-12) ──────────

interface Inquiry {
  id: string;
  employer_name: string;
  departmental_email: string;
  domain_match_result: "matched" | "mismatched" | "indeterminate";
  status: string;
  inquiry_sent_at: string | null;
  response_received_at: string | null;
  parsed_fields: Record<string, string | boolean | null> | null;
  consents: { tenant_id: string; tenant_name: string | null; consented_at: string }[];
}

const slug = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "");

function domainMatch(employer: string, email: string): Inquiry["domain_match_result"] {
  const domain = email.split("@")[1]?.split(".")[0] ?? "";
  if (!domain) return "indeterminate";
  const words = employer.toLowerCase().split(/[^a-z0-9]+/).filter((word) => word.length > 2);
  return words.some((word) => slug(domain).includes(word)) ? "matched" : "mismatched";
}

function inquiriesOf(state: DemoState, candidate: Candidate): Inquiry[] {
  const kept = readExtra(candidate).bgv;
  if (kept) return kept;
  const earlier = candidate.profile.experience[1];
  if (!earlier) return [];
  const at = addDays(state.candidateSettings.confirmedAt, 3);
  const company = mine(state).map((item) => state.jobs.find((job) => job.id === item.jobId)?.companyId).find(Boolean);
  return [
    {
      id: `bgv-${candidate.id}-1`,
      employer_name: earlier.company,
      departmental_email: `hr@${slug(earlier.company)}.example`,
      domain_match_result: "matched",
      status: "parsed",
      inquiry_sent_at: at,
      response_received_at: addDays(at, 2),
      parsed_fields: {
        duration: `${earlier.from} to ${earlier.to}`,
        designation: earlier.title,
        reporting_manager: "Engineering Manager",
        compensation: "As declared by the candidate",
        exit_formalities: true,
        noc: "Issued",
        relieving_method: "Relieving letter",
      },
      consents: company ? [{ tenant_id: company, tenant_name: findCompany(state, company)?.name ?? null, consented_at: addDays(at, 3) }] : [],
    },
  ];
}

function bgvList(state: DemoState, candidate: Candidate) {
  const inquiries = inquiriesOf(state, candidate);
  const tenants = [...new Set(mine(state).map((item) => state.jobs.find((job) => job.id === item.jobId)?.companyId).filter(Boolean) as string[])];
  return {
    inquiries,
    shareable_tenants: tenants.map((id) => ({ tenant_id: id, tenant_name: findCompany(state, id)?.name ?? null })),
    can_add: inquiries.length < 2,
    background: candidate.profile.experience.length ? "experienced" : null,
  };
}

function editInquiries(draft: DemoState) {
  const candidate = me(draft);
  const list = (extraOf(candidate).bgv = inquiriesOf(draft, candidate));
  return { candidate, list };
}

function needHrConsent(state: DemoState) {
  if (!state.consents.find((item) => item.key === "hr_contact_dpdp")?.given) {
    throw refuse(409, "Accept the consent to contact your previous employers' HR teams under Privacy Consent first.");
  }
}

route("GET", "/portal/me/bgv", () => {
  const state = getState();
  return bgvList(state, me(state));
});
route("POST", "/portal/me/bgv", ({ body }) => {
  const employer = field(null, body, "employer_name");
  const email = field(null, body, "departmental_email").toLowerCase();
  if (!employer) throw refuse(422, "Enter the employer's name.");
  if (!EMAIL.test(email)) throw refuse(422, "Enter the HR team's email address.");
  return change((draft) => {
    needHrConsent(draft);
    const { candidate, list } = editInquiries(draft);
    if (list.length >= 2) throw refuse(409, "Only your last two employers are kept. Remove one to add another.");
    if (list.some((item) => item.departmental_email === email)) throw refuse(409, "You have already added this address.");
    list.push({ id: `bgv-${crypto.randomUUID().slice(0, 8)}`, employer_name: employer, departmental_email: email, domain_match_result: domainMatch(employer, email), status: "collected", inquiry_sent_at: null, response_received_at: null, parsed_fields: null, consents: [] });
    return reply(201, bgvList(draft, candidate));
  });
});
/** How long the sample HR team takes to reply to an inquiry. */
const HR_REPLY_MS = 8_000;

route("POST", "/portal/me/bgv/:id/dispatch", ({ params }) => {
  const sent = change((draft) => {
    needHrConsent(draft);
    const { candidate, list } = editInquiries(draft);
    const inquiry = list.find((item) => item.id === params.id);
    if (!inquiry) throw refuse(404, "Inquiry not found");
    if (inquiry.status === "parsed" || inquiry.status === "response_received") throw refuse(409, "This employer has already replied.");
    inquiry.status = "dispatched";
    inquiry.inquiry_sent_at = now();
    return bgvList(draft, candidate);
  });
  const id = myId();
  // The sample HR team answers, and the reply is read, as the product's would be.
  window.setTimeout(
    () =>
      update((draft) => {
        const candidate = draft.candidates.find((item) => item.id === id);
        const inquiry = candidate && readExtra(candidate).bgv?.find((item) => item.id === params.id);
        if (!inquiry || inquiry.status !== "dispatched") return;
        const job = candidate.profile.experience.find((item) => item.company.toLowerCase() === inquiry.employer_name.toLowerCase());
        inquiry.status = "parsed";
        inquiry.response_received_at = now();
        inquiry.parsed_fields = {
          duration: job ? `${job.from} to ${job.to}` : "As declared by the candidate",
          designation: job?.title ?? "As declared by the candidate",
          reporting_manager: null,
          compensation: "As declared by the candidate",
          exit_formalities: true,
          noc: "Issued",
          relieving_method: "Relieving letter",
        };
      }),
    HR_REPLY_MS,
  );
  return sent;
});
route("PUT", "/portal/me/bgv/:id/consents", ({ params, body }) => {
  const tenant = field(null, body, "tenant_id");
  const granted = (body as { granted?: unknown } | undefined)?.granted === true;
  return change((draft) => {
    const { candidate, list } = editInquiries(draft);
    const inquiry = list.find((item) => item.id === params.id);
    if (!inquiry) throw refuse(404, "Inquiry not found");
    if (!bgvList(draft, candidate).shareable_tenants.some((item) => item.tenant_id === tenant)) throw refuse(404, "You have not applied to that employer.");
    inquiry.consents = inquiry.consents.filter((item) => item.tenant_id !== tenant);
    if (granted) inquiry.consents.push({ tenant_id: tenant, tenant_name: findCompany(draft, tenant)?.name ?? null, consented_at: now() });
    return bgvList(draft, candidate);
  });
});

// ── Employment history for verification (bgv.py) ───────────────────────────

interface EmploymentRow {
  id: string;
  employer_name: string;
  designation: string;
  started_on: string;
  ended_on: string;
  hr_name: string;
  hr_email: string;
  correction_needed: boolean;
}
interface Employment {
  background: "fresher" | "experienced" | null;
  finalized: boolean;
  finalized_at: string | null;
  employments: EmploymentRow[];
}

const SUBMISSION_WARNING =
  "These details are used to contact each previous employer and verify your employment. Once you submit, they are FINAL and cannot be edited or removed, including by our support team. Please check every company name, job title, date and HR email address carefully before you submit.";

function employmentOf(candidate: Candidate): Employment {
  const kept = readExtra(candidate).employment;
  if (kept) return kept;
  const rows = candidate.profile.experience.slice(0, 2).map((job, index) => ({
    id: `emp-${candidate.id}-${index + 1}`,
    employer_name: job.company,
    designation: job.title,
    started_on: isoMonth(job.from),
    ended_on: job.to === "Present" ? "" : isoMonth(job.to),
    hr_name: "",
    hr_email: "",
    correction_needed: false,
  }));
  return { background: rows.length ? "experienced" : null, finalized: false, finalized_at: null, employments: rows };
}

const historyOut = (candidate: Candidate) => ({ ...employmentOf(candidate), submission_warning: SUBMISSION_WARNING });

function cleanRow(raw: unknown, id: string): EmploymentRow {
  const value = (key: string) => field(null, raw, key);
  return {
    id: value("id") || id,
    employer_name: value("employer_name"),
    designation: value("designation"),
    started_on: value("started_on"),
    ended_on: value("ended_on"),
    hr_name: value("hr_name"),
    hr_email: value("hr_email").toLowerCase(),
    correction_needed: false,
  };
}

function checkRow(row: EmploymentRow) {
  if (!row.employer_name || !row.designation || !row.started_on) throw refuse(422, "Give the employer, your job title and the date you started for every job.");
  if (!EMAIL.test(row.hr_email)) throw refuse(422, `Enter the HR email address for ${row.employer_name}.`);
  if (row.ended_on && row.ended_on < row.started_on) throw refuse(422, `The leaving date for ${row.employer_name} is before the joining date.`);
}

/** Ask one previous employer to confirm, through the form at /verify-employment. */
function askEmployer(draft: DemoState, candidate: Candidate, row: EmploymentRow) {
  const token = `check-${crypto.randomUUID().slice(0, 8)}`;
  const month = (iso: string) => (iso ? new Date(iso).toLocaleDateString("en-IN", { month: "short", year: "numeric" }) : "Present");
  draft.hiring.checks.push({ id: token, token, candidateId: candidate.id, employer: row.employer_name, title: row.designation, from: month(row.started_on), to: month(row.ended_on), hrEmail: row.hr_email, sentAt: now(), answeredAt: null, answers: {} });
  sendEmail(draft, {
    to: row.hr_email,
    toName: row.hr_name || `${row.employer_name} HR`,
    from: "Vivekium",
    template: "employment_check",
    data: { company: "Vivekium", candidate: candidate.profile.name, candidateId: candidate.id, employer: row.employer_name, link: `/verify-employment/${token}` },
  });
}

route("GET", "/bgv/me", () => historyOut(me()));
route("PUT", "/bgv/me", ({ body }) =>
  change((draft) => {
    const candidate = me(draft);
    const current = employmentOf(candidate);
    if (current.finalized) throw refuse(409, "Your employment history has been submitted and is final.");
    const sent = (body ?? {}) as { background?: unknown; employments?: unknown[]; finalize?: unknown };
    const background = sent.background === "fresher" || sent.background === "experienced" ? sent.background : null;
    const rows = background === "fresher" ? [] : (sent.employments ?? []).slice(0, 5).map((row, index) => cleanRow(row, `emp-${crypto.randomUUID().slice(0, 6)}-${index}`));
    const finalize = sent.finalize === true;
    if (finalize) {
      if (!background) throw refuse(422, "Say whether you are a fresher or have worked before.");
      if (background === "experienced" && rows.length === 0) throw refuse(422, "Add at least one previous job.");
      rows.forEach(checkRow);
    }
    const next: Employment = { background, finalized: finalize, finalized_at: finalize ? now() : null, employments: rows };
    extraOf(candidate).employment = next;
    if (finalize) rows.forEach((row) => askEmployer(draft, candidate, row));
    return historyOut(candidate);
  }),
);
route("POST", "/bgv/me/employers", ({ body }) =>
  change((draft) => {
    const candidate = me(draft);
    const current = employmentOf(candidate);
    if (!current.finalized) throw refuse(409, "Submit your employment history first.");
    if (current.employments.length >= 5) throw refuse(409, "Up to five jobs can be checked.");
    const row = cleanRow(body, `emp-${crypto.randomUUID().slice(0, 6)}`);
    checkRow(row);
    extraOf(candidate).employment = { ...current, background: "experienced", employments: [...current.employments, row] };
    askEmployer(draft, candidate, row);
    return historyOut(candidate);
  }),
);
route("PUT", "/bgv/me/employers/:id/hr-email", ({ params, body }) =>
  change((draft) => {
    const candidate = me(draft);
    const current = employmentOf(candidate);
    const row = current.employments.find((item) => item.id === params.id);
    if (!row) throw refuse(404, "Employment not found");
    const email = field(null, body, "hr_email").toLowerCase();
    if (!EMAIL.test(email)) throw refuse(422, "Enter a valid HR email address.");
    row.hr_email = email;
    row.correction_needed = false;
    extraOf(candidate).employment = current;
    askEmployer(draft, candidate, row);
    return historyOut(candidate);
  }),
);
