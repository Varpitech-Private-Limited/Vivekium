// @vitest-environment jsdom
import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { apiGet, apiPost } = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async (importOriginal) => ({ ...(await importOriginal<object>()), apiGet, apiPost }));

import { HEARD_WRONGLY, REVIEW_DONE, VoiceReview, type VoiceReviewOut } from "./voice-review";
import { RESUME_ACTION, ResumeCode } from "./resume-code";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const BASE = "/api/v2/assessments/conversations/conv-1/voice-review";

function review(overrides: Partial<VoiceReviewOut> = {}): VoiceReviewOut {
  return {
    state: "open",
    lines: [
      { line: 4, text: "I led the migration.", state: null, can_recheck: true },
      { line: 7, text: "We cut the cost.", state: "rechecked", can_recheck: false },
    ],
    closes_at: new Date(Date.now() + 600_000).toISOString(),
    server_now: new Date().toISOString(),
    deleted_message: null,
    ...overrides,
  };
}

describe("the review of spoken answers", () => {
  it("shows the text read only and offers Heard wrongly once per line", async () => {
    apiGet.mockResolvedValue(review());
    apiPost.mockResolvedValue(review({ state: "closing" }));
    render(<VoiceReview conversationId="conv-1" />);
    await screen.findByText("I led the migration.");
    expect(screen.queryAllByRole("textbox")).toHaveLength(0);
    expect(screen.getAllByRole("button", { name: HEARD_WRONGLY })).toHaveLength(1);
    expect(screen.getByText("Changed into text again")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: HEARD_WRONGLY }));
    await waitFor(() => expect(apiPost).toHaveBeenCalledWith(`${BASE}/lines/4`));
    await screen.findByText("Deleting your voice");
  });

  it("closes the review when the candidate has checked the text", async () => {
    apiGet.mockResolvedValue(review());
    apiPost.mockResolvedValue(review({ state: "closing" }));
    render(<VoiceReview conversationId="conv-1" />);
    fireEvent.click(await screen.findByRole("button", { name: REVIEW_DONE }));
    await waitFor(() => expect(apiPost).toHaveBeenCalledWith(`${BASE}/done`));
  });

  it("says the voice is deleted only once the server says so", async () => {
    apiGet.mockResolvedValue(review({ state: "closing" }));
    const { unmount } = render(<VoiceReview conversationId="conv-1" />);
    await screen.findByText("Deleting your voice");
    expect(screen.queryByText("Your voice has been deleted")).toBeNull();
    unmount();
    apiGet.mockResolvedValue(review({ state: "deleted", deleted_message: "Your voice has been deleted" }));
    render(<VoiceReview conversationId="conv-1" />);
    expect((await screen.findByTestId("voice-deleted")).textContent).toBe("Your voice has been deleted");
  });

  it("shows nothing when no answer was spoken", async () => {
    apiGet.mockResolvedValue(review({ state: "none", lines: [] }));
    const { container } = render(<VoiceReview conversationId="conv-1" />);
    await waitFor(() => expect(apiGet).toHaveBeenCalled());
    expect(container.textContent).toBe("");
  });
});

describe("coming back after a lost connection", () => {
  it("sends a new code once, then carries on with the right one", async () => {
    apiPost.mockResolvedValue({});
    const onResumed = vi.fn();
    render(<ResumeCode conversationId="conv-1" onResumed={onResumed} />);
    await waitFor(() => expect(apiPost).toHaveBeenCalledWith("/api/v2/assessments/conversations/conv-1/resume-code"));
    fireEvent.change(screen.getByLabelText("Code from your email"), { target: { value: "12a3456" } });
    fireEvent.click(screen.getByRole("button", { name: RESUME_ACTION }));
    await waitFor(() =>
      expect(apiPost).toHaveBeenCalledWith("/api/v2/assessments/conversations/conv-1/resume-code/verify", { code: "123456" })
    );
    expect(onResumed).toHaveBeenCalled();
    expect(apiPost.mock.calls.filter(([path]) => path.endsWith("/resume-code"))).toHaveLength(1);
  });
});
