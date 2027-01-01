// A minimal PDF 1.4 writer for the demo's "Copy of your data". The demo makes
// no network call and the frontend has no PDF library, so the file is built
// here: Helvetica, plain text lines, A4 pages, a correct cross-reference table.
import { day } from "./format";
import { findCompany, findJob } from "./actions";
import type { Candidate, DemoState } from "./types";

const WIDTH = 90; // characters per line at 11pt Helvetica inside the margins
const PER_PAGE = 50;

/** Keep the text ASCII and safe inside a PDF string. */
const clean = (text: string) =>
  text.replace(/\u20b9/g, "Rs ").replace(/[^\x20-\x7e]/g, "?").replace(/[\\()]/g, "\\$&");

function wrap(line: string): string[] {
  const out: string[] = [];
  let rest = line;
  while (rest.length > WIDTH) {
    const cut = rest.lastIndexOf(" ", WIDTH);
    const at = cut > 0 ? cut : WIDTH;
    out.push(rest.slice(0, at));
    rest = rest.slice(at).trimStart();
  }
  out.push(rest);
  return out;
}

/** The PDF file as a string. Every character is ASCII, so its length is its byte count. */
export function pdfSource(lines: string[]): string {
  const all = lines.flatMap(wrap);
  const pages: string[][] = [];
  for (let i = 0; i < all.length; i += PER_PAGE) pages.push(all.slice(i, i + PER_PAGE));
  if (pages.length === 0) pages.push([]);

  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    `<< /Type /Pages /Kids [${pages.map((_, i) => `${4 + i * 2} 0 R`).join(" ")}] /Count ${pages.length} >>`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  pages.forEach((page, i) => {
    const stream = ["BT", "/F1 11 Tf", "14 TL", "50 792 Td", ...page.map((line) => `(${clean(line)}) Tj T*`), "ET"].join("\n");
    const pageObject = `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents ${5 + i * 2} 0 R >>`;
    objects.push(pageObject, `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
  });

  let out = "%PDF-1.4\n";
  const offsets = objects.map((body, i) => {
    const at = out.length;
    out += `${i + 1} 0 obj\n${body}\nendobj\n`;
    return at;
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  out += offsets.map((at) => `${String(at).padStart(10, "0")} 00000 n \n`).join("");
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return out;
}

export const textPdf = (lines: string[]): Blob => new Blob([pdfSource(lines)], { type: "application/pdf" });

/** What the candidate's copy of their data says, line by line. */
export function dataCopyLines(state: DemoState, candidate: Candidate): string[] {
  const { profile } = candidate;
  const lines = [
    "Copy of your data",
    "",
    "Profile",
    `Name: ${profile.name}`,
    `Email: ${profile.email}`,
    `Phone: ${profile.phone}`,
    `Account mobile number: ${state.personas.find((item) => item.id === candidate.id)?.mobile ?? "Not given"}`,
    `City: ${profile.city}`,
    `What you do: ${profile.headline}`,
    `About you: ${profile.summary}`,
    `Skills: ${profile.skills.join(", ")}`,
    "",
    "Experience",
    ...profile.experience.map((job) => `${job.title}, ${job.company}, ${job.from} to ${job.to}`),
    "",
    "Education",
    ...profile.education.map((item) => `${item.degree}, ${item.school}`),
    "",
    "Applications",
  ];
  for (const application of state.applications.filter((a) => a.candidateId === candidate.id)) {
    const job = findJob(state, application.jobId);
    const company = findCompany(state, job?.companyId);
    const row = `${job?.title ?? "A role"}, ${company?.name ?? "a company"}: ${application.outcome ?? application.stage}, applied ${day(application.appliedAt)}`;
    lines.push(row);
  }
  lines.push("", "Consents", ...state.consents.map((consent) => `${consent.given ? "Accepted" : "Rejected"}: ${consent.text}`));
  return lines;
}
