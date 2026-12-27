// @vitest-environment jsdom
// The screen and the PDF are the same report. Both are asked for the way a
// person gets them, and every grade and evidence word is compared in order.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, expect, it } from "vitest";

import { runtimeOf } from "@/lib/demo-backend/handlers/candidate-assessment";
import "@/lib/demo-backend/handlers/vhint-pdf";
import { DemoReply, match } from "@/lib/demo-backend/router";
import { signIn } from "@/lib/demo-backend/session";
import { finishAssessment } from "@/lib/demo-sim/actions";
import { interviewRecord, readInterview, writeInterview, type AnswerRecord } from "@/lib/demo-sim/interview";
import { resetDemo, update } from "@/lib/demo-sim/store";
import type { VHintReport } from "@/lib/vhint-report-v14";
import { SAMPLE_REPORT } from "./report-fixture";
import { VHintReportView } from "./report";

const SAT = "app-john-backend";
const WORDS: string[] = ["Very High", "High", "Medium", "Low", "Not enough information", "Shown", "Only stated", "Not shown"];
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
    if (isWord(textContent!) && !parentElement!.closest("svg")) found.push(textContent!);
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

const inPdf = async (path: string): Promise<string[]> => (await drawnIn(path)).filter(isWord);

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  update((draft) => {
    draft.session.company = "p-owner";
    const application = draft.applications.find((item) => item.id === SAT)!;
    const setup = draft.hiring.setups[application.jobId];
    const interview = writeInterview(setup, "Managerial", draft.candidates.find((item) => item.id === application.candidateId)!.profile);
    // Every level of answer, one follow-up and one left open.
    const said = ["Fine.", "I built and tested the service with the team.", "I built the release plan with the team, tested it with customers and fixed every issue we found before the deadline, because quality mattered most.", "When I led the project we decided to rebuild the data system so that customers got results faster. I set up testing, planned the release with the team and measured the results each week for the business."];
    const answers: Record<number, AnswerRecord> = Object.fromEntries(
      interview.questions.slice(0, -1).map(({ position }) => [position, { main: said[position % 4], input: "typed", labels: [position % 4 ? "substantive" : "short"], ...(position % 4 ? {} : { extra: said[3], extraKind: "follow_up" }) }]),
    );
    const at = new Date().toISOString();
    Object.assign(application.assessment, { consentedAt: at, reportDownload: true });
    const runtime = runtimeOf(application);
    runtime.sessionId = "sess";
    runtime.interview = { interview, readyAt: at, startedAt: at, deadlineAt: at, finishedAt: at, endReason: "completed", turnSeq: 0, position: 16, turnKind: "main", messages: [], answers, draft: null, waiting: null, waited: true };
    finishAssessment(draft, SAT, interviewRecord(readInterview(interview, answers, setup.skills.must)));
  });
  signIn({ portal: "company", personaId: "p-owner" });
});
afterEach(cleanup);

it.each([SAT, "app-meena-data"])("%s: every grade and proof word on the screen is the one in the PDF, in the same order", async (id) => {
  const screen = onScreen((await get(`/api/v2/vhint/links/${id}`)) as VHintReport);
  const pdf = await inPdf(`/api/v2/vhint/links/${id}/pdf`);
  expect(screen.length).toBeGreaterThan(30);
  expect(pdf).toEqual(screen);
});

it.each([SAT, "app-meena-data"])("%s: a part of the report has one heading, on the screen and in the PDF", async (id) => {
  const { container } = render(<VHintReportView report={(await get(`/api/v2/vhint/links/${id}`)) as VHintReport} />);
  const drawn = (await drawnIn(`/api/v2/vhint/links/${id}/pdf`)).join(" ").replace(/\s+/g, " ");
  const headings = [...container.querySelectorAll("article h1, article h2, article h3, article h4:not(li h4), article th[scope=col]")].map((node) => node.textContent!);
  expect(headings.length).toBeGreaterThan(20);
  for (const heading of new Set(headings)) expect(drawn, heading).toContain(heading.replaceAll("(", "\\(").replaceAll(")", "\\)"));
});

it("the product's own PDF gives each section the heading it has on the screen", async () => {
  const source = readFileSync(resolve(process.cwd(), "../backend/app/services/vhint/pdf.py"), "utf-8");
  // `_heading("eyebrow", "Title")` opens a section, `_p("Title", "h2")` a part of one; "h3" is a caption inside it.
  const titles = [/_heading\(\s*"[^"]*",\s*"([^"]+)"/g, /_p\(\s*"([^"]+)",\s*"h2"/g];
  const printed = titles.flatMap((title) => [...source.matchAll(title)].map((found) => found[1]));
  // The sample has every block, the demo's people not all of them.
  const report = SAMPLE_REPORT;
  const { container } = render(<VHintReportView report={report} />);
  const onPage = [...container.querySelectorAll("article h2, article h3")].map((node) => node.textContent!);
  expect(printed.length).toBeGreaterThan(8);
  for (const title of printed) expect(onPage, `printed as "${title}"`).toContain(title);
  // The captions are compared with the demo's PDF, which prints the same page.
  const demo = readFileSync(resolve(process.cwd(), "lib/demo-backend/pdf/vhint.ts"), "utf-8");
  const captions = [...source.matchAll(/_p\(\s*"([^"]+)",\s*"h3"/g)].map((found) => found[1]);
  expect(captions.length).toBeGreaterThan(3);
  for (const caption of captions) expect(demo, `captioned "${caption}"`).toContain(`"${caption}"`);
  // The other way: a section of the screen is named in the PDF's source, or is a part, whose name comes with the report.
  const sections = [...container.querySelectorAll("article h2")].map((node) => node.textContent!).filter((title) => !report.parts.some(({ label }) => label === title));
  for (const title of sections) expect(source, `on the screen as "${title}"`).toContain(`"${title}"`);
});
