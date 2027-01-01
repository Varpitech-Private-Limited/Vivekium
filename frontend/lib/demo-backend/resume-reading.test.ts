// @vitest-environment jsdom
// A resume is read in the browser and fills what the product fills.
// fixtures/resume.pdf was printed by Chrome from an invented resume, so its
// letters are font codes, packed, as in the files people really upload.
import { Blob as NodeBlob } from "node:buffer";
import { readFileSync } from "node:fs";
import { deflateSync } from "node:zlib";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { pdfSource } from "@/lib/demo-sim/pdf";
import { getState, resetDemo } from "@/lib/demo-sim/store";
import { handle } from "./backend";
import { blobUrl, findUpload, handleBlob, heldFiles } from "./blobs";
import { documentText, pdfPages } from "./document-text";
import { readResume, suggest } from "./resume-reading";
import { signIn } from "./session";
import { zipOf } from "./zip.fixture";

const bytesOf = (data: Uint8Array | string) => {
  const from = typeof data === "string" ? Buffer.from(data, "latin1") : data;
  return from.buffer.slice(from.byteOffset, from.byteOffset + from.byteLength) as ArrayBuffer;
};
const printed = readFileSync("lib/demo-backend/fixtures/resume.pdf");
const paragraph = (text: string) => `<w:p><w:r><w:t xml:space="preserve">${text}</w:t></w:r></w:p>`;
const word = (...lines: string[]) => zipOf([{ name: "word/document.xml", text: `<?xml version="1.0"?><w:document><w:body>${lines.map(paragraph).join("")}</w:body></w:document>` }]);

beforeAll(() => vi.stubGlobal("Blob", NodeBlob));

