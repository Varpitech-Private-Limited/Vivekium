// @vitest-environment jsdom
//
// The background verification card (owner 2026-12-21): hidden for a fresher,
// and the mailbox is called the HR Email.

import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPut: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));

import { BackgroundVerificationCard } from "./background-verification-card";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const EMPTY = { inquiries: [], shareable_tenants: [], can_add: true };

describe("background verification", () => {
  it("renders nothing for a fresher", async () => {
    http.apiGet.mockResolvedValue({ ...EMPTY, can_add: false, background: "fresher" });
    const { container } = render(<BackgroundVerificationCard />);
    await waitFor(() => expect(http.apiGet).toHaveBeenCalledWith("/portal/me/bgv"));
    await waitFor(() => expect(container.textContent).toBe(""));
  });

  it("asks an experienced candidate for the HR Email, never a departmental email", async () => {
    http.apiGet.mockResolvedValue({ ...EMPTY, background: "experienced" });
    const { container } = render(<BackgroundVerificationCard />);
    expect(await screen.findByLabelText("HR Email")).toBeTruthy();
    expect(container.textContent?.toLowerCase()).not.toContain("departmental");
  });
});
