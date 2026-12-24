// @vitest-environment jsdom
// The demo host's V-HINT download is a real PDF: a valid file with a correct
// cross-reference table, every section in the server's order with the questions
// and answers last, the running header on every page, and no em dash.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { DemoRefusal, DemoReply, match } from "../router";
import { signIn } from "../session";
import { demoVHintReport } from "../handlers/vhint";
import "../handlers/vhint-pdf";
import { vhintPdf } from "./vhint";
import { paperItems } from "@/lib/vhint-report";
import { Page } from "./writer";

const LINK = "app-meena-data";

async function download(id: string): Promise<{ reply: DemoReply; text: string }> {
  const path = `/api/v2/vhint/links/${id}/pdf`;
  const found = match("GET", path)!;
  const reply = (await found.handler({ method: "GET", path, params: found.params, query: new URLSearchParams(), body: null, form: null })) as DemoReply;
  // jsdom's Blob has no arrayBuffer(); its FileReader reads the bytes.
  const buffer = await new Promise<ArrayBuffer>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as ArrayBuffer);
    reader.onerror = () => reject(reader.error);
    reader.readAsArrayBuffer(reply.body as Blob);
  });
  return { reply, text: new TextDecoder("latin1").decode(buffer) };
}

/** The text drawn on the pages, in drawing order, as a reader would extract it. */
const strings = (text: string) => [...text.matchAll(/\((.*?)\) Tj/g)].map((found) => found[1].replace(/\\([()\\])/g, "$1"));

function expectValidPdf(text: string): number {
  expect(text.startsWith("%PDF-1.4\n")).toBe(true);
  expect(text.endsWith("%%EOF\n")).toBe(true);
  const start = Number(text.match(/startxref\n(\d+)\n/)![1]);
  expect(text.slice(start, start + 4)).toBe("xref");
  const offsets = [...text.slice(start).matchAll(/^(\d{10}) 00000 n $/gm)].map((found) => Number(found[1]));
  offsets.forEach((offset, index) => expect(text.slice(offset).startsWith(`${index + 1} 0 obj`)).toBe(true));
  for (const found of text.matchAll(/<< \/Length (\d+) >>\nstream\n/g)) {
    const from = found.index! + found[0].length;
    expect(text.slice(from + Number(found[1]), from + Number(found[1]) + 10)).toBe("\nendstream");
  }
  expect(text).not.toMatch(/[\u0097\u2014]/);
  return (text.match(/\/Type \/Page /g) ?? []).length;
}

/** Every word starts inside the page's side margins. */
function expectInsideThePage(text: string): void {
  const places = [...text.matchAll(/ rg (-?[\d.]+) (-?[\d.]+) Td/g)].map(([, x, y]) => [Number(x), Number(y)]);
  expect(places.length).toBeGreaterThan(100);
  expect(places.filter(([x, y]) => x < 42 || x > 553 || y < 20 || y > 820)).toEqual([]);
}

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  update((draft) => {
    draft.session.company = "p-owner";
  });
  signIn({ portal: "company", personaId: "p-owner" });
});

