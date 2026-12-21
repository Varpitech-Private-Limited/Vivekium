// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BookingSlotCalendar, type BookingSlotCalendarProps } from "./booking-slot-calendar";
import { addDays, istDay, istTime, weekStartOf } from "./ist-days";

afterEach(cleanup);

const TUE_9 = "2026-12-22T09:00:00.000+05:30";
const TUE_10 = "2026-12-22T10:00:00.000+05:30";
const WED_9 = "2026-12-23T09:00:00.000+05:30";

function show(props: Partial<BookingSlotCalendarProps> = {}) {
  const onBook = vi.fn();
  const onWeekChange = vi.fn();
  render(
    <BookingSlotCalendar
      slots={[TUE_9, TUE_10, WED_9]}
      weekStart="2026-12-21"
      now={Date.parse("2026-12-21T12:00:00+05:30")}
      durationMinutes={60}
      onBook={onBook}
      onWeekChange={onWeekChange}
      {...props}
    />,
  );
  return { onBook, onWeekChange };
}
const button = (name: string | RegExp) => screen.getByRole("button", { name }) as HTMLButtonElement;

describe("India's calendar days", () => {
  it("does not follow the browser's zone", () => {
    // 20:00 UTC on the 21st is 01:30 on the 22nd in India.
    expect(istDay(Date.parse("2026-12-21T20:00:00Z"))).toBe("2026-12-22");
    expect(istTime("2026-12-21T20:00:00Z")).toMatch(/^1:30/);
  });

  it("starts the week on Monday and crosses a year end", () => {
    expect(weekStartOf("2026-12-21")).toBe("2026-12-21");
    expect(weekStartOf("2026-12-27")).toBe("2026-12-21");
    expect(addDays("2026-12-28", 7)).toBe("2027-01-04");
  });
});

describe("the booking calendar", () => {
  it("opens on the nearest free day and disables the days with no free time", () => {
    show();
    expect(screen.getByText("60 min · Google Meet video call")).toBeTruthy();
    expect(button(/Tuesday.*22/).getAttribute("aria-pressed")).toBe("true");
    expect(button(/Monday.*21.*no free times/).disabled).toBe(true);
    expect(button(/Saturday.*26.*no free times/).disabled).toBe(true);
    expect(screen.getByText(/times in IST/)).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /IST$/ })).toHaveLength(2);
  });

  it("books the time that was pressed, on the day that is shown", () => {
    const { onBook } = show();
    fireEvent.click(button(/Wednesday.*23/));
    fireEvent.click(button(/^9:00.*IST$/));
    expect(onBook).toHaveBeenCalledWith("2026-12-23", WED_9);
  });

  it("refuses a time that has started, and marks the one picked before", () => {
    show({ now: Date.parse(TUE_9), selected: TUE_10 });
    expect(button(/^9:00/).disabled).toBe(true);
    expect(button(/^10:00/).getAttribute("aria-pressed")).toBe("true");
  });

  it("pages by a week and never into the past", () => {
    const { onWeekChange } = show();
    expect(button("Previous week").disabled).toBe(true);
    fireEvent.click(button("Next week"));
    expect(onWeekChange).toHaveBeenCalledWith("2026-12-28");
  });

  it("says when a week has no free times, and does not say so while loading", () => {
    show({ slots: [] });
    expect(screen.getByRole("status").textContent).toContain("No free times this week");
    cleanup();
    show({ slots: [], loading: true });
    expect(screen.getByRole("status").textContent).toBe("Loading free times");
  });
});
