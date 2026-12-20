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

describe("EmailCompositionModal standard email", () => {
  it("prepares the server's fixed template and never presents it as AI", async () => {
    api.apiPost.mockImplementation(async (url: string) =>
      url === "/emails/draft"
        ? {
            email_type: "shortlist",
            skipped: [],
            drafts: [
              {
                link_id: "link-1",
                candidate_name: "Asha Rao",
                email_type: "shortlist",
                subject: "Shortlisted: Data Engineer at Acme",
                body: "Hi Asha Rao,\n\nYou have been shortlisted for the next step.",
                generated_by_ai: false,
              },
            ],
          }
        : { queued: 1, skipped: [] }
    );
    renderModal();

    expect(screen.queryByText(/AI/)).toBeNull();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /prepare emails/i }));
    });
    expect(await screen.findByDisplayValue("Shortlisted: Data Engineer at Acme")).toBeTruthy();
    expect(screen.queryByText(/AI service was unavailable/)).toBeNull();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /^Send 1$/ }));
    });
    const body = api.apiPost.mock.calls.find((call) => call[0] === "/emails/send")![1];
    expect(body.messages[0]).toMatchObject({ generated_by_ai: false, edited_by_human: false });
  });
});
