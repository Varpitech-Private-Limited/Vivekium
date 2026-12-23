// @vitest-environment jsdom
// The screen and the PDF are the same report. Both are asked for the way a
// person gets them, and every grade and evidence word is compared in order.
import { cleanup, render, screen as page } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, expect, it } from "vitest";

import { DEMO_PAPERS } from "@/lib/demo-backend/content/papers";
import { paperReport, readPaper } from "@/lib/demo-backend/content/papers/reading";
import { runtimeOf } from "@/lib/demo-backend/handlers/candidate-assessment";
import "@/lib/demo-backend/handlers/vhint-pdf";
import { DemoReply, match } from "@/lib/demo-backend/router";
import { signIn } from "@/lib/demo-backend/session";
import { finishAssessment } from "@/lib/demo-sim/actions";
import { resetDemo, update } from "@/lib/demo-sim/store";
import { MATCH_WORDS, type VHintReport } from "@/lib/vhint-report";
import { VHintReportView } from "./report";

const SAT = "app-john-backend";
const WORDS: string[] = [...MATCH_WORDS, "Not assessed", "Strong evidence", "Moderate evidence", "Limited evidence", "Very High", "High", "Medium", "Low"];
const isWord = (text: string) => WORDS.includes(text);

async function get(path: string): Promise<unknown> {
  const { handler, params } = match("GET", path)!;
  return handler({ method: "GET", path, params, query: new URLSearchParams(), body: null, form: null });
}

/** The words of the report on the screen, in reading order, without the list of sections and the bars that repeat them beside a chart. */
function onScreen(report: VHintReport): string[] {
  const { container } = render(<VHintReportView report={report} />);
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  const found: string[] = [];
  while (walker.nextNode()) {
    const { textContent, parentElement } = walker.currentNode;
    if (isWord(textContent!) && !parentElement!.closest("nav, ul[aria-label$='part by part']")) found.push(textContent!);
  }
  return found;
}

/** Every line of text drawn in the PDF, in order. */
async function drawnIn(path: string): Promise<string[]> {
  const { body } = (await get(path)) as DemoReply;
  const text = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error);
    reader.readAsText(body as Blob, "latin1");
  });
  return [...text.matchAll(/\((.*?)\) Tj/g)].map((found) => found[1]);
}

async function inPdf(path: string): Promise<string[]> {
  const drawn = await drawnIn(path);
  // The large overall grade takes two lines.
  return drawn.map((line, index) => (line === "Matching" && isWord(`${drawn[index - 1]} Matching`) ? `${drawn[index - 1]} Matching` : line)).filter(isWord);
}

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  update((draft) => {
    draft.session.company = "p-owner";
    const paper = DEMO_PAPERS["managerial-engineering"];
    // Every level of answer, and two left open.
    const answers = Object.fromEntries(
      paper.questions.map((question, index) => {
        if (question.type === "coding" || index % 13 === 12) return [question.id, null];
        const { id } = question.options[index % 4];
        return [question.id, question.type === "mcq_multi" ? { selected_option_ids: [id] } : { selected_option_id: id }];
      }),
    );
    const at = new Date().toISOString();
    const application = draft.applications.find((item) => item.id === SAT)!;
    Object.assign(application.assessment, { consentedAt: at, reportDownload: true });
    const runtime = runtimeOf(application);
    runtime.sessionId = "sess";
    runtime.paper = { paper, readyAt: at, startedAt: at, deadlineAt: at, finishedAt: at, submitReason: "candidate", answers, submitted: [], reached: 0, pending: null };
    finishAssessment(draft, SAT, paperReport(readPaper(paper, answers, draft.hiring.setups[application.jobId])));
  });
  signIn({ portal: "company", personaId: "p-owner" });
});
afterEach(cleanup);

