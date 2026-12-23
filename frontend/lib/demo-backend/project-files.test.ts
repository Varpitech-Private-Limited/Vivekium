// @vitest-environment jsdom
// The demo reads a file as the product does: the same files, read by the
// backend's own readers, are in project-reading.golden.json
// (scripts/gen-demo-project-tables.py).
import { describe, expect, it } from "vitest";
import { readFile, readingOrder } from "./project-files";
import { buildRecord, buildUnits } from "./project-record";
import { zipOf } from "./zip.fixture";
import golden from "./project-reading.golden.json";

const bytes = (text: string) => new Uint8Array(Buffer.from(text, "base64"));

describe("the demo's project readers", () => {
  it.each(golden.read.map((row) => [row.path, row] as const))("reads %s as the product does", async (path, expected) => {
    const read = await readFile(path, bytes((golden.files as Record<string, string>)[path]));
    expect({
      path: read.path,
      label: read.label,
      supported: read.supported,
      limitation: read.limitation,
      technologies: read.technologies,
      findings: read.findings.map((item) => [item.kind, item.statement, item.location, item.names, item.excerpt]),
    }).toEqual(expected);
  });

  it("makes the product's record of them", async () => {
    const files = await Promise.all(golden.read.map(({ path }) => readFile(path, bytes((golden.files as Record<string, string>)[path]))));
    const { units, screenedOut } = buildUnits(files);
    expect(units).toEqual(golden.units);
    expect(screenedOut).toBe(golden.screened_out);
    const { reading, gaps } = buildRecord(files, units);
    expect(reading).toMatchObject({
      own_words: golden.own_words,
      domains: golden.domains,
      technologies: golden.technologies,
      coverage: golden.coverage.sentence,
      files_not_read: golden.coverage.not_read,
      files_read_in_part: golden.coverage.read_in_part,
    });
    expect(gaps).toEqual(golden.potential_gaps);
  });

  it("reads files in the product's order", () => {
    expect(Object.keys(golden.files).sort(readingOrder)).toEqual(golden.read.map((row) => row.path));
  });

  it("says when a long file was not read to its end", async () => {
    const read = await readFile("a.py", new TextEncoder().encode("x = 1\n".repeat(20_000)));
    expect(read.limitation).toBe("This long file was read from the beginning, not to the end.");
  });

  it("records a damaged file and one that is not what its name says", async () => {
    const text = new TextEncoder().encode("not an office file");
    expect(await readFile("a.docx", text)).toMatchObject({ supported: false, limitation: "The archive could not be read as a ZIP file." });
    expect(await readFile("a.ipynb", text)).toMatchObject({ supported: false, limitation: "The file could not be read. It may be damaged or protected." });
    expect(await readFile("a.pdf", text)).toMatchObject({ supported: false, limitation: "The file could not be read. It may be damaged or protected." });
  });

  it("reads a PDF page by page, to the product's page limit, and says when it is only pictures", async () => {
    const pdf = (pages: string[]) => {
      const kids = pages.map((_, index) => `${10 + index * 2} 0 R`).join(" ");
      const body = pages.map((text, index) =>
        `${10 + index * 2} 0 obj\n<< /Type /Page /Parent 2 0 R /Contents ${11 + index * 2} 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n` +
        `${11 + index * 2} 0 obj\n<< /Length ${text.length} >>\nstream\n${text}\nendstream\nendobj\n`);
      return new TextEncoder().encode(`%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [${kids}] >>\nendobj\n5 0 obj\n<< /Type /Font /Subtype /Type1 >>\nendobj\n${body.join("")}`);
    };
    const page = (text: string) => `BT /F1 12 Tf 72 720 Td (${text}) Tj 0 -20 Td (The body.) Tj ET`;
    const short = await readFile("study.pdf", pdf([page("Method"), page("Result")]));
    expect(short).toMatchObject({ supported: true, label: "PDF", limitation: null });
    expect(short.findings.map(({ statement, location, names, excerpt }) => [statement, location, names, excerpt])).toEqual([
      ["Document page", "page 1", ["Method"], "The body."],
      ["Document page", "page 2", ["Result"], "The body."],
    ]);
    expect((await readFile("long.pdf", pdf(Array.from({ length: 41 }, () => page("Method"))))).limitation).toContain("Only the first 40 pages were read.");
    expect((await readFile("scan.pdf", pdf(["q Q"]))).limitation).toBe("No text was found in this file. A scanned or picture-only document cannot be read.");
  });

  it("does not open an office file that declares its own entities, or unpacks past the limit", async () => {
    const docx = (text: string) => readFile("a.docx", new Uint8Array(zipOf([{ name: "word/document.xml", text }])));
    expect((await docx('<!DOCTYPE d [<!ENTITY a "aaaa">]><d>&a;</d>')).limitation).toBe("This file declares its own XML entities, so it was not opened.");
    expect((await docx(" ".repeat(25 * 1024 * 1024))).limitation).toBe("This office file unpacks to more than the size limit, so it was not read.");
  });
});