describe("the V-HINT PDF on the demo host", () => {
  it("holds the whole report in the server's order, under the server's file name", async () => {
    const { reply, text } = await download(LINK);
    expect(reply.headers["Content-Type"]).toBe("application/pdf");
    expect(reply.headers["Content-Disposition"]).toMatch(/^attachment; filename="Vivekium_VHINT_Meena-Example_[A-Z0-9-]+_\d{8}\.pdf"$/);
    const pages = expectValidPdf(text);
    expectInsideThePage(text);
    const lines = strings(text);
    const headings = [
      "V-HINT Analysis Report", "The job", "Overall Analysis", "What was covered", "Must-have", "Nice-to-have", "Capabilities", "Functional depth", "Sector context", "Business impact",
      "Joining Prediction", "Stay Prediction", "Proctoring and Session Integrity", "Background Verification", "Questions and Answers", "Conceptual questions", "Case study questions",
    ];
    const positions = headings.map((heading) => lines.indexOf(heading));
    expect(positions.every((position) => position >= 0)).toBe(true);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
    for (let page = 1; page <= pages; page += 1) expect(lines).toContain(`Page ${page} of ${pages}`);
    for (const repeated of ["Position: Data Analyst", "Vivekium / Varpitech Private Limited"]) expect(lines.filter((line) => line === repeated)).toHaveLength(pages);
    for (const column of ["Education", "Address", "Identity", "proof"]) expect(lines).toContain(column);
    expect(lines.join(" ")).not.toMatch(/\d\s*%|\bscore\b/i);
  });

  it("prints every question with its answer and result", () => {
    const report = demoVHintReport(LINK)!;
    const lines = strings(new TextDecoder("latin1").decode(vhintPdf(report)));
    const items = paperItems(report.transcript);
    for (const item of items) expect(lines).toContain(`Question ${item.number}. ${item.kind}`);
    expect(lines.filter((line) => line === "Candidate's answer")).toHaveLength(items.length);
  });

  it("draws a radar for the whole and for each parameter, and holds no picture", () => {
    const report = demoVHintReport(LINK)!;
    const path = vi.spyOn(Page.prototype, "path");
    const text = new TextDecoder("latin1").decode(vhintPdf(report));
    // The line through the grades is the only path this wide: one for each radar.
    const drawn = path.mock.calls.filter(([, paint]) => paint.width === 1.5).map(([points]) => points.length);
    path.mockRestore();
    expect(drawn).toEqual([report.overall.radar.length, ...report.parameters.map((part) => part.chart.length)]);
    expect(text).not.toMatch(/\/Subtype \/Image|\/XObject| Do\b/);
    for (const { coverage } of report.parameters) expect(strings(text).join(" ")).toContain(coverage.split(" ").slice(0, 4).join(" "));
  });

  it("draws every sample report", () => {
    for (const { id, assessment } of getState().applications) {
      if (!assessment.report) continue;
      const report = demoVHintReport(id);
      if (!report) continue; // another company's
      const text = new TextDecoder("latin1").decode(vhintPdf(report));
      expect(expectValidPdf(text), id).toBeGreaterThan(8);
      expectInsideThePage(text);
    }
  }, 30_000);

  it("keeps the name of a part on the page of its first row, wherever on the page it falls", () => {
    for (let lower = 0; lower < 30; lower += 1) {
      const report = structuredClone(demoVHintReport(LINK)!);
      const { groups } = report.parameters[0];
      groups[0].remarks = Array(lower).fill("One line more.").join("\n\n");
      const pages = new TextDecoder("latin1").decode(vhintPdf(report)).split("endstream").map(strings);
      for (const group of groups.filter((one) => one.lines.length)) {
        // The name and its grade are the heading; the chart has the name alone.
        const named = (lines: string[]) => lines.findIndex((line, index) => line === group.label && lines[index + 1] === group.grade);
        const page = pages.find((lines) => named(lines) >= 0)!;
        expect(page.indexOf("Requirement", named(page)), `${group.label}, ${lower} lines lower`).toBeGreaterThan(0);
      }
    }
  }, 30_000);

  it("carries a row, an answer and code longer than a page onto the next ones", () => {
    const report = structuredClone(demoVHintReport(LINK)!);
    const long = "A careful sentence about this work. ".repeat(400);
    report.parameters[0].groups[0].lines[0].finding = long;
    Object.assign(report.transcript.sections[0].items[0], { answer: long, answer_code: { language: "python", text: "print('x' * 200)  # ".repeat(20).concat("\n").repeat(90) } });
    const text = new TextDecoder("latin1").decode(vhintPdf(report));
    expect(expectValidPdf(text)).toBeGreaterThan(22);
    expectInsideThePage(text);
  });

  it("refuses, with the reason, a candidate who said no and a person without the permission", async () => {
    await expect(download("app-kiran-backend")).rejects.toMatchObject({ status: 403, detail: expect.stringMatching(/no current consent/i) });
    signIn({ portal: "company", personaId: "p-interviewer" });
    await expect(download(LINK)).rejects.toBeInstanceOf(DemoRefusal);
  });
});
