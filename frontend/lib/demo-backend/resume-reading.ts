// The demo's reading of a resume: what services/resume_parsing.py keeps and
// what services/profile_autofill.py suggests from it. No model is asked: the
// headings and the dates of the text say which line is what.
import type { AnswerValue } from "@/components/candidate-profile-form";
import type { CandidateProfile } from "@/lib/demo-sim/types";
import { findUpload, storedBlob } from "./blobs";
import { documentText } from "./document-text";
import { refuse } from "./router";

interface Job {
  title: string;
  company: string;
  /** YYYY-MM; `end` is null for the present job. */
  start: string;
  end: string | null;
  work: string;
}
interface Study {
  degree: string;
  institution: string;
  year: string;
}
export interface ReadResume {
  name: string | null;
  email: string | null;
  phone: string | null;
  summary: string;
  skills: string[];
  jobs: Job[];
  education: Study[];
}

/** The product's words for a file that does not open. */
export const UNREADABLE =
  "This file could not be read. It may be damaged or protected by a password. Save it again as a PDF or Word (.docx) file and upload the new copy.";

export interface TakenResume {
  key: string;
  filename: string;
  size: number;
  /** Null when the file does not open. */
  read: ReadResume | null;
}

/** An uploaded resume, read from this tab's memory. */
export async function readUpload(uploadId: string): Promise<TakenResume> {
  const upload = findUpload(uploadId);
  const blob = upload && storedBlob(upload.key);
  if (!upload || !blob) throw refuse(422, "Attach the resume again: this upload was not found.");
  if (!/\.(pdf|docx)$/i.test(upload.filename)) throw refuse(422, "Upload a PDF or DOCX resume.");
  const text = await documentText(await blob.arrayBuffer(), upload.filename);
  return { key: upload.key, filename: upload.filename, size: upload.sizeBytes, read: text === null ? null : readResume(text) };
}

// ── Who it is (resume_parsing.extract_contact_identity) ─────────────────────

const NOT_A_NAME = new Set("resume curriculum vitae cv profile summary objective contact address phone email experience education skills projects certifications linkedin github".split(" "));

function nameIn(lines: string[]): string | null {
  for (const raw of lines.slice(0, 12)) {
    const line = raw.replace(/\s+/g, " ").replace(/^[\s|,\-·•]+|[\s|,\-·•]+$/g, "");
    const words = line.split(" ");
    if (line.length < 2 || line.length > 60 || /[@\d]/.test(line) || words.length < 2 || words.length > 5) continue;
    if (words.some((word) => NOT_A_NAME.has(word.toLowerCase().replace(/:/g, ""))) || !words.every((word) => /^\p{L}/u.test(word))) continue;
    return line;
  }
  return null;
}

// ── The sections ────────────────────────────────────────────────────────────

const HEADINGS: [keyof Sections | "other", RegExp][] = [
  ["jobs", /^(professional |work |employment |career |relevant )?(experience|history|employment)( details| history)?$/],
  ["education", /^(education|educational|academic|academics)( and training| qualifications?| background| details| profile)?$|^qualifications?$/],
  ["skills", /^(key |technical |core |professional |it )*(skills|competencies|expertise|skill set)( and tools| summary)?$/],
  ["summary", /^(professional |career |executive |personal )?(summary|profile|objective|about me|about)$/],
  ["other", /^(personal |academic |key |major )?(projects?|certifications?|certificates|languages|interests|hobbies|awards|achievements|declaration|references|contact|contact details|details|publications|volunteering|training|activities)( and .*)?$/],
];
interface Sections {
  summary: string[];
  jobs: string[];
  education: string[];
  skills: string[];
}

function sectionsOf(lines: string[]): Sections {
  const sections: Sections = { summary: [], jobs: [], education: [], skills: [] };
  let into: string[] | null = null;
  for (const line of lines) {
    const words = line.toLowerCase().replace(/&/g, "and").replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
    const heading = line.length <= 40 && HEADINGS.find(([, pattern]) => pattern.test(words));
    if (heading) into = heading[0] === "other" ? null : sections[heading[0]];
    else into?.push(line);
  }
  return sections;
}

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const MONTH = "(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\\.?,?\\s*'?";
const WHEN = `(?:${MONTH}\\d{4}|\\d{1,2}\\s*/\\s*\\d{4}|\\d{4})`;
const RANGE = new RegExp(`[(\\[]?\\b(${WHEN})\\s*(?:-|–|to|until)\\s*(${WHEN}|present|current|now|today|till date|to date|date)\\b[)\\]]?`, "i");
const BULLET = /^[•·▪●○◦‣*\-–]\s*/;

