// @vitest-environment jsdom
//
// "All jobs" means all of them: the server answers at most 200 at a time.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { handle } from "@/lib/demo-backend/backend";
import { signIn } from "@/lib/demo-backend/session";
import { resetDemo } from "@/lib/demo-sim/store";
import { fetchAllJobs } from "./all-jobs";

const sent = vi.fn<(url: URL, signal?: AbortSignal | null) => Promise<Response>>();
beforeEach(() => {
  sent.mockReset();
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => sent(new URL(url, "http://demo.localhost"), init?.signal));
});
afterEach(() => vi.unstubAllGlobals());

const company = (total: number) => Array.from({ length: total }, (_, n) => ({ id: `job-${n}` }));
/** `GET /jobs` as the server answers it: newest 100 unless asked, 200 at most. */
const serve = (jobs: { id: string }[]) => async (url: URL) => {
  const skip = Number(url.searchParams.get("skip") ?? 0);
  const limit = Number(url.searchParams.get("limit") ?? 100);
  if (limit > 200) return new Response("{}", { status: 422 });
  return Response.json(jobs.slice(skip, skip + limit));
};

describe("fetchAllJobs", () => {
  it.each([0, 99, 101, 200, 450])("reads all %i jobs, in the server's order", async (total) => {
    const jobs = company(total);
    sent.mockImplementation(serve(jobs));
    expect(await fetchAllJobs()).toEqual(jobs);
    expect(sent.mock.calls.every(([url]) => url.searchParams.get("include_archived") === "true")).toBe(true);
  });

  it("names a job once when a new one pushes it onto the next page", async () => {
    const jobs = company(250);
    sent.mockImplementationOnce(serve(jobs)).mockImplementationOnce(serve([{ id: "job-new" }, ...jobs]));
    expect(await fetchAllJobs()).toEqual(jobs);
  });

  it("ends when the server ignores skip", async () => {
    const jobs = company(200);
    sent.mockImplementation(async () => Response.json(jobs));
    expect(await fetchAllJobs()).toEqual(jobs);
    expect(sent).toHaveBeenCalledTimes(2);
  });

  it("asks for no further page once the caller has left", async () => {
    const leaving = new AbortController();
    sent.mockImplementation(async (url, signal) => {
      if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
      leaving.abort();
      return serve(company(450))(url);
    });
    await expect(fetchAllJobs(leaving.signal)).rejects.toThrow("Aborted");
    expect(sent).toHaveBeenCalledTimes(2);
  });

  it("fails rather than answer with some of the jobs", async () => {
    sent.mockImplementationOnce(serve(company(450))).mockResolvedValue(new Response("{}", { status: 503 }));
    await expect(fetchAllJobs()).rejects.toMatchObject({ status: 503 });
  });

  it("reads the demo's jobs in one page", async () => {
    window.localStorage.clear();
    resetDemo();
    signIn({ portal: "company", personaId: "p-owner" });
    sent.mockImplementation((url) => handle(new Request(url)));
    const ids = (await fetchAllJobs()).map((job) => job.id);
    expect(ids).toContain("job-backend");
    expect(ids).toContain("job-talent"); // archived
    expect(sent).toHaveBeenCalledTimes(1);
  });
});
