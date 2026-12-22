// @vitest-environment jsdom
// The demo's projects: a link and a ZIP are added, read in stages and seen by
// the hiring team; a failed one is retried; a private link is told what to do.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getState, resetDemo } from "@/lib/demo-sim/store";
import { createUpload, handleBlob, blobUrl } from "./blobs";
import { hiringEvidence, NOT_PUBLIC, projectsOf, zipNames } from "./project-reading";
import { DemoRefusal, DemoReply, match, type Method } from "./router";
import { signIn } from "./session";
import "./handlers/candidate";

interface Shown {
  id: string;
  name: string;
  status: string;
  status_detail: string | null;
  can_retry: boolean;
  understood: { findings: { path: string }[]; files_not_read: { path: string }[]; summary: string | null } | null;
}

async function call(method: Method, path: string, form?: FormData): Promise<{ status: number; body: never }> {
  const found = match(method, path)!;
  try {
    const result = await found.handler({ method, path, params: found.params, query: new URLSearchParams(), body: undefined, form: form ?? null });
    return result instanceof DemoReply ? { status: result.status, body: result.body as never } : { status: 200, body: result as never };
  } catch (error) {
    if (error instanceof DemoRefusal) return { status: error.status, body: { detail: error.detail } as never };
    throw error;
  }
}

const list = async () => ((await call("GET", "/portal/me/projects")).body as { projects: Shown[] }).projects;
const later = (ms: number) => vi.setSystemTime(Date.now() + ms);

/** A ZIP of empty files: local headers, the directory, the end record. */
function zip(names: string[]): Uint8Array<ArrayBuffer> {
  const local: number[] = [];
  const directory: number[] = [];
  const word = (value: number, size: number) => Array.from({ length: size }, (_, i) => (value >> (8 * i)) & 255);
  for (const name of names) {
    const text = [...new TextEncoder().encode(name)];
    const at = local.length;
    local.push(...word(0x04034b50, 4), ...Array(22).fill(0), ...word(text.length, 2), 0, 0, ...text);
    directory.push(...word(0x02014b50, 4), ...Array(24).fill(0), ...word(text.length, 2), ...Array(12).fill(0), ...word(at, 4), ...text);
  }
  const end = [...word(0x06054b50, 4), 0, 0, 0, 0, ...word(names.length, 2), ...word(names.length, 2), ...word(directory.length, 4), ...word(local.length, 4), 0, 0];
  return new Uint8Array([...local, ...directory, ...end]);
}

function form(fields: Record<string, string>): FormData {
  const data = new FormData();
  Object.entries({ name: "Work", description: "What I did.", ...fields }).forEach(([key, value]) => data.append(key, value));
  return data;
}

async function upload(bytes: Uint8Array<ArrayBuffer>): Promise<string> {
  const kept = createUpload("project-file", "work.zip", "application/zip", bytes.length);
  // jsdom's Blob has no arrayBuffer, so the bytes are given as storage gives them.
  await handleBlob({ url: blobUrl(kept.key), method: "PUT", blob: async () => ({ arrayBuffer: async () => bytes.buffer }) } as unknown as Request);
  return kept.id;
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  window.localStorage.clear();
  resetDemo();
  signIn({ portal: "candidate", personaId: "cand-john" });
});
afterEach(() => vi.useRealTimers());

describe("projects in the demo", () => {
  it("reads a link in stages and shows the hiring team what was found", async () => {
    expect((await call("POST", "/portal/me/projects", form({ repository_url: "https://github.com/you/orders" }))).status).toBe(201);
    const mine = async () => (await list()).at(-1)!;
    const seen: string[] = [(await mine()).status];
    for (const wait of [3_000, 4_000, 3_000, 5_000]) {
      later(wait);
      seen.push((await mine()).status);
    }
    expect(seen).toEqual(["submitted", "processing", "processing", "partially_processed", "processed"]);
    expect((await mine()).understood!.findings.length).toBeGreaterThan(3);
    const john = getState().candidates.find((item) => item.id === "cand-john")!;
    const evidence = hiringEvidence(projectsOf(john));
    expect(evidence.projects.map((item) => item.name)).toContain("Work");
    expect(evidence.counts.submitted).toBe(evidence.submissions.length);
  });

  it("reads the file names a ZIP really holds, and lists what it did not read", async () => {
    const id = await upload(zip(["model/cash.xlsx", "photo.png", "node_modules/a/index.js", "notes.md"]));
    await call("POST", "/portal/me/projects", form({ file_upload_ids: id }));
    later(20_000);
    const { understood } = (await list()).at(-1)!;
    expect(understood!.findings.map((item) => item.path)).toEqual(["model/cash.xlsx", "notes.md"]);
    expect(understood!.files_not_read.map((item) => item.path)).toEqual(["photo.png"]);
  });

  it("refuses a file that is not a ZIP after trying to read it", async () => {
    expect(zipNames(new Uint8Array(40).buffer)).toBeNull();
    const id = await upload(new Uint8Array(40));
    await call("POST", "/portal/me/projects", form({ file_upload_ids: id }));
    later(20_000);
    expect((await list()).at(-1)).toMatchObject({ status: "failed_extraction", can_retry: false, understood: null });
  });

  it("tells the owner of a private repository to upload a ZIP", async () => {
    await call("POST", "/portal/me/projects", form({ repository_url: "https://github.com/you/private-work" }));
    later(20_000);
    expect((await list()).at(-1)).toMatchObject({ status: "failed_extraction", status_detail: NOT_PUBLIC });
  });

  it("reads a failed project when it is retried, and lets any project be removed", async () => {
    const failed = (await list()).find((item) => item.status.startsWith("failed"))!;
    expect(failed.can_retry).toBe(true);
    expect((await call("POST", `/portal/me/projects/${failed.id}/reprocess`)).status).toBe(202);
    later(20_000);
    expect((await list()).find((item) => item.id === failed.id)).toMatchObject({ status: "processed", can_retry: false });
    expect((await call("DELETE", `/portal/me/projects/${failed.id}`)).status).toBe(204);
    expect((await list()).some((item) => item.id === failed.id)).toBe(false);
  });

  it("refuses a link that is not a GitHub repository", async () => {
    expect((await call("POST", "/portal/me/projects", form({ repository_url: "https://example.com/a/b" }))).status).toBe(422);
  });
});
