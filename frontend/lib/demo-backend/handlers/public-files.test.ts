// @vitest-environment jsdom
// @vitest-environment-options {"url": "http://demo.localhost/"}
// The pages anyone may read, and the files a workspace downloads: the employer
// pages, a logo, a filed document and the GST invoice.
import { Blob as NodeBlob } from "node:buffer";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { handle } from "../backend";
import { blobUrl, findUpload, handleBlob, heldFiles } from "../blobs";
import { installDemoFetch } from "../install";
import { amountInWords, taxes } from "../pdf/invoice";
import { signIn } from "../session";

const ask = (method: string, path: string, body?: BodyInit) =>
  handle(new Request(`http://demo.localhost/api/v1${path}`, { method, body, headers: typeof body === "string" ? { "Content-Type": "application/json" } : {} }));

async function upload(kind: string, name: string, type: string, bytes: string) {
  const link = await (await ask("POST", `/uploads/${kind}`, JSON.stringify({ filename: name, content_type: type, size_bytes: bytes.length }))).json();
  await handleBlob(new Request(blobUrl(findUpload(link.upload_id)!.key), { method: "PUT", body: bytes }));
  return link.upload_id as string;
}

// Node's Response reads only Node's own Blob.
beforeAll(() => vi.stubGlobal("Blob", NodeBlob));

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  signIn({ portal: "company", personaId: "p-owner" });
});

