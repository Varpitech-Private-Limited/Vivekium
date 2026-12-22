// @vitest-environment jsdom
// The demo host's V-HINT downloads are real PDFs: a valid file with a correct
// cross-reference table, several pages, every section of the screen in its
// order, page numbers, the document title, and no em dash.
import { beforeEach, describe, expect, it } from "vitest";
import { SHORT_NOTE } from "@/components/vhint/types";
import { resetDemo, update } from "@/lib/demo-sim/store";
import { demoVHintReport } from "../handlers/vhint";
import { DemoReply, match } from "../router";
import { signIn } from "../session";
import "../handlers/vhint";
import "../handlers/vhint-pdf";
import { analysisPdf } from "./vhint";

const LINK = "app-meena-data";

async function download(path: string): Promise<{ reply: DemoReply; text: string }> {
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
const strings = (text: string) =>
  [...text.matchAll(/\((.*?)\) Tj/g)].map((found) => found[1].replace(/\\([()\\])/g, "$1"));
const drawn = (text: string) => strings(text).join(" ");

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

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  update((draft) => {
    draft.session.company = "p-owner";
  });
  signIn({ portal: "company", personaId: "p-owner" });
});

describe("V-HINT PDFs on the demo host", () => {
  it("builds the full report with every section in the screen's order", async () => {
    const { reply, text } = await download(`/api/v2/vhint/links/${LINK}/pdf`);
    expect(reply.headers["Content-Type"]).toBe("application/pdf");
    expect(reply.headers["Content-Disposition"]).toMatch(/^attachment; filename="v-hint-analysis-[A-Za-z0-9_-]+\.pdf"$/);
    const pages = expectValidPdf(text);
    expect(pages).toBeGreaterThan(4);
    expect(text).toMatch(/\/Title \(V-HINT Analysis, [^)]+\) \/Author \(Vivekium\)/);
    const words = drawn(text);
    const headings = [
      "Overall analysis",
      "Job-based requirements",
      "Functional alignment",
      "Business match",
      "Performance outcomes",
      "Facts for the decision",
      "Hiring manager's decision",
      "Join and Stay",
      "Background verification",
    ];
    // Each heading is drawn as a string of its own. The kite's caption names
    // the parameters first, so each section is the last such string.
    const lines = strings(text);
    const positions = headings.map((heading) => lines.lastIndexOf(heading));
    expect(positions.every((position) => position >= 0)).toBe(true);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
    for (let page = 1; page <= pages; page += 1) expect(words).toContain(`Page ${page} of ${pages}`);
    expect(words).toContain("Confidential. Prepared for this job only.");
    expect(words).not.toMatch(/\d\s*%|\bscore\b/i);
  });

  it("says so under each text recorded as short, and nothing on other or older analyses", () => {
    const report = demoVHintReport(LINK)!;
    const notes = (short_sections?: string[]) => {
      const bytes = analysisPdf({ ...report, short_sections }, null, { tenantName: "Acme", generatedAt: new Date() });
      const text = new TextDecoder("latin1").decode(bytes);
      expectValidPdf(text);
      return strings(text).filter((line) => line === SHORT_NOTE).length;
    };
    const listed = [
      "overall_summary",
      "parameters.B.summary",
      `parameters.A.sub.${report.parameters.A.sub![0].key}`,
      `parameters.D.outcomes.${report.parameters.D.outcomes![0].id}`,
      "join_paragraph",
      "stay_paragraph",
    ];
    for (const location of listed) expect(notes([location]), location).toBe(1);
    expect(notes(listed)).toBe(listed.length);
    expect(notes([])).toBe(0);
    expect(notes()).toBe(0);
  });

  it("builds the questions and answers with each remark", async () => {
    const { reply, text } = await download(`/api/v2/vhint/links/${LINK}/qa-pdf`);
    expect(reply.headers["Content-Disposition"]).toMatch(/filename="v-hint-qa-[A-Za-z0-9_-]+\.pdf"/);
    const pages = expectValidPdf(text);
    expect(pages).toBeGreaterThan(4);
    const words = drawn(text);
    for (const heading of ["Job-based requirements", "Functional alignment", "Business match", "Performance outcomes"]) {
      expect(words).toContain(heading);
    }
    const remarks = (words.match(/V-HINT remark:/g) ?? []).length;
    expect(remarks).toBeGreaterThanOrEqual(32);
    // The remark's text follows its label after a space, not glued to it.
    expect((text.match(/\(V-HINT remark:\) Tj ET\nBT [^\n]*?\( \S/g) ?? []).length).toBe(remarks);
  });
});