function monthOf(text: string): string {
  const year = /\d{4}/.exec(text)?.[0];
  const named = MONTHS.indexOf(text.trim().slice(0, 3).toLowerCase()) + 1;
  const month = named || Number(/^\s*(\d{1,2})\s*\//.exec(text)?.[1] ?? 1);
  return `${year}-${String(Math.min(12, Math.max(1, month))).padStart(2, "0")}`;
}

const TITLE = /\b(engineer|developer|manager|analyst|lead|leader|head|director|officer|executive|consultant|architect|designer|scientist|intern|trainee|associate|specialist|administrator|accountant|recruiter|assistant|coordinator|supervisor|teacher|nurse|president|founder|partner|programmer|tester|writer|editor|representative|technician|operator|controller|auditor|advisor)\b/i;
const partsOf = (line: string) => line.split(/\s{2,}|\t|\s*[|•·]\s*|\.\s+|,\s+|\s+(?:at|@)\s+|\s[-–]\s/).map((part) => part.replace(/^[\s,.:;()-]+|[\s,:;()-]+$/g, "")).filter(Boolean);
/** A line that heads a job rather than telling of it. */
const isHeader = (line: string | undefined): line is string => Boolean(line) && !BULLET.test(line!) && line!.length <= 90 && !/[.;]$/.test(line!.trim());

function jobsIn(lines: string[]): Job[] {
  const dated = lines.flatMap((line, at) => (RANGE.test(line) ? [at] : []));
  const taken = new Set<number>();
  const jobs = dated.map((at) => {
    const range = RANGE.exec(lines[at])!;
    taken.add(at);
    const parts = partsOf(lines[at].replace(range[0], "  "));
    // A header may stand on up to two lines before the dates, or on the one after.
    for (const near of [at - 1, at + 1, at - 2]) {
      if (parts.length >= 2 && parts.some((part) => TITLE.test(part))) break;
      if (taken.has(near) || dated.includes(near) || !isHeader(lines[near]) || (near === at - 2 && !taken.has(at - 1))) continue;
      taken.add(near);
      if (near < at) parts.unshift(...partsOf(lines[near]));
      else parts.push(...partsOf(lines[near]));
    }
    const title = parts.find((part) => TITLE.test(part)) ?? parts[0] ?? "";
    return { title, company: parts.find((part) => part !== title) ?? "", start: monthOf(range[1]), end: /\d/.test(range[2]) ? monthOf(range[2]) : null, work: "" };
  });
  jobs.forEach((job, index) => {
    const until = dated[index + 1] ?? lines.length;
    job.work = lines.slice(dated[index] + 1, until).filter((_, at) => !taken.has(dated[index] + 1 + at)).map((line) => line.replace(BULLET, "").trim()).join(" ").slice(0, 600);
  });
  return jobs.filter((job) => job.title || job.company);
}

/** `profile_autofill._EDUCATION_ROWS`: the row of the form a degree belongs to. */
const EDUCATION_ROWS: [string, RegExp][] = [
  ["class_x", /\b(class\s*x|10th|ssc|sslc|matriculation|secondary school)\b/i],
  ["class_xii", /\b(class\s*xii|12th|hsc|intermediate|higher secondary|puc)\b/i],
  ["post_graduation", /\b(master|m\.?\s?tech|m\.?\s?e\b|mba|m\.?\s?sc|m\.?\s?com|m\.?\s?a\b|mca|pgdm|post\s*grad|ph\.?\s?d)/i],
  ["graduation", /\b(bachelor|b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|b\.?\s?com|b\.?\s?a\b|bca|bba|graduat)/i],
  ["diploma", /\b(diploma|vocational|iti)\b/i],
  ["certifications", /\bcertif/i],
];
const SCHOOL = /\b(university|college|institute|school|academy|iit|nit|iiit|polytechnic|vidyalaya|board)\b/i;

function educationIn(wrapped: string[]): Study[] {
  // "Institute of" ends where the column did: its next line belongs to it.
  const lines = wrapped.join("\n").replace(/ (of|and|for|the)\n/gi, " $1 ").split("\n");
  const found: Study[] = [];
  let now: Study | null = null;
  for (const line of lines) {
    const years = line.match(/\b(19|20)\d{2}\b/g);
    const parts = partsOf(line.replace(RANGE, "  ").replace(/\b(19|20)\d{2}\b/g, "  ")).filter((part) => /\p{L}/u.test(part));
    const degree = parts.find((part) => EDUCATION_ROWS.some(([, pattern]) => pattern.test(part)) && !(SCHOOL.test(part) && parts.length > 1 && part !== parts[0]));
    // A school named before its degree belongs to the degree that follows.
    if (degree && (!now || now.degree)) found.push((now = { degree: "", institution: "", year: "" }));
    else if (!now && parts.some((part) => SCHOOL.test(part))) found.push((now = { degree: "", institution: "", year: "" }));
    if (!now) continue;
    if (degree && !now.degree) {
      const next = parts[parts.indexOf(degree) + 1];
      now.degree = next && !SCHOOL.test(next) && /^(b|m)\.?\s?(tech|e|sc|com|a)\.?$|^(class|mba|mca|bca|bba|bachelor|master)\b/i.test(degree) && next !== now.institution ? `${degree}, ${next}` : degree;
    }
    now.institution ||= parts.find((part) => part !== degree && SCHOOL.test(part)) ?? "";
    now.year = years?.at(-1) ?? now.year;
  }
  return found.filter((item) => item.degree);
}

export function readResume(text: string): ReadResume {
  // Pay is kept out before anything is read, as compensation_guard does.
  const lines = text.split(/\r?\n/).map((line) => line.replace(/ +/g, " ").trim()).filter((line) => line && !/\b(ctc|lpa|salary|compensation|remuneration)\b/i.test(line));
  const { summary, jobs, education, skills } = sectionsOf(lines);
  const phone = /(?:\+?\d[\d\s\-().]{7,17}\d)/.exec(text)?.[0].replace(/[^\d+]/g, "").slice(0, 20);
  return {
    name: nameIn(lines),
    email: /[\w.%+-]+@[\w.-]+\.[a-z]{2,24}/i.exec(text)?.[0].toLowerCase() ?? null,
    phone: phone || null,
    summary: summary.join(" ").slice(0, 700),
    skills: [...new Set(skills.flatMap((line) => line.replace(BULLET, "").replace(/^[^:,]{2,30}:\s*/, "").split(/[,;|•·\t]/)).map((skill) => skill.trim().replace(/\.$/, "")).filter((skill) => /\p{L}/u.test(skill) && skill.length <= 40))].slice(0, 30),
    jobs: jobsIn(jobs),
    education: educationIn(education),
  };
}

// ── What it fills ───────────────────────────────────────────────────────────

/** Months at work, each counted once however many jobs share it. */
function monthsWorked(jobs: Job[]): number {
  const months = new Set<number>();
  const count = (text: string) => Number(text.slice(0, 4)) * 12 + Number(text.slice(5)) - 1;
  const today = count(new Date().toISOString().slice(0, 7));
  for (const job of jobs) for (let month = count(job.start); month < (job.end ? count(job.end) : today); month += 1) months.add(month);
  return months.size;
}

/** `profile_autofill.suggest`: only what the resume says, in the form's own keys. Pay is never suggested. */
export function suggest(read: ReadResume): Record<string, AnswerValue> {
  const answers: Record<string, AnswerValue> = {};
  if (read.name) answers.declaration_full_name = read.name;
  const months = monthsWorked(read.jobs);
  if (months) answers.total_experience = [months >= 12 ? `${Math.floor(months / 12)} Years` : "", months % 12 ? `${months % 12} Months` : ""].filter(Boolean).join(" ");
  const latest = read.jobs.find((job) => !job.end) ?? read.jobs[0];
  if (latest) {
    if (latest.company) answers.last_company_name = latest.company;
    if (latest.title) answers.last_designation = latest.title;
    answers.date_of_joining = `${latest.start}-01`;
    if (latest.end) answers.date_of_leaving = `${latest.end}-01`;
    answers.currently_employed = !latest.end;
  }
  const rows: Record<string, Record<string, string>> = {};
  for (const { degree, institution, year } of read.education) {
    const row = EDUCATION_ROWS.find(([, pattern]) => pattern.test(degree))?.[0] ?? "others";
    rows[row] ??= { course: degree, ...(institution ? { institute: institution } : {}), ...(year ? { year_of_passing: year } : {}) };
  }
  if (Object.keys(rows).length) answers.education = rows;
  return answers;
}

const monthName = (month: string | null) => (month ? new Date(`${month}-01T00:00:00Z`).toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" }) : "Present");

/** The part of a profile the hiring team reads that comes from the resume. */
export const profileFrom = (read: ReadResume): Pick<CandidateProfile, "headline" | "summary" | "skills" | "experience" | "education"> => ({
  headline: (read.jobs.find((job) => !job.end) ?? read.jobs[0])?.title ?? "",
  summary: read.summary,
  skills: read.skills,
  experience: read.jobs.map((job) => ({ company: job.company, title: job.title, location: "", from: monthName(job.start), to: monthName(job.end), work: job.work })),
  education: read.education.map((item) => ({ degree: item.degree, school: item.institution, from: "", to: item.year })),
});