describe("public pages and workspace files", () => {
  it("lists employers, and opens one with its live jobs", async () => {
    const found = await (await ask("GET", "/employers?search=logistics")).json();
    expect(found).toMatchObject({ total: 1, page: 1, page_size: 20, employers: [{ slug: "northwind-example-pvt-ltd" }] });
    const page = await (await ask("GET", "/employers/northwind-example-pvt-ltd")).json();
    expect(page.open_roles.map((role: { apply_path: string }) => role.apply_path)).toContain("/apply/job-backend");
    expect((await ask("GET", "/employers/nobody")).status).toBe(404);
  });

  it("downloads an invoice for a purchase of this company only", async () => {
    const [row] = getState().workspaces.find((item) => item.companyId === "co-northwind")!.purchases;
    const response = await ask("GET", `/billing/purchases/${row.id}/invoice`);
    expect(response.headers.get("Content-Disposition")).toBe(`attachment; filename="${row.invoice}.pdf"`);
    expect((await response.text()).slice(0, 5)).toBe("%PDF-");
    signIn({ portal: "company", personaId: "p-owner-bluefinch" });
    expect((await ask("GET", `/billing/purchases/${row.id}/invoice`)).status).toBe(404);
  });

  it("splits the tax by the buyer's state, in paise", () => {
    const input = { number: "1", at: "", states: { "29": "Karnataka", "36": "Telangana" }, description: "", quantity: 20, subtotal: 9_999, total: 11_799, terms: "" };
    const billTo = { legal_name: "", address: "", gstin: "", state_code: "29" };
    expect(taxes({ ...input, billTo })).toMatchObject({ intra: false, cgst: 0, igst: 179_982, roundOff: 18 });
    expect(taxes({ ...input, billTo: { ...billTo, state_code: "" } })).toMatchObject({ intra: true, own: "", cgst: 89_991, sgst: 89_991, igst: 0, roundOff: 18 });
    expect(amountInWords(141_128)).toBe("Rupees One Lakh Forty One Thousand One Hundred Twenty Eight Only");
  });

  it("gives back the document and the logo that were uploaded", async () => {
    const form = new FormData();
    form.set("document_type", "pan_card");
    form.set("upload_id", await upload("compliance-document", "our-pan.pdf", "application/pdf", "%PDF-pan"));
    vi.spyOn(Request.prototype, "formData").mockResolvedValue(form);
    const multipart = (path: string) => handle(new Request(`http://demo.localhost/api/v1${path}`, { method: "POST", body: "x", headers: { "Content-Type": "multipart/form-data" } }));
    expect((await multipart("/companies/me/compliance-documents")).status).toBe(201);
    const filed = await ask("GET", "/companies/me/compliance-documents/pan_card/download");
    expect(filed.headers.get("Content-Disposition")).toContain("our-pan.pdf");
    expect(await filed.text()).toBe("%PDF-pan");

    form.set("upload_id", await upload("company-logo", "logo.png", "image/png", "png"));
    const { logo_url } = await (await multipart("/companies/me/profile/logo")).json();
    expect(await (await ask("GET", logo_url)).text()).toBe("png");
    expect((await (await ask("GET", "/jobs/public/job-backend")).json()).company_logo_url).toBe(logo_url);
    vi.restoreAllMocks();
  });

  it("holds an uploaded file in this tab only, and forgets it with what it belonged to", async () => {
    const form = new FormData();
    vi.spyOn(Request.prototype, "formData").mockResolvedValue(form);
    const send = (method: string, path: string) => handle(new Request(`http://demo.localhost/api/v1${path}`, { method, body: "x", headers: { "Content-Type": "multipart/form-data" } }));
    const file = async () => {
      form.set("document_type", "pan_card");
      form.set("upload_id", await upload("compliance-document", "real.pdf", "application/pdf", "secret words"));
      expect((await send("POST", "/companies/me/compliance-documents")).status).toBe(201);
    };
    const saved = () => JSON.stringify({ ...window.localStorage });

    await file();
    await file();
    expect(heldFiles()).toBe(2); // the one document: its bytes and its upload record
    expect(saved()).not.toContain("secret words");
    await ask("DELETE", "/companies/me/compliance-documents/pan_card");
    expect(heldFiles()).toBe(0);

    await file();
    await upload("company-logo", "never-filed.png", "image/png", "png");
    resetDemo();
    expect(heldFiles()).toBe(0);

    signIn({ portal: "candidate", personaId: "cand-john" });
    form.set("photo_upload_id", await upload("candidate-photo", "me.png", "image/png", "face"));
    expect((await send("PUT", "/portal/me/photo")).status).toBe(200);
    form.set("resume_upload_id", await upload("resume", "cv.pdf", "application/pdf", "life"));
    expect((await send("PUT", "/portal/me/resume")).status).toBe(200);
    expect(heldFiles()).toBe(2); // the photo; the resume went once it was read
    expect((await ask("DELETE", "/portal/me", JSON.stringify({ confirmation: "DELETE" }))).status).toBe(200);
    expect(heldFiles()).toBe(0);
    vi.restoreAllMocks();
  });

  it("asks for a document again when its file went with the tab", async () => {
    update((draft) => {
      draft.workspaces.find((item) => item.companyId === "co-northwind")!.documents = [{ type: "pan_card", fileName: "real.pdf", size: 9, at: "2026-12-01T00:00:00Z", by: "Asha Sample", key: "uploads/compliance-document/gone" }];
    });
    const slots = await (await ask("GET", "/companies/me/compliance-documents")).json();
    expect(slots.find((slot: { document_type: string }) => slot.document_type === "pan_card").document).toBeNull();
  });

  it("deletes the file cache an earlier version left", () => {
    const remove = vi.fn(async () => true);
    vi.stubGlobal("caches", { delete: remove });
    const plain = window.fetch;
    installDemoFetch();
    expect(remove).toHaveBeenCalledWith("vivekium-demo-files");
    window.fetch = plain;
    vi.stubGlobal("caches", undefined);
  });

  it("answers an unknown address as the product does, and says so on the console", async () => {
    const warned = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const response = await ask("GET", "/nowhere");
    expect([response.status, await response.json()]).toEqual([404, { detail: "Not Found" }]);
    expect(warned).toHaveBeenCalledWith("[demo] no route: GET /nowhere");
    warned.mockRestore();
  });
});
