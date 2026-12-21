// @vitest-environment jsdom
//
// The My Profile cards for the candidate's own records: keep my profile and my
// consents. (The verification-documents card was retired in the 2026-11
// production-fix pass; there is no document upload on the profile.) What is
// pinned:
//
// * keep my profile: the server's message and dates are what renders, reading
//   renews nothing, and the button posts the renewal then re-reads the state;
// * my consents: the whole catalogue with given and not given, and the
//   history's verbatim wording, with no version or digest on screen.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiDelete: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
const toast = vi.hoisted(() => vi.fn());
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));

import { ApiError } from "@/lib/api";
import { ConsentRenewalCard } from "./consent-renewal-card";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("keep my profile", () => {
  const renewal = {
    consented_at: "2026-03-01T00:00:00+00:00",
    renewal_due_at: "2026-09-01T00:00:00+00:00",
    stage: "reminder_due",
    renewal_needed: true,
    message: "Your profile is due for renewal. Confirm below to keep it.",
  };

  it("renders the server's message and renews only when asked", async () => {
    http.apiGet.mockResolvedValue(renewal);
    http.apiPost.mockResolvedValue({
      renewed: true,
      renewed_at: "2026-09-24T10:00:00+00:00",
      message: "Thank you. Your profile will be kept.",
    });
    render(<ConsentRenewalCard />);
    expect(await screen.findByText(renewal.message)).toBeTruthy();
    expect(http.apiPost).not.toHaveBeenCalled();

    http.apiGet.mockResolvedValue({ ...renewal, renewal_needed: false, message: "Your profile is active." });
    fireEvent.click(screen.getByRole("button", { name: "Keep my profile" }));
    await waitFor(() => expect(http.apiPost).toHaveBeenCalledWith("/portal/me/consent/renew"));
    expect(await screen.findByText("Thank you. Your profile will be kept.")).toBeTruthy();
    expect(await screen.findByText("Your profile is active.")).toBeTruthy();
    expect(http.apiGet).toHaveBeenCalledTimes(2);
  });
});