describe("the text of a file", () => {
  it("reads a printed PDF with its words whole", async () => {
    const text = (await documentText(bytesOf(printed), "cv.pdf"))!;
    expect(text).toContain("Senior Data Analyst, Lotus Example Retail\n");
    expect(text).toContain("Data analyst with five years of work on pricing & demand.");
  });

  it("reads a PDF whose objects are packed together", async () => {
    const inside = ["<< /Type /Pages /Kids [3 0 R] /Count 1 >>", "<< /Type /Page /Parent 2 0 R /Contents 5 0 R /Resources << /Font << /F1 4 0 R >> >> >>", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"];
    let at = 0;
    const places = inside.map((body, index) => {
      const pair = `${index + 2} ${at}`;
      at += body.length + 1;
      return pair;
    }).join(" ");
    const packed = deflateSync(Buffer.from(`${places}\n${inside.join("\n")}`, "latin1")).toString("latin1");
    const drawn = "BT /F1 11 Tf 50 700 Td (Packed \\(neatly\\)) Tj 0 -14 Td [(Se) 20 (cond) -300 (line)] TJ ET";
    const file = `%PDF-1.5\n6 0 obj\n<< /Type /ObjStm /N 3 /First ${places.length + 1} /Filter /FlateDecode /Length ${packed.length} >>\nstream\n${packed}\nendstream\nendobj\n5 0 obj\n<< /Length ${drawn.length} >>\nstream\n${drawn}\nendstream\nendobj\n%%EOF`;
    expect((await documentText(bytesOf(file), "a.pdf"))!.trim()).toBe("Packed (neatly)\nSecond line");
  });

  it("reads a Word file, its tables, tabs and letters", async () => {
    expect(await documentText(word("R&amp;D &#8211; caf&#xe9;", "Two</w:t><w:tab/><w:t>parts"), "cv.docx")).toBe("R&D \u2013 caf\u00e9\nTwo\tparts\n");
  });

  it("gives a page without text as an empty one", async () => {
    const page = (id: number, more = "") => `${id} 0 obj\n<< /Type /Page /Parent 1 0 R ${more}>>\nendobj\n`;
    const file = `%PDF-1.4\n1 0 obj\n<< /Type /Pages /Kids [2 0 R 3 0 R] /Count 2 >>\nendobj\n${page(2)}${page(3, "/Contents 4 0 R ")}4 0 obj\n<< /Length 26 >>\nstream\nBT 9 0 0 9 5 5 Tm (Hi) Tj ET\nendstream\nendobj\n`;
    expect(await pdfPages(new Uint8Array(bytesOf(file.replace("/Length 26", "/Length 28"))))).toEqual(["", "Hi"]);
  });

  it("ends at the pages or characters it is asked for, and never hangs on a small file", async () => {
    const shared = (drawn: string, count: number) => {
      const packed = deflateSync(Buffer.from(drawn, "latin1")).toString("latin1");
      const kids = Array.from({ length: count }, (_, index) => index + 10);
      return new Uint8Array(bytesOf([
        "%PDF-1.4",
        `1 0 obj\n<< /Type /Pages /Kids [${kids.map((id) => `${id} 0 R`).join(" ")}] /Count ${count} >>\nendobj`,
        `2 0 obj\n<< /Filter /FlateDecode /Length ${packed.length} >>\nstream\n${packed}\nendstream\nendobj`,
        ...kids.map((id) => `${id} 0 obj\n<< /Type /Page /Parent 1 0 R /Contents 2 0 R >>\nendobj`),
      ].join("\n")));
    };
    const short = shared("BT (Twelve chars) Tj ET", 50);
    expect(await pdfPages(short, { pages: 41, chars: 60_000 })).toHaveLength(41);
    expect(await pdfPages(short, { pages: 41, chars: 24 })).toEqual(["Twelve chars", "Twelve chars"]);
    // Three thousand pages draw one stream of eight megabytes, from a file of a few hundred kilobytes.
    const heavy = shared(`BT (First) Tj ET ${"0 0 m ".repeat(1_400_000)}`, 3_000);
    expect(heavy.length).toBeLessThan(400_000);
    const pages = (await pdfPages(heavy))!;
    expect(pages.filter(Boolean)).toEqual(["First", "First"]);
    expect(await pdfPages(shared("(".repeat(100_000) + "a".repeat(400_000), 1))).toEqual([""]);
  }, 20_000);

  it("opens nothing that is damaged or locked", async () => {
    expect(await documentText(bytesOf("life"), "cv.pdf")).toBeNull();
    expect(await documentText(bytesOf("life"), "cv.docx")).toBeNull();
    expect(await documentText(bytesOf(pdfSource(["Hello"]).replace("/Root", "/Encrypt 9 0 R /Root")), "cv.pdf")).toBeNull();
  });
});

describe("what a resume says", () => {
  it("finds the person, the jobs, the studies and the skills", async () => {
    const read = readResume((await documentText(bytesOf(printed), "cv.pdf"))!);
    expect(read).toMatchObject({ name: "Priya Example Raman", email: "priya.raman@example.com", phone: "+919876543210", skills: ["Python", "SQL", "R", "Power BI", "Excel", "dbt"] });
    expect(read.jobs.map(({ title, company, start, end }) => [title, company, start, end])).toEqual([
      ["Senior Data Analyst", "Lotus Example Retail", "2021-03", null],
      ["Data Analyst", "Banyan Example Labs", "2018-06", "2021-02"],
    ]);
    expect(suggest(read)).toMatchObject({
      last_company_name: "Lotus Example Retail", last_designation: "Senior Data Analyst", date_of_joining: "2021-03-01", currently_employed: true,
      education: { graduation: { course: "B.Tech in Computer Science", institute: "Example Institute of Technology", year_of_passing: "2018" }, post_graduation: { course: "MBA", institute: "Sample Business School", year_of_passing: "2020" } },
    });
  });

  it("never reads or suggests pay", () => {
    const read = readResume("Priya Example\nExperience\nAnalyst, Lotus Example\nJan 2020 - Dec 2021\nCurrent CTC: 18 LPA\nWrote reports.");
    expect(read.jobs[0].work).toBe("Wrote reports.");
    expect(Object.keys(suggest(read)).filter((key) => /ctc/.test(key))).toEqual([]);
    expect(suggest(read)).toMatchObject({ total_experience: "1 Years 11 Months", date_of_leaving: "2021-12-01", currently_employed: false });
  });
});

describe("an uploaded resume in the demo", () => {
  const ask = async (method: string, path: string, body?: BodyInit) => {
    const response = await handle(new Request(`http://demo.localhost/api/v1${path}`, { method, body, headers: typeof body === "string" ? { "Content-Type": "application/json" } : {} }));
    return { status: response.status, body: await response.json() };
  };
  async function form(kind: string, field: string, files: [string, ArrayBuffer][]) {
    const sent = new FormData();
    for (const [name, bytes] of files) {
      const link = (await ask("POST", `/uploads/${kind}`, JSON.stringify({ filename: name, content_type: "application/pdf", size_bytes: bytes.byteLength }))).body;
      await handleBlob(new Request(blobUrl(findUpload(link.upload_id)!.key), { method: "PUT", body: bytes }));
      sent.append(field, link.upload_id);
    }
    return { formData: async () => sent } as unknown as { formData: () => Promise<FormData> };
  }
  /** jsdom's FormData is not Node's, so the request is given its fields. */
  const send = async (method: string, path: string, sent: Awaited<ReturnType<typeof form>>) => {
    const request = new Request(`http://demo.localhost/api/v1${path}`, { method, headers: { "Content-Type": "multipart/form-data; boundary=x" }, body: "x" });
    Object.assign(request, sent);
    const response = await handle(request);
    return { status: response.status, body: await response.json() };
  };
  const AUTOFILL = "/portal/me/profile-form/autofill";

  beforeEach(async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    window.localStorage.clear();
    resetDemo();
    await ask("POST", "/auth/demo/session", JSON.stringify({ email: "new.person@example.com", full_name: "New Person", portal: "candidate", mobile: "98765 43210" }));
  });
  afterEach(() => vi.useRealTimers());

  it("is read for a moment, fills what it covers, and leaves the rest to the person", async () => {
    expect((await ask("GET", AUTOFILL)).body.status).toBe("no_resume");
    const stored = await send("PUT", "/portal/me/resume", await form("resume", "resume_upload_id", [["cv.pdf", bytesOf(printed)]]));
    expect(stored.body).toMatchObject({ has_resume: true, filename: "cv.pdf", problem: null });
    expect(heldFiles()).toBe(0);
    expect((await ask("GET", AUTOFILL)).body).toEqual({ status: "pending", answers: {} });
    vi.advanceTimersByTime(3_000);
    const { body } = await ask("GET", AUTOFILL);
    expect(body).toMatchObject({ status: "ready", answers: { last_company_name: "Lotus Example Retail" } });
    expect(body.answers).not.toHaveProperty("expected_ctc");

    const profile = getState().candidates.find((item) => item.profile.email === "new.person@example.com")!.profile;
    expect(profile).toMatchObject({ name: "New Person", headline: "Senior Data Analyst", skills: expect.arrayContaining(["dbt"]) });
    expect(profile.experience[1]).toMatchObject({ company: "Banyan Example Labs", from: "Jun 2018", to: "Feb 2021" });
    expect((await ask("GET", "/portal/me/profile-form")).body).toMatchObject({ complete: false, answers: { declaration_full_name: "New Person" } });
  });

  it("says why a file did not open, and suggests nothing from it", async () => {
    const stored = await send("PUT", "/portal/me/resume", await form("resume", "resume_upload_id", [["cv.docx", bytesOf("life")]]));
    expect(stored.body.problem).toMatch(/^This file could not be read\. It may be damaged or protected by a password\./);
    vi.advanceTimersByTime(3_000);
    expect((await ask("GET", AUTOFILL)).body).toEqual({ status: "ready", answers: {} });
  });

  it("adds a databank person as the resume names them, and refuses only the file that does not open", async () => {
    signIn({ portal: "company", personaId: "p-owner" });
    const files: [string, ArrayBuffer][] = [["priya.pdf", bytesOf(printed)], ["broken.pdf", bytesOf("life")], ["quiet.docx", word("Quiet Example", "Skills", "Python")]];
    const { body } = await send("POST", "/jobs/job-backend/candidates/databank", await form("sourced-resume", "upload_ids", files));
    expect(body).toMatchObject({ received: 3, created: 2, failed: 1 });
    expect(body.results[0]).toMatchObject({ ok: true, identified: true, email: "priya.raman@example.com" });
    expect(body.results[1]).toMatchObject({ ok: false, error: expect.stringContaining("could not be read") });
    expect(body.results[2]).toMatchObject({ ok: true, identified: false });
    expect(getState().candidates.at(-2)!.profile).toMatchObject({ name: "Priya Example Raman", headline: "Senior Data Analyst" });
    const again = await send("POST", "/jobs/job-backend/candidates/databank", await form("sourced-resume", "upload_ids", files.slice(0, 1)));
    expect(again.body.results[0].error).toBe("This candidate is already linked to this job.");
  });
});
