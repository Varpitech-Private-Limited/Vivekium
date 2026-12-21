// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => {
  class ApiError extends Error {
    status: number;
    detail: unknown;
    constructor(status: number, detail: unknown) {
      super(`API error ${status}`);
      this.status = status;
      this.detail = detail;
    }
  }
  return { ApiError, apiGet: vi.fn(), apiPatch: vi.fn() };
});
vi.mock("@/lib/api", () => api);
// The shell pulls in the auth provider and a Firebase client; the header is all this page uses.
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

import ProviderBookingsPage from "./page";

const row = (id: string, over: Record<string, unknown> = {}) => ({
  id,
  name: "Asha Sample",
  email: "asha@northwind.example",
  company: `Company ${id}`,
  consent: null,
  start_time: "2020-01-01T10:00:00Z",
  end_time: "2020-01-01T10:30:00Z",
  status: "ended",
  meeting_url: null,
  ...over,
});

beforeEach(() => {
  api.apiGet.mockResolvedValue({ items: [row("a")], total: 1 });
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const table = () => within(screen.getByRole("table"));

describe("the Provider bookings page", () => {
  it("asks for Upcoming first, then for the view that was chosen, from the first page", async () => {
    render(<ProviderBookingsPage />);
    await screen.findByRole("table");
    expect(api.apiGet).toHaveBeenLastCalledWith("/provider/bookings?view=upcoming&limit=20&offset=0");
    fireEvent.click(screen.getByRole("button", { name: "Past" }));
    await waitFor(() => expect(api.apiGet).toHaveBeenLastCalledWith("/provider/bookings?view=past&limit=20&offset=0"));
    fireEvent.click(screen.getByRole("button", { name: "Cancelled" }));
    await waitFor(() => expect(api.apiGet).toHaveBeenLastCalledWith("/provider/bookings?view=cancelled&limit=20&offset=0"));
  });

  it("pages by offset", async () => {
    api.apiGet.mockResolvedValue({ items: [row("a")], total: 25 });
    render(<ProviderBookingsPage />);
    await screen.findByRole("table");
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(api.apiGet).toHaveBeenLastCalledWith("/provider/bookings?view=upcoming&limit=20&offset=20"));
  });

  it("records an outcome and shows the booking as the server returned it", async () => {
    api.apiPatch.mockResolvedValue(row("a", { status: "held" }));
    render(<ProviderBookingsPage />);
    await screen.findByRole("table");
    fireEvent.click(table().getByRole("button", { name: /^Mark held/ }));
    await waitFor(() => expect(table().getByText("Held")).toBeTruthy());
    expect(api.apiPatch).toHaveBeenCalledWith("/provider/bookings/a/outcome", { outcome: "held" });
  });

  it("shows the server's sentence when it answers 409, and leaves the status alone", async () => {
    api.apiPatch.mockRejectedValue(new api.ApiError(409, { detail: "This meeting has not started yet." }));
    render(<ProviderBookingsPage />);
    await screen.findByRole("table");
    fireEvent.click(table().getByRole("button", { name: /^Mark no-show/ }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("This meeting has not started yet.");
    expect(table().getByText("Meeting time passed")).toBeTruthy();
  });

  it("shows a failed read as an error with a retry, never as an empty list", async () => {
    api.apiGet.mockRejectedValueOnce(new api.ApiError(500, { detail: "Bookings are unavailable." }));
    render(<ProviderBookingsPage />);
    await screen.findByText("Bookings are unavailable.");
    expect(screen.queryByText("No upcoming bookings.")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await screen.findByRole("table");
  });

  it("shows the empty state", async () => {
    api.apiGet.mockResolvedValue({ items: [], total: 0 });
    render(<ProviderBookingsPage />);
    await screen.findByText("No upcoming bookings.");
  });
});
