// @vitest-environment jsdom
// An uploaded resume is followed while the AI reads it, then the asking stops.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { api, apiFetch, uploadDirect, toast } = vi.hoisted(() => ({
  api: vi.fn(),
  apiFetch: vi.fn(),
  uploadDirect: vi.fn(),
  toast: vi.fn(),
}));
vi.mock("@/lib/api", () => ({ api, apiFetch }));
vi.mock("@/lib/direct-upload", () => ({ uploadDirect }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));

import { DatabankUpload, READING_POLL_MS } from "./databank-upload";

const line = (kind: string, text: string, sequence: number, terminal = false) => ({
  operation_id: "op1", task: "resume_intake", kind, sequence, text, detail: "", source: "event", terminal,
});
const activity = (state: string, current: ReturnType<typeof line>) => ({
  operation_id: "op1", task: "resume_intake", label: "Reading this resume", state,
  line: current, log: [current], dropped_after_terminal: 0,
});
const READING = "Sorting this resume into skills, experience, education and employment history.";
const READ = "This resume has been read and saved. Indexing it and checking it against the job follow next.";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  vi.useRealTimers();
});

describe("DatabankUpload", () => {
  it("shows each uploaded resume being read, and stops asking once it has been", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    uploadDirect.mockResolvedValue("u1");
    apiFetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        received: 1, created: 1, failed: 0,
        results: [{ filename: "resume", ok: true, profile_id: "p1" }],
      }),
    });
    api.mockResolvedValue({
      readings: [{ profile_id: "p1", activity: activity("running", line("FIELDS_EXTRACTED", READING, 3)) }],
    });

    const { container } = render(<DatabankUpload jobId="j1" />);
    const input = container.querySelector("input[type=file]") as HTMLInputElement;
    const file = new File(["x"], "asha.pdf", { type: "application/pdf" });
    await act(async () => {
      fireEvent.change(input, { target: { files: [file] } });
    });

    expect(await screen.findByText("asha.pdf")).toBeTruthy();
    expect(screen.getByText("Waiting to be read.")).toBeTruthy();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(READING_POLL_MS + 500);
    });
    expect(api).toHaveBeenCalledWith("/jobs/j1/candidates/databank/reading?profile_id=p1");
    expect((await screen.findAllByText(READING)).length).toBeGreaterThan(0);

    api.mockResolvedValue({
      readings: [{ profile_id: "p1", activity: activity("done", line("TASK_COMPLETED", READ, 6, true)) }],
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(READING_POLL_MS + 1000);
    });
    expect((await screen.findAllByText(READ)).length).toBeGreaterThan(0);

    const asked = api.mock.calls.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(READING_POLL_MS * 3);
    });
    expect(api.mock.calls.length).toBe(asked);
  });
});