it.each([SAT, "app-meena-data"])("%s: every grade and evidence word on the screen is the one in the PDF", async (id) => {
  const screen = onScreen((await get(`/api/v2/vhint/links/${id}`)) as VHintReport);
  const pdf = await inPdf(`/api/v2/vhint/links/${id}/pdf`);
  expect(screen.length).toBeGreaterThan(40);
  // The scale and the overall section hold the same words in another order: five grades, then the overall, its evidence and the four parameters.
  expect(pdf.slice(0, 5)).toEqual(screen.slice(0, 5));
  expect([...pdf.slice(5, 11)].sort()).toEqual([...screen.slice(5, 11)].sort());
  expect(pdf[5]).toBe(screen[5]);
  expect(pdf[6]).toBe(screen[10]);
  expect(pdf.slice(11)).toEqual(screen.slice(11));
});

it.each([SAT, "app-meena-data"])("%s: a part of the report has one heading, on the screen and in the PDF", async (id) => {
  const { container } = render(<VHintReportView report={(await get(`/api/v2/vhint/links/${id}`)) as VHintReport} />);
  const drawn = (await drawnIn(`/api/v2/vhint/links/${id}/pdf`)).join(" ").replace(/\s+/g, " ");
  // The PDF prints the remarks in a tinted box and the signals as a table, without a heading of their own.
  const headings = [...container.querySelectorAll("article h2, article h3, article h4:not(li h4), article th")].map((node) => node.textContent!).filter((text) => !["Remarks", "Signals"].includes(text));
  expect(headings.length).toBeGreaterThan(40);
  for (const heading of new Set(headings)) expect(drawn, heading).toContain(heading.replaceAll("(", "\\(").replaceAll(")", "\\)"));
});

it("the product's own PDF gives each section the heading it has on the screen", async () => {
  const source = readFileSync(resolve(process.cwd(), "../backend/app/services/vhint/pdf.py"), "utf-8");
  // `_heading("eyebrow", "Title")` and `_prediction("Title")` open a section, `_p("Title", "h2")` a part of one; "h3" is a caption inside it.
  const titles = [/_heading\(\s*"[^"]*",\s*"([^"]+)"/g, /_prediction\(\s*"([^"]+)"/g, /_p\(\s*"([^"]+)",\s*"h2"/g];
  const printed = titles.flatMap((title) => [...source.matchAll(title)].map((found) => found[1]));
  const report = (await get(`/api/v2/vhint/links/${SAT}`)) as VHintReport;
  const { container } = render(<VHintReportView report={report} />);
  const onPage = [...container.querySelectorAll("article h2")].map((node) => node.textContent!);
  expect(printed.length).toBeGreaterThan(5);
  for (const title of printed) expect(onPage, `printed as "${title}"`).toContain(title);
  // The captions are print only in part, so they are compared with the demo's PDF, which prints the same page.
  const demo = readFileSync(resolve(process.cwd(), "lib/demo-backend/pdf/vhint.ts"), "utf-8");
  const captions = [...source.matchAll(/_p\(\s*"([^"]+)",\s*"h3"/g)].map((found) => found[1]);
  expect(captions.length).toBeGreaterThan(3);
  for (const caption of captions) expect(demo, `captioned "${caption}"`).toContain(`"${caption}"`);
  // The other way: a section of the screen is named in the PDF's source, or is a parameter, whose name comes with the report.
  const sections = [...container.querySelectorAll("article h2")].map((node) => node.textContent!).filter((title) => !report.parameters.some(({ label }) => label === title));
  for (const title of sections) expect(source, `on the screen as "${title}"`).toContain(`"${title}"`);
});

it("several correct answers are a list on the screen, a line each in the PDF", async () => {
  render(<VHintReportView report={(await get(`/api/v2/vhint/links/${SAT}`)) as VHintReport} />);
  const drawn = await drawnIn(`/api/v2/vhint/links/${SAT}/pdf`);
  const [label] = page.getAllByText("Correct answers");
  const options = [...label.parentElement!.querySelectorAll("li")].map((node) => node.textContent!);
  expect(options.length).toBeGreaterThan(1);
  const at = drawn.indexOf("Correct answers");
  expect(drawn[at + 1]).toMatch(/^(\\225|\u2022|\x95)$/);
  expect(options[0].startsWith(drawn[at + 2].replaceAll("\\", ""))).toBe(true);
  expect(drawn).toContain("Candidate's answer");
  expect(drawn).not.toContain("Answer");
});
