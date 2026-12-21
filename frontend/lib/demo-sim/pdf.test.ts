import { describe, expect, it } from "vitest";

import { findCandidate } from "./actions";
import { dataCopyLines, pdfSource, textPdf } from "./pdf";
import { JOHN, createSeed } from "./seed";

describe("the copy of your data PDF", () => {
  const state = createSeed();
  const john = findCandidate(state, JOHN)!;

  it("is a whole PDF 1.4 file that names the candidate", () => {
    const pdf = pdfSource(dataCopyLines(state, john));
    expect(pdf.startsWith("%PDF-1.4")).toBe(true);
    expect(pdf.endsWith("%%EOF")).toBe(true);
    expect(pdf).toContain(john.profile.name);
    expect(textPdf(["x"]).type).toBe("application/pdf");
  });

  it("points every cross-reference entry at its object", () => {
    const pdf = pdfSource(Array.from({ length: 120 }, (_, i) => `Line ${i} (with \\ and parentheses) and \u20b9 rupees`));
    const start = Number(pdf.match(/startxref\n(\d+)/)![1]);
    expect(pdf.slice(start).startsWith("xref")).toBe(true);
    const offsets = [...pdf.slice(start).matchAll(/^(\d{10}) 00000 n $/gm)].map((m) => Number(m[1]));
    expect(offsets).toHaveLength(3 + 3 * 2); // catalog, pages, font, then three pages of two objects
    offsets.forEach((at, i) => expect(pdf.slice(at).startsWith(`${i + 1} 0 obj`)).toBe(true));
    expect(pdf).toContain("\\(with \\\\ and parentheses\\) and Rs  rupees");
    expect(/^[\x00-\x7f]*$/.test(pdf)).toBe(true);
  });
});
