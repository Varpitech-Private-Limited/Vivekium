// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { apiPost } = vi.hoisted(() => ({ apiPost: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiPost }));
const permissions = vi.hoisted(() => ({ granted: new Set<string>() }));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({
    can: (capability: string) => permissions.granted.has(capability),
    loading: false,
    capabilities: [...permissions.granted],
  }),
}));

import { VHintFeedback } from "./feedback";
import type { VHintReport } from "./types";

const parameter = (label: string) => ({ label, grade: "High", emphasis: "Moderate", summary: "", probes: [] });
const report = {
  parameters: {
    A: parameter("Job-based requirements"),
    B: parameter("Functional alignment"),
    C: parameter("Business match"),
    D: parameter("Performance outcomes"),
  },
  join_stay: null,
} as unknown as VHintReport;

afterEach(() => {
  cleanup();
  apiPost.mockReset();
  permissions.granted = new Set();
});

describe("VHintFeedback", () => {
  it("is not offered without the capability", () => {
    render(<VHintFeedback linkId="l1" report={report} />);
    expect(screen.queryByText("Was this analysis accurate?")).toBeNull();
  });

  it("sends a verdict in words with the chosen part and note, and shows the server's sentence", async () => {
    permissions.granted = new Set(["give_ai_feedback"]);
    apiPost.mockResolvedValue({ message: "Thank you. Your feedback was sent to the Vivekium team." });
    render(<VHintFeedback linkId="l1" report={report} />);
    const send = screen.getByRole("button", { name: "Send feedback" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Partly accurate" }));
    fireEvent.change(screen.getByLabelText("Which part"), { target: { value: "B" } });
    fireEvent.change(screen.getByLabelText(/What was right or wrong/), {
      target: { value: " Missed the Kafka work. " },
    });
    fireEvent.click(send);
    await waitFor(() =>
      expect(apiPost).toHaveBeenCalledWith("/api/v2/vhint/links/l1/feedback", {
        verdict: "Partly accurate",
        section: "B",
        note: "Missed the Kafka work.",
      })
    );
    expect((await screen.findByRole("status")).textContent).toContain("Thank you");
    expect(screen.queryByText(/\d/)).toBeNull();
  });

  it("shows the server's refusal as written", async () => {
    permissions.granted = new Set(["give_ai_feedback"]);
    apiPost.mockRejectedValue(new Error("The V-HINT Analysis is not ready yet."));
    render(<VHintFeedback linkId="l1" report={report} />);
    fireEvent.click(screen.getByRole("button", { name: "Accurate" }));
    fireEvent.click(screen.getByRole("button", { name: "Send feedback" }));
    expect((await screen.findByRole("alert")).textContent).toBe("The V-HINT Analysis is not ready yet.");
  });
});
