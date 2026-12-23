// @vitest-environment jsdom
//
// The checklist is the server's, asked again on every visit and every run. The
// matching run belongs to the server too; this panel only watches it. The watch ends with the job it was started for, and one unanswered read is not
// the end of the run.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const toastApi = vi.hoisted(() => ({ toast: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toastApi }));

import { ApiError } from "@/lib/api";
import type { EvaluationReadiness, ReadinessItem } from "@/lib/types";
import { AiMatchingPanel } from "./ai-matching";

const onChanged = vi.fn();
const panel = (jobId: string, props: Partial<React.ComponentProps<typeof AiMatchingPanel>> = {}) => (
  <AiMatchingPanel jobId={jobId} canRun onChanged={onChanged} {...props} />
);

const item = (over: Partial<ReadinessItem>): ReadinessItem => ({
  key: "company_facts", label: "Company facts", complete: true, detail: null, owner: null,
  owner_role: null, href: null, completed_by: null, on_behalf_of: null, ...over,
});
function readiness(items: Partial<ReadinessItem>[] = [{}], over: Partial<EvaluationReadiness> = {}): EvaluationReadiness {
  const built = items.map(item);
  const ready = built.every((one) => one.complete);
  return {
    ready, checked_at: "2026-12-23T04:30:00Z",
    groups: [{ key: "company", label: "Company", complete: ready, items: built }],
    cycle: null, inputs_changed: false, changed: [], waiting: null, ...over,
  };
}
const MISSING = item({
  key: "company_leadership", label: "Company leadership input", complete: false,
  detail: "Not submitted yet. A draft does not count.", owner: "Gita Rao", owner_role: "Company leader",
  href: "/org/leadership",
});

/** What the checklist route and the run's status route answer. */
let checklist: () => Promise<unknown>;
const status = vi.fn();
const checks = () => http.apiGet.mock.calls.filter(([path]) => String(path).endsWith("/evaluation-readiness")).length;
const DONE = { state: "SUCCESS", done: true };
const RUNNING = { state: "STARTED", done: false };

