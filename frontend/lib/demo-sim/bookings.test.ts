import { describe, expect, it } from "vitest";

import { bookingsSeed, listBookings, markOutcome } from "./bookings";
import { createSeed } from "./seed";

const NOW = new Date("2026-12-21T12:00:00Z");
const all = () => bookingsSeed(NOW);

describe("demo bookings", () => {
  it("is part of the seed, with invented people only", () => {
    expect(createSeed(NOW).bookings).toHaveLength(all().length);
    for (const item of all()) if (item.email) expect(item.email).toMatch(/example(\.com)?$/);
  });

  it("covers null fields and every consent answer", () => {
    expect(all().some((item) => item.company === null && item.name === null)).toBe(true);
    expect(new Set(all().map((item) => item.consent))).toEqual(new Set([true, false, null]));
  });

  it("splits into the three views, and calls an unmarked meeting whose end passed 'ended'", () => {
    const now = NOW.getTime();
    const upcoming = listBookings(all(), "upcoming", 0, now);
    const past = listBookings(all(), "past", 0, now);
    const cancelled = listBookings(all(), "cancelled", 0, now);
    expect(upcoming.total + past.total + cancelled.total).toBe(all().length);
    expect(upcoming.items.every((item) => item.status === "booked" || item.status === "rescheduled")).toBe(true);
    expect(past.items.map((item) => item.status)).toContain("ended");
    expect(past.items.map((item) => item.status)).toContain("held");
    expect(cancelled.items.every((item) => item.status === "cancelled")).toBe(true);
    // The soonest first when looking ahead, the latest first when looking back.
    expect(upcoming.items.map((item) => item.start_time)).toEqual([...upcoming.items.map((item) => item.start_time)].sort());
    expect(past.items.map((item) => item.start_time)).toEqual([...past.items.map((item) => item.start_time)].sort().reverse());
  });

  it("marks held or no-show once started, and lets either be corrected", () => {
    const draft = { bookings: all() };
    markOutcome(draft, "bk-5", "held", NOW.getTime());
    expect(draft.bookings.find((item) => item.id === "bk-5")?.status).toBe("held");
    markOutcome(draft, "bk-5", "no_show", NOW.getTime());
    expect(draft.bookings.find((item) => item.id === "bk-5")?.status).toBe("no_show");
  });

  it("refuses a meeting that has not started, a cancelled one and an unknown one, in a sentence", () => {
    const draft = { bookings: all() };
    expect(() => markOutcome(draft, "bk-1", "held", NOW.getTime())).toThrow("This meeting has not started yet.");
    expect(() => markOutcome(draft, "bk-10", "held", NOW.getTime())).toThrow("A cancelled booking cannot be marked.");
    expect(() => markOutcome(draft, "nope", "held", NOW.getTime())).toThrow("This booking was not found.");
  });
});
