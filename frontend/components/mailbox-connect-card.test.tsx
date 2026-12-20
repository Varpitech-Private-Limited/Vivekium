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
  reads_replies: true,
  needs_reconnect: false,
  ...o,
});
const list = (o = {}) => ({ mailboxes: [], available: ["google", "microsoft"], ...o });

beforeEach(() => {
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  api.apiDelete.mockReset();
  nav.replace.mockReset();
  nav.search = "";
});
afterEach(() => cleanup());

describe("MailboxConnectCard", () => {
  it("asks for no address: the person picks a provider and is sent to sign in as themselves", async () => {
    api.apiGet.mockResolvedValue(list());
    api.apiPost.mockResolvedValue({ authorization_url: "https://accounts.example/consent" });
    const location = { href: "" };
    vi.stubGlobal("location", location);
    render(<MailboxConnectCard />);

    await screen.findByRole("button", { name: /Connect Google/ });
    expect(screen.queryByRole("textbox")).toBeNull();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Connect Microsoft/ }));
    });
    expect(api.apiPost).toHaveBeenCalledWith("/mailboxes/connect", { provider: "microsoft" });
    expect(location.href).toBe("https://accounts.example/consent");
    vi.unstubAllGlobals();
  });

  it("disables a provider this deployment cannot connect", async () => {
    api.apiGet.mockResolvedValue(list({ available: ["microsoft"] }));
    render(<MailboxConnectCard />);
    const google = (await screen.findByRole("button", { name: /Connect Google/ })) as HTMLButtonElement;
    expect(google.disabled).toBe(true);
    expect(screen.getByText("Not set up on this deployment yet")).toBeTruthy();
    expect((screen.getByRole("button", { name: /Connect Microsoft/ }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("shows the server sentence when connect is refused", async () => {
    api.apiGet.mockResolvedValue(list());
    api.apiPost.mockRejectedValue(new api.ApiError(422, "Choose Google or Microsoft."));
    render(<MailboxConnectCard />);
    const google = await screen.findByRole("button", { name: /Connect Google/ });
    await act(async () => {
      fireEvent.click(google);
    });
    expect(await screen.findByText("Choose Google or Microsoft.")).toBeTruthy();
  });

  it("shows your mailbox, and disconnect needs a confirmation before it deletes", async () => {
    api.apiGet.mockResolvedValue(list({ mailboxes: [mailbox()] }));
    api.apiDelete.mockResolvedValue(undefined);
    render(<MailboxConnectCard />);

    expect(await screen.findByText("Connected")).toBeTruthy();
    expect(screen.getByText(/Replies are read/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Connect Google/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(api.apiDelete).not.toHaveBeenCalled();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Confirm disconnect" }));
    });
    expect(api.apiDelete).toHaveBeenCalledWith("/mailboxes/m-1");
  });

  it("reconnects through the same provider, with no address", async () => {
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
    expect(api.apiPost).toHaveBeenCalledWith("/mailboxes/connect", { provider: "google" });
    vi.unstubAllGlobals();
  });

  it("never limits connecting to an administrator", async () => {
    api.apiGet.mockResolvedValue(list());
    render(<MailboxConnectCard />);
    await screen.findByRole("button", { name: /Connect Google/ });
    expect(screen.queryByText(/Super Admin/)).toBeNull();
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
    expect(await screen.findByText("Mailbox connections are not set up on this deployment yet.")).toBeTruthy();
  });
});
