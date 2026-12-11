// @vitest-environment jsdom
//
// Uploads straight to storage (rebuild phase 3, task 3.7): the file is
// declared, PUT on the signed link with the signed headers, and its id is
// returned only once the arrival checks passed. A refused file rejects with
// the server's own sentence.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  ...http,
}));

import { uploadDirect } from "./direct-upload";

const sent: { method: string; url: string; headers: Record<string, string>; body: unknown }[] = [];

class FakeXhr {
  status = 200;
  upload: { onprogress: ((e: unknown) => void) | null } = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onabort: (() => void) | null = null;
  private call = { method: "", url: "", headers: {} as Record<string, string>, body: null as unknown };
  open(method: string, url: string) {
    this.call.method = method;
    this.call.url = url;
  }
  setRequestHeader(name: string, value: string) {
    this.call.headers[name] = value;
  }
  send(body: unknown) {
    this.call.body = body;
    sent.push(this.call);
    queueMicrotask(() => this.onload?.());
  }
}

beforeEach(() => {
  sent.length = 0;
  vi.stubGlobal("XMLHttpRequest", FakeXhr);
  http.apiPost.mockResolvedValue({
    upload_id: "u-1",
    url: "https://storage.test/incoming/u-1?sig",
    headers: { "x-amz-server-side-encryption": "aws:kms" },
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

const file = new File(["%PDF-1.4"], "cv.pdf", { type: "application/pdf" });

describe("uploadDirect", () => {
  it("declares, PUTs with the signed headers, and returns the id once checked", async () => {
    http.apiGet
      .mockResolvedValueOnce({ state: "pending", message: null })
      .mockResolvedValueOnce({ state: "ready", message: null });
    vi.useFakeTimers({ toFake: ["setTimeout"] });
    const pending = uploadDirect("resume", file);
    await vi.runAllTimersAsync();
    await expect(pending).resolves.toBe("u-1");
    vi.useRealTimers();

    expect(http.apiPost).toHaveBeenCalledWith("/uploads/resume", {
      filename: "cv.pdf",
      content_type: "application/pdf",
      size_bytes: file.size,
    });
    expect(sent).toHaveLength(1);
    expect(sent[0].method).toBe("PUT");
    expect(sent[0].url).toBe("https://storage.test/incoming/u-1?sig");
    expect(sent[0].headers).toEqual({
      "x-amz-server-side-encryption": "aws:kms",
      "Content-Type": "application/pdf",
    });
    expect(http.apiGet).toHaveBeenCalledWith("/uploads/u-1");
  });

  it("rejects with the server's sentence when the arrival checks refuse the file", async () => {
    http.apiGet.mockResolvedValue({ state: "rejected", message: "The selected file is not a valid PDF." });
    await expect(uploadDirect("resume", file)).rejects.toThrow("The selected file is not a valid PDF.");
  });
});
