// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Job, JobValidityState } from "@/lib/types";

import { PostingWindowBanner, PostingWindowChip } from "./posting-window";

afterEach(cleanup);

function job(state: JobValidityState, sentence: string | null): Job {
  return {
    id: "job-1",
    title: "Backend Engineer",
    ratified_at: "2026-12-10T10:00:00Z",
    posting_start_date: "2026-12-10T10:00:00Z",
    posting_end_date: "2027-01-09T10:00:00Z",
    posting_status: state === "closed" ? "closed" : state === "over" ? "expired" : "active",
    validity_state: state,
    validity_sentence: sentence,
  } as Job;
}

const actions = () => ({
  onHold: vi.fn(),
  onRemoveHold: vi.fn(),
  onClose: vi.fn(),
  onRemoveClose: vi.fn(),
  onActivate: vi.fn(),
});

const buttons = () => screen.queryAllByRole("button").map((button) => button.textContent);

describe("the job's 30 days", () => {
  it.each([
    ["active", ["Put on hold", "Close, requirement met"]],
    ["on_hold", ["Remove hold", "Close, requirement met"]],
    ["closed", ["Remove close"]],
    ["over", ["Activate as new job"]],
  ] as [JobValidityState, string[]][])("offers only what %s allows", (state, offered) => {
    render(<PostingWindowBanner job={job(state, "12 days left for this job")} {...actions()} />);
    expect(buttons()).toEqual(offered);
  });

  it("shows the server's days-left line verbatim and never offers an extension", () => {
    render(<PostingWindowBanner job={job("active", "12 days left for this job")} {...actions()} />);
    expect(screen.getByText("12 days left for this job")).toBeTruthy();
    expect(screen.queryByText(/Renew|Extend/)).toBeNull();
  });

  it("offers nothing to somebody without the capability", () => {
    render(<PostingWindowBanner job={job("active", "12 days left for this job")} />);
    expect(buttons()).toEqual([]);
  });

  it("puts the days-left line on the job list chip", () => {
    render(<PostingWindowChip job={job("on_hold", "3 days left for this job")} />);
    expect(screen.getByText("On hold")).toBeTruthy();
    expect(screen.getByText(/3 days left for this job/)).toBeTruthy();
  });

  it("shows nothing for a draft", () => {
    const { container } = render(
      <PostingWindowBanner job={{ ...job("draft", null), ratified_at: null }} {...actions()} />
    );
    expect(container.textContent).toBe("");
  });
});
