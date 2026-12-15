// @vitest-environment jsdom
//
// What the card owns: which controls it offers, where they post, and that the
// callback banner is shown as text then cleared. Provider rules are the server's.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => {
  class ApiError extends Error {
    status: number;
    detail: unknown;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
      this.detail = null;
    }
  }
  return { ApiError, apiDelete: vi.fn(), apiGet: vi.fn(), apiPost: vi.fn() };
});
vi.mock("@/lib/api", () => api);
const nav = vi.hoisted(() => {
  const replace = vi.fn();
  // Stable, like Next's router: a fresh object per render would re-run effects.
  return { replace, router: { replace }, search: "" };
});
vi.mock("next/navigation", () => ({
  useRouter: () => nav.router,
  useSearchParams: () => new URLSearchParams(nav.search),
}));

import { MailboxConnectCard } from "./mailbox-connect-card";

const mailbox = (o = {}) => ({
  id: "m-1",
  provider: "google",
  email: "hiring@acme.example",
  display_name: null,
  status: "active",
  is_default: true,
  reads_replies: true,
  needs_reconnect: false,
  ...o,
});
const list = (o = {}) => ({ mailboxes: [], available: ["google", "microsoft"], can_manage: true, ...o });

async function typeAddress(value = "hiring@acme.example") {
  const input = await screen.findByLabelText("Hiring email address");
  fireEvent.change(input, { target: { value } });
  await act(async () => {
    fireEvent.blur(input);
  });
}

beforeEach(() => {
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  api.apiDelete.mockReset();
  nav.replace.mockReset();
  nav.search = "";
});
afterEach(() => cleanup());

describe("MailboxConnectCard", () => {
  it("shows one primary button for the detected provider and redirects on connect", async () => {
    api.apiGet.mockResolvedValue(list());
    api.apiPost.mockImplementation(async (path: string) =>
      path === "/mailboxes/detect"
        ? { provider: "google", available: ["google", "microsoft"] }
        : { authorization_url: "https://accounts.example/consent" }
    );
    const location = { href: "" };
    vi.stubGlobal("location", location);
    render(<MailboxConnectCard />);
    await typeAddress();

    expect(screen.queryByRole("button", { name: "Connect Microsoft 365" })).toBeNull();
    await act(async () => {
      fireEvent.click(await screen.findByRole("button", { name: "Connect Google Workspace" }));
    });
    expect(api.apiPost).toHaveBeenCalledWith("/mailboxes/connect", {
      email: "hiring@acme.example",
      provider: "google",
    });
    expect(location.href).toBe("https://accounts.example/consent");
    vi.unstubAllGlobals();
  });

  it("offers both providers when undetected, disabling one not set up", async () => {
    api.apiGet.mockResolvedValue(list({ available: ["microsoft"] }));
    api.apiPost.mockResolvedValue({ provider: null, available: ["microsoft"] });
    render(<MailboxConnectCard />);
    await typeAddress();

    expect(await screen.findByText(/could not tell which one/)).toBeTruthy();
    expect(
      (screen.getByRole("button", { name: "Connect Google Workspace" }) as HTMLButtonElement).disabled
    ).toBe(true);
    expect(screen.getByText("Not set up on this deployment yet")).toBeTruthy();
    expect(
      (screen.getByRole("button", { name: "Connect Microsoft 365" }) as HTMLButtonElement).disabled
    ).toBe(false);
  });

  it("shows the server sentence when detect refuses the address", async () => {
    api.apiGet.mockResolvedValue(list());
    api.apiPost.mockRejectedValue(new api.ApiError(422, "Use an address on your company domain."));
    render(<MailboxConnectCard />);
    await typeAddress("me@gmail.com");
    expect(await screen.findByText("Use an address on your company domain.")).toBeTruthy();
  });

  it("lists a mailbox, and disconnect needs a confirmation before it deletes", async () => {
    api.apiGet.mockResolvedValue(list({ mailboxes: [mailbox()] }));
    api.apiDelete.mockResolvedValue(undefined);
    render(<MailboxConnectCard />);

    expect(await screen.findByText("Connected")).toBeTruthy();
    expect(screen.getByText(/Replies are read/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(api.apiDelete).not.toHaveBeenCalled();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Confirm disconnect" }));
    });
    expect(api.apiDelete).toHaveBeenCalledWith("/mailboxes/m-1");
  });

  it("offers Reconnect when the mailbox needs it", async () => {
    api.apiGet.mockResolvedValue(
      list({ mailboxes: [mailbox({ status: "needs_reauth", needs_reconnect: true, reads_replies: false })] })
    );
    api.apiPost.mockResolvedValue({ authorization_url: "https://accounts.example/x" });
    vi.stubGlobal("location", { href: "" });
    render(<MailboxConnectCard />);

    expect(await screen.findByText("Reconnect needed")).toBeTruthy();
    expect(screen.getByText(/Replies are not read yet/)).toBeTruthy();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Reconnect" }));
    });
    expect(api.apiPost).toHaveBeenCalledWith("/mailboxes/connect", {
      email: "hiring@acme.example",
      provider: "google",
    });
    vi.unstubAllGlobals();
  });

  it("is read-only without can_manage", async () => {
    api.apiGet.mockResolvedValue(list({ can_manage: false, mailboxes: [mailbox()] }));
    render(<MailboxConnectCard />);

    expect(await screen.findByText("Only your company's Super Admin can connect a mailbox.")).toBeTruthy();
    expect(screen.queryByLabelText("Hiring email address")).toBeNull();
    expect(screen.queryByRole("button", { name: "Disconnect" })).toBeNull();
  });

  it("renders the callback error as text and clears the query string", async () => {
    nav.search = "mailbox=error&reason=" + encodeURIComponent("<b>Wrong account</b> was chosen.");
    api.apiGet.mockResolvedValue(list());
    const { container } = render(<MailboxConnectCard />);

    expect(await screen.findByText("<b>Wrong account</b> was chosen.")).toBeTruthy();
    expect(container.querySelector("b")).toBeNull();
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/org/settings/email"));
  });

  it("shows the not-configured state on 503", async () => {
    api.apiGet.mockRejectedValue(new api.ApiError(503, "x"));
    render(<MailboxConnectCard />);
    expect(await screen.findByText("Company email is not set up on this deployment yet.")).toBeTruthy();
  });
});
