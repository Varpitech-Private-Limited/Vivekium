// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BookingsView, type BookingsViewProps } from "./bookings-view";
import { canMarkOutcome, formatIstRange, safeMeetingUrl, type Booking } from "./booking";

afterEach(cleanup);

const NOW = Date.parse("2026-12-21T12:00:00Z");

const booking = (over: Partial<Booking> = {}): Booking => ({
  id: "b1",
  name: "Asha Sample",
  email: "asha@northwind.example",
  company: "Northwind",
  consent: true,
  start_time: "2026-12-21T10:00:00Z",
  end_time: "2026-12-21T10:30:00Z",
  status: "ended",
  meeting_url: "https://meet.example.com/a",
  ...over,
});

function show(items: Booking[], over: Partial<BookingsViewProps> = {}) {
  const props: BookingsViewProps = {
    view: "past",
    onView: vi.fn(),
    page: 0,
    onPage: vi.fn(),
    data: { items, total: items.length },
    loading: false,
    error: null,
    onRetry: vi.fn(),
    actionError: null,
    markingId: null,
    onMark: vi.fn(),
    now: NOW,
    ...over,
  };
  render(<BookingsView {...props} />);
  return props;
}

describe("time", () => {
  it("is India time with the IST label, whatever the viewer's zone", () => {
    expect(formatIstRange("2026-12-21T10:00:00Z", "2026-12-21T10:30:00Z")).toBe("21 Dec 2026, 3:30 pm to 4:00 pm IST");
    // 19:00 UTC is already the next morning in India.
    expect(formatIstRange("2026-12-21T19:00:00Z", "2026-12-21T19:30:00Z")).toBe("22 Dec 2026, 12:30 am to 1:00 am IST");
  });

  it("names the end date when the meeting crosses midnight in India", () => {
    expect(formatIstRange("2026-12-21T18:00:00Z", "2026-12-21T19:00:00Z")).toBe("21 Dec 2026, 11:30 pm to 22 Dec 2026, 12:30 am IST");
  });
});

describe("meeting link", () => {
  it("accepts https only", () => {
    expect(safeMeetingUrl("https://meet.example.com/a")).toBe("https://meet.example.com/a");
    for (const bad of ["http://meet.example.com/a", "javascript:alert(1)", "data:text/html,x", "not a url", "", null]) {
      expect(safeMeetingUrl(bad)).toBeNull();
    }
  });

  it("opens in a new tab without an opener, and an unsafe address is not shown at all", () => {
    show([booking(), booking({ id: "b2", meeting_url: "javascript:alert(1)" })]);
    const table = within(screen.getByRole("table"));
    const link = table.getByRole("link");
    expect(link.getAttribute("href")).toBe("https://meet.example.com/a");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
    expect(table.getByText("No link")).toBeTruthy();
    expect(document.body.innerHTML).not.toContain("javascript:");
  });
});

describe("the list", () => {
  it("has the columns, one row per booking, and the status as words", () => {
    show([booking()]);
    const table = within(screen.getByRole("table"));
    expect(table.getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual([
      "Company", "Contact", "Date and time", "Status", "Meeting link", "Actions",
    ]);
    const row = within(table.getAllByRole("row")[1]);
    expect(row.getByText("Northwind")).toBeTruthy();
    expect(row.getByText("Asha Sample")).toBeTruthy();
    expect(row.getByText("asha@northwind.example")).toBeTruthy();
    expect(row.getByText("21 Dec 2026, 3:30 pm to 4:00 pm IST")).toBeTruthy();
    expect(row.getByText("Consent given")).toBeTruthy();
    // The scheduled end passing is not the same as the meeting being held.
    expect(row.getByText("Meeting time passed")).toBeTruthy();
    expect(row.queryByText("Held")).toBeNull();
  });

  it("keeps every field on the stacked record used on a narrow screen", () => {
    show([booking()]);
    const card = within(screen.getByRole("list", { name: "Bookings" }));
    for (const text of ["Northwind", "Asha Sample", "asha@northwind.example", "21 Dec 2026, 3:30 pm to 4:00 pm IST", "Meeting time passed", "Consent given"]) {
      expect(card.getByText(text)).toBeTruthy();
    }
    expect(card.getByRole("link")).toBeTruthy();
    expect(card.getByRole("button", { name: /Mark held/ })).toBeTruthy();
  });

  it("says what is missing instead of leaving a blank, for every nullable field", () => {
    show([booking({ name: null, email: null, company: null, consent: null, meeting_url: null })]);
    const row = within(within(screen.getByRole("table")).getAllByRole("row")[1]);
    expect(row.getAllByText("Not provided")).toHaveLength(3);
    expect(row.getByText("Consent not answered")).toBeTruthy();
    expect(row.getByText("No link")).toBeTruthy();
  });

  it("tells a refused consent from an unanswered one", () => {
    show([booking({ consent: false })]);
    expect(screen.getAllByText("Consent not given").length).toBeGreaterThan(0);
  });

  it("shows the empty state, the loading state and the error with a retry", () => {
    show([], { view: "cancelled" });
    expect(screen.getByText("No cancelled bookings.")).toBeTruthy();
    cleanup();
    show([], { loading: true });
    expect(screen.getByRole("status", { name: "Loading bookings" })).toBeTruthy();
    cleanup();
    const props = show([], { error: "The server is down." });
    expect(screen.getByText("The server is down.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(props.onRetry).toHaveBeenCalled();
  });
});

describe("filters and pages", () => {
  it("marks the current view and asks for another", () => {
    const props = show([booking()]);
    expect(screen.getByRole("button", { name: "Past" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Cancelled" }));
    expect(props.onView).toHaveBeenCalledWith("cancelled");
  });

  it("moves between pages and stops at both ends", () => {
    const props = show([booking()], { page: 1, data: { items: [booking()], total: 21 } });
    expect(screen.getByText("Showing 21 to 21 of 21")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Next" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(props.onPage).toHaveBeenCalledWith(0);
  });
});

describe("outcome buttons", () => {
  const buttons = () => screen.queryAllByRole("button", { name: /^Mark (held|no-show)/ });

  it("appear once the meeting has started", () => {
    expect(canMarkOutcome(booking(), NOW)).toBe(true);
    show([booking({ status: "booked" })]);
    // One pair in the table and one on the stacked record.
    expect(buttons()).toHaveLength(4);
  });

  it("do not appear before the start, or for a cancelled booking", () => {
    show([
      booking({ id: "future", start_time: "2026-12-22T10:00:00Z", end_time: "2026-12-22T10:30:00Z", status: "booked" }),
      booking({ id: "gone", status: "cancelled" }),
    ]);
    expect(buttons()).toHaveLength(0);
    expect(screen.getAllByText("None yet").length).toBeGreaterThan(0);
  });

  it("send the chosen outcome, and let either answer be corrected to the other", () => {
    const props = show([booking({ status: "held" })]);
    const table = within(screen.getByRole("table"));
    expect((table.getByRole("button", { name: /^Mark held/ }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(table.getByRole("button", { name: /^Mark no-show/ }));
    expect(props.onMark).toHaveBeenCalledWith(expect.objectContaining({ id: "b1" }), "no_show");
  });

  it("are held back for the row being saved", () => {
    show([booking()], { markingId: "b1" });
    for (const button of buttons()) expect((button as HTMLButtonElement).disabled).toBe(true);
  });

  it("show the server's sentence as an alert", () => {
    show([booking()], { actionError: "This meeting has not started yet." });
    expect(screen.getByRole("alert").textContent).toContain("This meeting has not started yet.");
  });
});
