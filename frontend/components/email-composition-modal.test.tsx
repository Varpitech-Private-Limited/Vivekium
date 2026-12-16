// @vitest-environment jsdom
//
// The composer has no sender to choose (W-44, W-45, 2026-12-16): recruiting
// mail leaves only through the company's connected mailbox, and a company
// without one is refused by the server, whose message the recruiter sees.

import * as React from "react";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { RankedCandidate } from "@/lib/types";

const api = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => api);
const toast = vi.fn();
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));

import { EmailCompositionModal } from "./email-composition-modal";

const CANDIDATES = [
  { link_id: "link-1", full_name: "Asha Rao" },
] as unknown as RankedCandidate[];

function renderModal() {
  return render(
    <EmailCompositionModal
      open
      onOpenChange={() => undefined}
      candidates={CANDIDATES}
      jobTitle="Data Engineer"
      companyName="Acme"
    />
  );
}

/** Write the email by hand, so the send needs no drafting round trip. */
async function sendManually() {
  fireEvent.click(screen.getByRole("button", { name: /write it myself/i }));
  fireEvent.change(screen.getByLabelText(/Subject/), {
    target: { value: "Next steps" },
  });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: /^Send 1$/ }));
  });
  await waitFor(() =>
    expect(api.apiPost).toHaveBeenCalledWith("/emails/send", expect.anything())
  );
  return api.apiPost.mock.calls.find((call) => call[0] === "/emails/send")![1];
}

beforeEach(() => {
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  api.apiPost.mockResolvedValue({ queued: 1, skipped: [] });
  toast.mockReset();
});
afterEach(() => cleanup());

describe("EmailCompositionModal sender", () => {
  it("posts no sender and never asks for a senders list", async () => {
    renderModal();

    expect(screen.getByText(/connected mailbox/)).toBeTruthy();
    const body = await sendManually();
    expect(api.apiGet).not.toHaveBeenCalled();
    expect("sender_id" in body).toBe(false);
  });

  it("shows the server's refusal when no mailbox is connected", async () => {
    api.apiPost.mockRejectedValue(
      new Error("Connect your company mailbox in Settings before sending.")
    );
    renderModal();

    await sendManually();
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith(
        expect.objectContaining({
          title: "Send failed",
          description: "Connect your company mailbox in Settings before sending.",
        })
      )
    );
  });
});
