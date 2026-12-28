// @vitest-environment jsdom
// The demo host's V-HINT download is a real PDF: a valid file with a correct
// cross-reference table, every section of the Version 14 layout in the server's
// order with the full conversation last, the running header on every page, and
// no em dash.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { DemoRefusal, DemoReply, match } from "../router";
import { signIn } from "../session";
import { demoVHintReport } from "../handlers/vhint";
import "../handlers/vhint-pdf";
import { vhintPdf } from "./vhint";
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
      "V-HINT Analysis", "Overall analysis", "Three strengths", "Confirm before you decide", "What each grade means for this job",
      "Part 1", "Each requirement", "Part 2", "Each area", "Part 3", "Part 4", "Each agreed result", "Part 5", "Join and Stay",
      "What they expect and what the job offers", "If they join", "What past employers confirmed", "How the conversation took place", "The full conversation",
    ];
    const positions = headings.map((heading) => lines.indexOf(heading));
    expect(positions.every((position) => position >= 0), String(headings.filter((_, index) => positions[index] < 0))).toBe(true);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
    for (let page = 1; page <= pages; page += 1) expect(lines).toContain(`Page ${page} of ${pages}`);
    for (const repeated of ["Position: Data Analyst", "Vivekium / Varpitech Private Limited", "V-HINT Analysis"]) expect(lines.filter((line) => line === repeated).length).toBeGreaterThanOrEqual(pages);
    for (const column of ["Education", "Address", "Identity"]) expect(lines).toContain(column);
    expect(lines.join(" ")).not.toMatch(/\d\s*%|\bscore\b|proctoring|integrity|do not proceed/i);
  });

  it("prints every question of the conversation", () => {
    const report = demoVHintReport(LINK)!;
    const lines = strings(new TextDecoder("latin1").decode(vhintPdf(report))).join(" ");
    expect(report.questions_answers.items.length).toBeGreaterThan(3);
    for (const item of report.questions_answers.items) expect(lines).toContain(`${item.ref}. ${item.kind}`);
  });

  it("draws a radar for the summary and for each part, and holds no picture", () => {
    const report = demoVHintReport(LINK)!;
    const path = vi.spyOn(Page.prototype, "path");
    const text = new TextDecoder("latin1").decode(vhintPdf(report));
    // The line through the grades is the only path this wide: one for each radar.
    const drawn = path.mock.calls.filter(([, paint]) => paint.width === 1.5).map(([points]) => points.length);
    path.mockRestore();
    expect(drawn).toEqual([report.summary.parts.length, ...report.parts.map((part) => part.groups.length)]);
    expect(text).not.toMatch(/\/Subtype \/Image|\/XObject| Do\b/);
  });

  it("draws every sample report", () => {
    for (const { id, assessment } of getState().applications) {
      if (!assessment.report) continue;
      const report = demoVHintReport(id);
      if (!report) continue; // another company's
      const text = new TextDecoder("latin1").decode(vhintPdf(report));
      expect(expectValidPdf(text), id).toBeGreaterThan(4);
      expectInsideThePage(text);
    }
  }, 30_000);

  it("carries an item and an answer longer than a page onto the next ones", () => {
    const report = structuredClone(demoVHintReport(LINK)!);
    const long = "A careful sentence about this work. ".repeat(400);
    report.parts[0].items[0].remark = long;
    report.questions_answers.items[0].answer = long;
    const text = new TextDecoder("latin1").decode(vhintPdf(report));
    expect(expectValidPdf(text)).toBeGreaterThan(10);
    expectInsideThePage(text);
  });

  it("refuses, with the reason, a candidate who said no and a person without the permission", async () => {
    await expect(download("app-kiran-backend")).rejects.toMatchObject({ status: 403, detail: expect.stringMatching(/no current consent/i) });
    signIn({ portal: "company", personaId: "p-interviewer" });
    await expect(download(LINK)).rejects.toBeInstanceOf(DemoRefusal);
  });
});
