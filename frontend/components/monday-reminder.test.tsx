// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/org/jobs" }));
vi.mock("@/lib/auth-context", () => ({ useAuth: () => ({ user: { id: "u1" } }) }));

import { mondayInIndia } from "@/lib/monday-reminder";
import { MONDAY_REMINDER, MondayReminder } from "./monday-reminder";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  window.localStorage.clear();
});

const at = (iso: string) => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(iso));
};

describe("Monday reminder", () => {
  it("covers the whole Monday in India, and only that day", () => {
    expect(mondayInIndia(new Date("2026-12-27T18:29:59Z"))).toBeNull(); // Sunday 23:59 IST
    expect(mondayInIndia(new Date("2026-12-27T18:30:00Z"))).toBe("2026-12-28");
    expect(mondayInIndia(new Date("2026-12-28T18:29:59Z"))).toBe("2026-12-28");
    expect(mondayInIndia(new Date("2026-12-28T18:30:00Z"))).toBeNull(); // Tuesday
  });

  it("shows on Monday and not on Tuesday", () => {
    at("2026-12-28T06:00:00Z");
    render(<MondayReminder />);
    expect(screen.getByRole("note").textContent).toBe(MONDAY_REMINDER);
    cleanup();
    at("2026-12-29T06:00:00Z");
    render(<MondayReminder />);
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("stays closed for that Monday and returns the next", () => {
    at("2026-12-28T06:00:00Z");
    render(<MondayReminder />);
    fireEvent.click(screen.getByRole("button", { name: "Close the reminder" }));
    expect(screen.queryByRole("note")).toBeNull();
    cleanup();
    render(<MondayReminder />);
    expect(screen.queryByRole("note")).toBeNull();
    cleanup();
    at("2027-01-04T06:00:00Z");
    render(<MondayReminder />);
    expect(screen.queryByRole("note")).not.toBeNull();
  });
});
