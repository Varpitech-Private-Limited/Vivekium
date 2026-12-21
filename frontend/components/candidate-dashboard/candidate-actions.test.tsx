// @vitest-environment jsdom
//
// The matching run belongs to the server; this toolbar only watches it. The
// watch ends with the job it was started for, and one unanswered read is not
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
import { CandidateToolbar } from "./candidate-actions";

const onChanged = vi.fn();
const toolbar = (jobId: string) => (
  <CandidateToolbar jobId={jobId} canUpload={false} canMatch onChanged={onChanged} />
);
const DONE = { state: "SUCCESS", done: true };
const RUNNING = { state: "STARTED", done: false };

async function start() {
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Run AI matching" }));
  });
}
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
  vi.useFakeTimers();
  http.apiGet.mockReset();
  http.apiPost.mockReset().mockResolvedValue({ candidate_count: 2, task_id: "run-1" });
  toastApi.toast.mockReset();
  onChanged.mockReset();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("watching a matching run", () => {
  it("drops the answer for one job that lands under the next", async () => {
    let finish: (value: unknown) => void = () => undefined;
    http.apiGet.mockImplementation(() => new Promise((resolve) => (finish = resolve)));
    const { rerender } = render(toolbar("a"));
    await start();
    rerender(toolbar("b"));

    await act(async () => finish(DONE));
    expect(toastApi.toast).not.toHaveBeenCalled();
    expect(onChanged).not.toHaveBeenCalled();
    expect(screen.queryByText(/Matching is complete/)).toBeNull();
    expect(screen.getByRole("button", { name: "Run AI matching" })).toBeTruthy();
  });

  it("watches nothing when the run is accepted after the job was left", async () => {
    let accept: (value: unknown) => void = () => undefined;
    http.apiPost.mockImplementation(() => new Promise((resolve) => (accept = resolve)));
    const { rerender } = render(toolbar("a"));
    await start();
    rerender(toolbar("b"));

    await act(async () => accept({ candidate_count: 2, task_id: "run-1" }));
    expect(http.apiGet).not.toHaveBeenCalled();
  });

  it("stops asking once the page is left", async () => {
    http.apiGet.mockResolvedValue(RUNNING);
    const { unmount } = render(toolbar("a"));
    await start();
    unmount();
    await pass(60_000);
    expect(http.apiGet).toHaveBeenCalledTimes(1);
  });

  it("backs off after a failed read, says so, and still sees the run finish", async () => {
    http.apiGet.mockRejectedValueOnce(new ApiError(503, null)).mockResolvedValue(DONE);
    render(toolbar("a"));
    await start();
    expect(screen.getAllByText("Status is unavailable right now. Trying again.").length).toBeGreaterThan(0);
    expect(toastApi.toast).not.toHaveBeenCalled();

    await pass(1_600);
    expect(http.apiGet).toHaveBeenCalledTimes(1);
    await pass(2_000);
    expect(http.apiGet).toHaveBeenCalledTimes(2);
    expect(toastApi.toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "AI matching complete" }),
    );
    expect(onChanged).toHaveBeenCalledTimes(1);
  });

  it("stops at a refusal without claiming the run never started", async () => {
    http.apiGet.mockRejectedValue(new ApiError(403, null, "Not allowed"));
    render(toolbar("a"));
    await start();
    await pass(60_000);
    expect(http.apiGet).toHaveBeenCalledTimes(1);
    expect(toastApi.toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "AI matching is not confirmed as complete" }),
    );
  });

  it("still says a run that was refused could not start", async () => {
    http.apiPost.mockRejectedValue(new ApiError(409, null, "Save the skills first"));
    render(toolbar("a"));
    await start();
    expect(toastApi.toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "Could not start matching" }),
    );
  });
});
