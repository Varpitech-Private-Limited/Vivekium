// @vitest-environment jsdom
//
// The recruiter's Projects tab. Pinned: "No project evidence submitted" is for a
// candidate with ZERO submissions only; a queued or failed submission is shown
// as that, with its note; a failed load is an error, never "none".

import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});

import { ApiError } from "@/lib/api";
import { ProjectEvidencePanel, submissionSummary } from "./project-evidence-panel";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const COUNTS = { submitted: 0, queued: 0, analysing: 0, ready: 0, summary_only: 0, failed: 0 };

function submission(name: string, state: string, detail: string | null = null) {
  return {
    id: name,
    name,
    state,
    status_detail: detail,
    submitted_at: "2026-10-30T10:00:00Z",
    updated_at: "2026-10-30T10:05:00Z",
    processed_at: null,
  };
}

describe("submissionSummary", () => {
  it("says three waiting projects are submitted, not absent", () => {
    expect(submissionSummary({ ...COUNTS, submitted: 3, queued: 3 })).toBe(
      "3 projects submitted; waiting to be read"
    );
  });
  it("counts evidence and failures", () => {
    expect(
      submissionSummary({ ...COUNTS, submitted: 3, ready: 1, summary_only: 1, failed: 1 })
    ).toBe("3 projects submitted; 2 with evidence ready; 1 could not be read");
  });
});

describe("ProjectEvidencePanel", () => {
  it("reserves the empty message for zero submissions", async () => {
    http.apiGet.mockResolvedValue({ projects: [], submissions: [], counts: COUNTS });
    render(<ProjectEvidencePanel candidateId="c1" />);
    expect(await screen.findByText("No project evidence submitted")).toBeTruthy();
  });

  it("shows queued submissions instead of the empty message", async () => {
    http.apiGet.mockResolvedValue({
      projects: [],
      submissions: [submission("OpenFrame Studio", "queued"), submission("Unfold", "queued")],
      counts: { ...COUNTS, submitted: 2, queued: 2 },
    });
    render(<ProjectEvidencePanel candidateId="c1" />);
    expect(await screen.findByText("2 projects submitted; waiting to be read")).toBeTruthy();
    expect(screen.queryByText("No project evidence submitted")).toBeNull();
    expect(screen.getByText("OpenFrame Studio")).toBeTruthy();
  });

  it("shows a failure note", async () => {
    http.apiGet.mockResolvedValue({
      projects: [],
      submissions: [submission("Aegis", "failed", "We could not read the repository.")],
      counts: { ...COUNTS, submitted: 1, failed: 1 },
    });
    render(<ProjectEvidencePanel candidateId="c1" />);
    expect(await screen.findByText(/We could not read the repository\./)).toBeTruthy();
    expect(screen.getByText("1 project submitted; 1 could not be read")).toBeTruthy();
  });

  it("shows findings with their source, the limits, and history apart from the claim", async () => {
    http.apiGet.mockResolvedValue({
      projects: [
        {
          id: "p1", name: "Replay tool", status: "processed", submission_kind: "repository",
          repository_url: "https://github.com/x/replay", candidate_description: "I wrote it alone.",
          ownership_claim: "The candidate added this project as their own work.",
          summary: "Replays events.", own_words: null, domains: [], technologies: ["Kafka"],
          findings: [{ kind: "implementation", statement: "Python source code", names: ["replay"], path: "src/replay.py", location: "line 4" }],
          read_from: "Read from the public repository at commit abcdef1234.",
          coverage: "Most of the files were read. The rest are listed with the reason.",
          files_not_read: [{ path: "logo.png", reason: "Pictures are not read." }], files_read_in_part: [],
          limits: ["Nothing was run."],
          contribution: "The recent public commit history names the candidate and other people.",
          capabilities: ["Event replay"], claim_assessments: [], synthesis: null, evidence_strength: null,
          potential_gaps: ["No automated tests were found in the files that were read."],
          validation_areas: [], processed_at: null,
        },
      ],
      submissions: [submission("p1", "ready")],
      counts: { ...COUNTS, submitted: 1, ready: 1 },
    });
    render(<ProjectEvidencePanel candidateId="c1" />);
    expect(await screen.findByText("Python source code: replay")).toBeTruthy();
    expect(screen.getByText("src/replay.py")).toBeTruthy();
    expect(screen.getByText(/at commit abcdef1234/)).toBeTruthy();
    expect(screen.getByText("logo.png")).toBeTruthy();
    expect(screen.getByText("Nothing was run.")).toBeTruthy();
    expect(screen.getByText(/names the candidate and other people/)).toBeTruthy();
    expect(screen.getByText("The candidate added this project as their own work.")).toBeTruthy();
    expect(screen.getByText("Event replay")).toBeTruthy();
  });

  it("does not claim 'none' when the load fails", async () => {
    http.apiGet.mockRejectedValue(new Error("boom"));
    render(<ProjectEvidencePanel candidateId="c1" />);
    expect(await screen.findByText("Project status could not be loaded")).toBeTruthy();
    expect(screen.queryByText("No project evidence submitted")).toBeNull();
  });
});

describe("the analysis poll", () => {
  afterEach(() => vi.useRealTimers());

  it.each([
    [503, true],
    [404, false],
  ])("after a %i keeps asking: %s", async (status, again) => {
    vi.useFakeTimers();
    http.apiGet
      .mockResolvedValueOnce({
        projects: [],
        submissions: [submission("Unfold", "queued")],
        counts: { ...COUNTS, submitted: 1, queued: 1 },
      })
      .mockRejectedValue(new ApiError(status, null));
    render(<ProjectEvidencePanel candidateId="c1" />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(http.apiGet).toHaveBeenCalledTimes(2);
    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(http.apiGet).toHaveBeenCalledTimes(2);
    await act(() => vi.advanceTimersByTimeAsync(120_000));
    expect(http.apiGet.mock.calls.length > 2).toBe(again);
  });
});
