// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DemoBooking, DURATION_MINUTES } from "./demo-booking";
import { CAL_URL, type DemoDetails } from "./demo-embed";

const SLOT = "2026-12-22T09:00:00.000+05:30";
const DETAILS: DemoDetails = {
  name: "Asha Rao", company: "Acme Pharma", designation: "CHRO", email: "asha@acme.example", phone: "+91 98765 43210", roles: "40", message: "We hire in Pune.\nCall after 4 & bring <slides>.",
};
const NOTES = "Designation: CHRO\nOfficial mobile: +91 98765 43210\nNumber of roles in a year: 40\nMessage: We hire in Pune.\nCall after 4 & bring <slides>.";
const fetchSlots = vi.fn();
const flush = () => act(async () => { await vi.advanceTimersByTimeAsync(0); });
const frame = () => screen.queryByTitle("Book a product demo on Cal.com") as HTMLIFrameElement | null;
const query = () => new URL(frame()!.src).searchParams;

beforeEach(() => {
  vi.useFakeTimers({ now: new Date("2026-12-21T12:00:00+05:30") });
  vi.stubGlobal("fetch", fetchSlots);
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  fetchSlots.mockReset();
});

async function open(slots: string[]) {
  fetchSlots.mockImplementation(() => Promise.resolve(Response.json({ slots })));
  render(<DemoBooking details={DETAILS} />);
  await flush();
}

describe("booking a demo", () => {
  it("offers 30-minute slots", async () => {
    await open([SLOT]);
    expect(DURATION_MINUTES).toBe(30);
    expect(screen.getByText(/^30 min/)).toBeTruthy();
  });

  it("opens Cal.com on the slot that was picked, with the visitor's details, and goes back", async () => {
    await open([SLOT]);
    expect(fetchSlots.mock.calls[0][0]).toBe("/demo/slots?start=2026-12-21&end=2026-12-27");
    expect(screen.queryByText(/book on Cal\.com/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^9:00.*IST$/ }));
    await flush();
    expect(frame()!.src.startsWith(`${CAL_URL}?`)).toBe(true);
    expect(Object.fromEntries(query())).toEqual({
      layout: "month_view", theme: "light", "cal.tz": "Asia/Kolkata", month: "2026-12", date: "2026-12-22", slot: SLOT,
      name: "Asha Rao", email: "asha@acme.example", "Company-Name": "Acme Pharma", notes: NOTES,
    });
    expect(document.activeElement?.textContent).toMatch(/Tuesday.*22 December.*9:00 am IST/);
    fireEvent.click(screen.getByRole("button", { name: "Choose another time" }));
    expect(frame()).toBeNull();
    expect(screen.getByRole("button", { name: /^9:00/ }).getAttribute("aria-pressed")).toBe("true");
  });

  it("shows Cal.com's whole calendar, still prefilled, when the free times cannot be read", async () => {
    fetchSlots.mockResolvedValue(new Response("{}", { status: 502 }));
    render(<DemoBooking details={DETAILS} />);
    await flush();
    expect(frame()).toBeTruthy();
    expect(query().has("slot")).toBe(false);
    expect(query().get("name")).toBe("Asha Rao");
  });

  it("looks one week on before it shows Cal.com's calendar for want of free times", async () => {
    await open([]);
    expect(fetchSlots.mock.calls.map(([url]) => url)).toEqual([
      "/demo/slots?start=2026-12-21&end=2026-12-27",
      "/demo/slots?start=2026-12-28&end=2027-01-03",
    ]);
    expect(frame()).toBeTruthy();
  });
});

describe("a booking page that does not load", () => {
  const pick = async () => {
    await open([SLOT]);
    fireEvent.click(screen.getByRole("button", { name: /^9:00/ }));
    await flush();
  };
  const message = () => screen.queryByRole("alert");

  it("says so after the time limit, and takes a late page back", async () => {
    await pick();
    await act(async () => { await vi.advanceTimersByTimeAsync(24_000); });
    expect(message()).toBeNull();
    await act(async () => { await vi.advanceTimersByTimeAsync(1_000); });
    expect(message()?.querySelector("a")?.getAttribute("href")).toBe(CAL_URL);
    fireEvent.load(frame()!);
    expect(message()).toBeNull();
  });

  it("stays quiet when the page is ready in time", async () => {
    await pick();
    fireEvent.load(frame()!);
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(message()).toBeNull();
  });
});