async function open(element: React.ReactElement) {
  const view = render(element);
  await act(async () => undefined);
  return view;
}
async function start() {
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Run AI matching" }));
  });
}
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
  vi.useFakeTimers();
  checklist = async () => readiness();
  status.mockReset();
  http.apiGet.mockReset().mockImplementation((path: string) =>
    path.endsWith("/evaluation-readiness") ? checklist() : status(),
  );
  http.apiPost.mockReset().mockResolvedValue({ candidate_count: 2, task_id: "run-1" });
  toastApi.toast.mockReset();
  onChanged.mockReset();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("what AI Matching needs", () => {
  it("names what is missing, who owes it and where, and says why Run is not available", async () => {
    checklist = async () => readiness([{}, MISSING]);
    await open(panel("a"));
    const run = screen.getByRole("button", { name: "Run AI matching" }) as HTMLButtonElement;
    expect(run.disabled).toBe(true);
    const reason = document.getElementById(run.getAttribute("aria-describedby") ?? "");
    expect(reason?.textContent).toContain("AI Matching cannot start yet. One input is missing.");
    expect(reason?.textContent).toContain("Last checked at");
    expect(screen.getByText("With: Gita Rao, Company leader.")).toBeTruthy();
    const link = screen.getByRole("link", { name: "Complete: Company leadership input" });
    expect(link.getAttribute("href")).toBe("/org/leadership");
  });

  it("does not offer Run before the first check has answered", async () => {
    checklist = () => new Promise(() => {});
    await open(panel("a"));
    expect((screen.getByRole("button", { name: "Run AI matching" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("checks again when asked and when an input on the page was saved", async () => {
    checklist = async () => readiness([MISSING]);
    const { rerender } = await open(panel("a"));
    checklist = async () => readiness();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    });
    expect(screen.getByText(/Everything AI Matching needs is complete/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Run AI matching" }) as HTMLButtonElement).disabled).toBe(false);
    await act(async () => rerender(panel("a", { reloadKey: 1 })));
    expect(checks()).toBe(3);
  });

  it("shows the checklist the server refused with, and no failed run", async () => {
    http.apiPost.mockRejectedValue(
      new ApiError(409, { detail: "Still needed: Company leadership input.", readiness: readiness([MISSING]) }, "Still needed: Company leadership input."),
    );
    await open(panel("a"));
    await start();
    expect(screen.getByText("Still needed: Company leadership input.")).toBeTruthy();
    expect(screen.getByText(/One input is missing/)).toBeTruthy();
    expect(toastApi.toast).not.toHaveBeenCalled();
  });

  it("says who completed an input on whose behalf", async () => {
    checklist = async () => readiness([{ completed_by: "Asha Rao", on_behalf_of: "Head of Data" }]);
    await open(panel("a"));
    expect(screen.getByText("Completed by Asha Rao on behalf of: Head of Data.")).toBeTruthy();
  });

  it("names what changed after the cycle, and starts a new one only when asked", async () => {
    const cycle = { version: 1, created_at: "2026-12-20T04:30:00Z" };
    checklist = async () => readiness([{}], { cycle, inputs_changed: true, changed: ["Skills", "Leadership input"] });
    status.mockResolvedValue(DONE);
    await open(panel("a"));
    expect(screen.getByText(/Evaluation cycle 1, frozen on/)).toBeTruthy();
    expect(screen.getByText("Changed since the last evaluation cycle: Skills and Leadership input.")).toBeTruthy();
    await start();
    expect(http.apiPost).toHaveBeenLastCalledWith("/matching/jobs/a/run", undefined);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Start a new cycle" }));
    });
    expect(http.apiPost).toHaveBeenLastCalledWith("/matching/jobs/a/run", { new_cycle: true });
  });

  it("says when an invited candidate waits for a run", async () => {
    checklist = async () => readiness([{}], { waiting: "1 invited candidate is waiting for AI Matching." });
    await open(panel("a"));
    expect(screen.getByText("1 invited candidate is waiting for AI Matching.")).toBeTruthy();
  });

  it("shows the checklist without a Run button to a person who may not run it", async () => {
    checklist = async () => readiness([MISSING]);
    await open(panel("a", { canRun: false }));
    expect(screen.queryByRole("button", { name: "Run AI matching" })).toBeNull();
    expect(screen.getByRole("list", { name: "What AI Matching needs" })).toBeTruthy();
  });

  it("says when the checklist did not load, and tries again", async () => {
    checklist = async () => {
      throw new ApiError(503, null, "Service unavailable");
    };
    await open(panel("a"));
    expect(screen.getByText("The AI Matching checklist did not load")).toBeTruthy();
    checklist = async () => readiness();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    });
    expect(screen.getByText(/Everything AI Matching needs is complete/)).toBeTruthy();
  });
});

describe("watching a matching run", () => {
  it("drops the answer for one job that lands under the next", async () => {
    let finish: (value: unknown) => void = () => undefined;
    status.mockImplementation(() => new Promise((resolve) => (finish = resolve)));
    const { rerender } = await open(panel("a"));
    await start();
    await act(async () => rerender(panel("b")));

    await act(async () => finish(DONE));
    expect(toastApi.toast).not.toHaveBeenCalled();
    expect(onChanged).not.toHaveBeenCalled();
    expect(screen.queryByText(/Matching is complete/)).toBeNull();
    expect(screen.getByRole("button", { name: "Run AI matching" })).toBeTruthy();
  });

  it("watches nothing when the run is accepted after the job was left", async () => {
    let accept: (value: unknown) => void = () => undefined;
    http.apiPost.mockImplementation(() => new Promise((resolve) => (accept = resolve)));
    const { rerender } = await open(panel("a"));
    await start();
    await act(async () => rerender(panel("b")));

    await act(async () => accept({ candidate_count: 2, task_id: "run-1" }));
    expect(status).not.toHaveBeenCalled();
  });

  it("stops asking once the page is left", async () => {
    status.mockResolvedValue(RUNNING);
    const { unmount } = await open(panel("a"));
    await start();
    unmount();
    await pass(60_000);
    expect(status).toHaveBeenCalledTimes(1);
  });

  it("backs off after a failed read, says so, and still sees the run finish", async () => {
    status.mockRejectedValueOnce(new ApiError(503, null)).mockResolvedValue(DONE);
    await open(panel("a"));
    await start();
    expect(screen.getAllByText("Status is unavailable right now. Trying again.").length).toBeGreaterThan(0);
    expect(toastApi.toast).not.toHaveBeenCalled();

    await pass(1_600);
    expect(status).toHaveBeenCalledTimes(1);
    await pass(2_000);
    expect(status).toHaveBeenCalledTimes(2);
    expect(toastApi.toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "AI matching complete" }),
    );
    expect(onChanged).toHaveBeenCalledTimes(1);
  });

  it("stops at a refusal without claiming the run never started", async () => {
    status.mockRejectedValue(new ApiError(403, null, "Not allowed"));
    await open(panel("a"));
    await start();
    await pass(60_000);
    expect(status).toHaveBeenCalledTimes(1);
    expect(toastApi.toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "AI matching is not confirmed as complete" }),
    );
  });

  it("still says a run that was refused could not start", async () => {
    http.apiPost.mockRejectedValue(new ApiError(409, null, "Save the skills first"));
    await open(panel("a"));
    await start();
    expect(toastApi.toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "Could not start matching" }),
    );
  });
});
