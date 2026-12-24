// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DemoPage } from "./demo-page";

const SLOT = "2026-12-22T09:00:00.000+05:30";
const fetchSlots = vi.fn();
const flush = () => act(async () => { await vi.advanceTimersByTimeAsync(0); });

beforeEach(() => {
  vi.useFakeTimers({ now: new Date("2026-12-21T12:00:00+05:30") });
  vi.stubGlobal("fetch", fetchSlots);
  fetchSlots.mockImplementation(() => Promise.resolve(Response.json({ slots: [SLOT] })));
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  fetchSlots.mockReset();
});

const FIELDS = [
  ["Name", "name", "text"],
  ["Company", "organization", "text"],
  ["Designation", "organization-title", "text"],
  ["Work email", "email", "email"],
  ["Number of roles in a year", "off", "text"],
] as const;

const field = (label: string) => screen.getByLabelText(new RegExp(`^${label}`)) as HTMLInputElement;
const choose = () => fireEvent.click(screen.getByRole("button", { name: "Choose a time" }));

describe("Book Demo", () => {
  it("shows the brief's text and the picture's alt text", () => {
    render(<DemoPage />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("See Vivekium with a role of your own");
    for (const line of [
      "Bring one role you are filling now. In 30 minutes we will show how Vivekium reads it, and what your leaders would receive.",
      "What you can discuss",
      "A product demonstration",
      "Your own use case",
      "A small pilot",
      "Request a demo",
      "Then choose a date and a 30-minute slot. Times are in IST.",
    ]) {
      expect(screen.getByText(line)).toBeTruthy();
    }
    expect(screen.getByRole("img", { name: "A leader joins a 30-minute video demo of Vivekium" })).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/book on Cal\.com/);
  });

  it("labels every field, marks it required, and fills it from the browser", () => {
    render(<DemoPage />);
    for (const [label, autoComplete, type] of FIELDS) {
      const input = field(label);
      expect(input.required).toBe(true);
      expect(input.getAttribute("autocomplete")).toBe(autoComplete);
      expect(input.type).toBe(type);
    }
  });

  it("says what is missing or wrong, on the field, and opens no calendar", () => {
    render(<DemoPage />);
    fireEvent.change(field("Work email"), { target: { value: "asha" } });
    fireEvent.change(field("Number of roles in a year"), { target: { value: "many" } });
    choose();
    expect(fetchSlots).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(field("Name"));
    expect(field("Name").getAttribute("aria-invalid")).toBe("true");
    expect(field("Name").getAttribute("aria-describedby")).toBeTruthy();
    for (const message of [
      "Enter your name.",
      "Enter your company.",
      "Enter your designation.",
      "Enter an email address such as name@company.com.",
      "Enter a whole number, such as 12.",
    ]) {
      expect(screen.getByText(message)).toBeTruthy();
    }
    fireEvent.change(field("Name"), { target: { value: "Asha" } });
    expect(screen.queryByText("Enter your name.")).toBeNull();
  });

  it("opens the calendar with 30-minute slots and carries the details into Cal.com", async () => {
    render(<DemoPage />);
    const typed = ["Asha Rao", "Acme Pharma", "CHRO", " asha@acme.example ", "40"];
    FIELDS.forEach(([label], i) => fireEvent.change(field(label), { target: { value: typed[i] } }));
    choose();
    await flush();
    expect(fetchSlots).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/^30 min/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^9:00.*IST$/ }));
    await flush();
    const frame = screen.getByTitle("Book a product demo on Cal.com") as HTMLIFrameElement;
    const query = new URL(frame.src).searchParams;
    expect(query.get("slot")).toBe(SLOT);
    expect(query.get("name")).toBe("Asha Rao");
    expect(query.get("email")).toBe("asha@acme.example");
    expect(query.get("Company-Name")).toBe("Acme Pharma");
    expect(query.get("notes")).toBe("Designation: CHRO\nNumber of roles in a year: 40");
  });
});
