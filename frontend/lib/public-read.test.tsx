import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const request = vi.hoisted(() => ({ headers: new Headers(), cookies: new Set<string>() }));
vi.mock("next/headers", () => ({ headers: async () => request.headers, cookies: async () => request.cookies }));
const notFound = vi.hoisted(() => vi.fn(() => { throw new Error("404"); }));
vi.mock("next/navigation", () => ({ notFound }));
vi.mock("@/app/(public)/employers/[slug]/employer-profile", () => ({ EmployerProfile: () => null }));

import EmployerPage, { generateMetadata as employerMetadata } from "@/app/(public)/employers/[slug]/page";
import { forgetPublicReads } from "@/lib/public-read";
import ApplyLayout, { generateMetadata as jobMetadata } from "@/app/apply/[job_uuid]/layout";

const fetched = vi.fn();
const answer = (status: number, body: unknown) => fetched.mockImplementation(async () => Response.json(body, { status }));
const job = { params: Promise.resolve({ job_uuid: "j 1" }) };
const employer = { params: Promise.resolve({ slug: "acme-foods" }) };
const layout = () => ApplyLayout({ ...job, children: "the page" });
const LIVE = "app.vivekium.com";

beforeEach(() => {
  forgetPublicReads();
  vi.stubGlobal("fetch", fetched);
  vi.stubEnv("BACKEND_INTERNAL_URL", "");
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  request.headers = new Headers({ "x-viewer-host": LIVE });
  request.cookies = new Set();
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
  fetched.mockReset();
  notFound.mockClear();
});

describe("a shared link names what it opens", () => {
  it("shows the job and the company in the title and the card, and no other field", async () => {
    answer(200, { title: "Data Engineer", company_name: "Acme Foods", pay_max_inr: 2400000, jd_markdown: "Secret sauce" });
    const shown = await jobMetadata(job);
    expect(shown.title).toEqual({ absolute: "Data Engineer at Acme Foods" });
    expect(shown.openGraph).toMatchObject({ title: "Data Engineer at Acme Foods", url: "https://app.vivekium.com/apply/j%201" });
    expect(shown.description).toBe("Read the job description and apply: Data Engineer at Acme Foods.");
    expect(shown.robots).toEqual({ index: true, follow: true });
    expect(JSON.stringify(shown)).not.toMatch(/2400000|sauce/);
    expect(fetched.mock.calls[0][0]).toBe("https://app.vivekium.com/api/v1/jobs/public/j%201");
    expect(await layout()).toBe("the page");
  });

  it("writes an employer's name as the company does", async () => {
    answer(200, { name: "ACME Foods Pvt Ltd" });
    const shown = await employerMetadata(employer);
    expect(shown.title).toEqual({ absolute: "ACME Foods Pvt Ltd" });
    expect(shown.openGraph).toMatchObject({ title: "ACME Foods Pvt Ltd", url: "/employers/acme-foods" });
  });
});

describe("a link that opens nothing", () => {
  it("answers 404 for an unknown job, a mistyped address and an unknown employer", async () => {
    answer(404, { detail: "Job not found" });
    await expect(layout()).rejects.toThrow("404");
    expect(await jobMetadata(job)).toEqual({ title: "This job is not available" });
    expect(await employerMetadata(employer)).toEqual({ title: "Employer page not found" });
    await expect(EmployerPage(employer)).rejects.toThrow("404");
    forgetPublicReads();
    answer(422, { detail: [{ type: "uuid_parsing" }] });
    await expect(layout()).rejects.toThrow("404");
  });

  it("leaves a signed-in candidate's job to the page, which can still open it", async () => {
    answer(404, { detail: "This job posting has expired" });
    request.cookies = new Set(["__Host-pr_session"]);
    expect(await layout()).toBe("the page");
    expect(await jobMetadata(job)).toEqual({ title: "Apply" });
  });

  it("drops the name of a job closed since, a minute later at most", async () => {
    vi.useFakeTimers();
    answer(200, { title: "Data Engineer", company_name: null });
    await jobMetadata(job);
    await layout();
    expect(fetched).toHaveBeenCalledTimes(1);
    answer(404, { detail: "This job posting has expired" });
    vi.setSystemTime(Date.now() + 60_001);
    expect(await jobMetadata(job)).toEqual({ title: "This job is not available" });
    await expect(layout()).rejects.toThrow("404");
    expect(fetched).toHaveBeenCalledTimes(2);
  });
});

describe("an API that cannot be read never breaks the page", () => {
  const usual = async () => {
    expect((await jobMetadata(job)).title).toBe("Apply");
    expect((await employerMetadata(employer)).title).toEqual({ absolute: "Acme Foods" });
    expect(await layout()).toBe("the page");
    await expect(EmployerPage(employer)).resolves.toBeTruthy();
  };

  it("keeps the ordinary title on a failure, a refusal and somebody else's error page", async () => {
    answer(500, {});
    await usual();
    answer(429, { detail: "Too many requests" });
    await usual();
    fetched.mockRejectedValue(new Error("no route"));
    await usual();
    fetched.mockImplementation(async () => new Response("<html>", { status: 404 }));
    await usual();
    expect(console.warn).toHaveBeenCalled();
  });

  it("waits less than a second", async () => {
    vi.useFakeTimers();
    fetched.mockReturnValue(new Promise(() => undefined));
    const shown = jobMetadata(job);
    await vi.advanceTimersByTimeAsync(800);
    expect((await shown).title).toBe("Apply");
  });

  it("asks nobody on the demo host, and never the live API from a laptop", async () => {
    vi.stubEnv("BACKEND_INTERNAL_URL", "http://backend:8000/");
    request.headers = new Headers({ "x-viewer-host": "demo.vivekium.com" });
    await usual();
    vi.stubEnv("BACKEND_INTERNAL_URL", "");
    request.headers = new Headers({ host: "localhost:3000" });
    await usual();
    expect(fetched).not.toHaveBeenCalled();

    vi.stubEnv("BACKEND_INTERNAL_URL", "http://backend:8000/");
    answer(200, { title: "Data Engineer", company_name: null });
    expect((await jobMetadata(job)).title).toEqual({ absolute: "Data Engineer" });
    expect(fetched.mock.calls[0][0]).toBe("http://backend:8000/api/v1/jobs/public/j%201");
  });
});
