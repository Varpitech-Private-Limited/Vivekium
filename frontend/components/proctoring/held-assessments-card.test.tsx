// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const apiGet = vi.fn();
const apiPost = vi.fn();
vi.mock("@/lib/api", () => ({
  apiGet: (...args: unknown[]) => apiGet(...args),
  apiPost: (...args: unknown[]) => apiPost(...args),
}));

import { HeldAssessmentsCard } from "./held-assessments-card";

describe("HeldAssessmentsCard", () => {
  it("sends the recruiter's choice and reloads", async () => {
    apiGet
      .mockResolvedValueOnce([{ link_id: "l-1", candidate_name: "Priya", held_since: "" }])
      .mockResolvedValue([]);
    apiPost.mockResolvedValue({});
    render(<HeldAssessmentsCard jobId="j-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Stop the assessment of Priya" }));
    await waitFor(() =>
      expect(apiPost).toHaveBeenCalledWith("/api/v2/proctoring/links/l-1/decision", {
        decision: "stop",
      })
    );
    await waitFor(() => expect(screen.queryByText(/Priya/)).toBeNull());
  });
});
