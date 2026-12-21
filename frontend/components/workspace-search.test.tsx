// @vitest-environment jsdom
//
// The header search (W-71): pages from the navigation the person was given,
// jobs and candidates from the server, keyboard first.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Briefcase, FileText } from "lucide-react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => api);
const nav = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));

import { WorkspaceSearch, fuzzyScore, matchPages } from "./workspace-search";

const NAV = [
  { href: "/org/profile", label: "Company Profile", icon: FileText },
  { href: "/org/hiring-team", label: "Hiring Team", icon: FileText },
  { href: "/org/jobs", label: "Jobs", icon: Briefcase },
];

beforeEach(() => {
  api.apiGet.mockReset();
  nav.push.mockReset();
});
afterEach(cleanup);

describe("fuzzy page matching", () => {
  it("finds letters in order with gaps, prefers a plain substring, and rejects the rest", () => {
    expect(matchPages("cmpro", NAV).map((item) => item.href)).toEqual(["/org/profile"]);
    expect(matchPages("team", NAV)[0].href).toBe("/org/hiring-team");
    expect(fuzzyScore("job", "Jobs")).toBe(0);
    expect(fuzzyScore("zzz", "Jobs")).toBeNull();
    expect(fuzzyScore("   ", "Jobs")).toBeNull();
  });
});

describe("WorkspaceSearch", () => {
  it("is a visible field with no keyboard-shortcut hint", () => {
    render(<WorkspaceSearch nav={NAV} />);
    expect(screen.getByRole("combobox", { name: "Search pages" })).toBeTruthy();
    expect(screen.queryByText(/Ctrl/)).toBeNull();
  });

  it("searches pages only outside the company workspace", async () => {
    render(<WorkspaceSearch nav={NAV} />);
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "jobs" } });
    expect(await screen.findByRole("option", { name: /Jobs/ })).toBeTruthy();
    await new Promise((resolve) => setTimeout(resolve, 260));
    expect(api.apiGet).not.toHaveBeenCalled();
  });

  it("adds jobs and candidates from the server and opens one with the keyboard", async () => {
    api.apiGet.mockResolvedValue({
      jobs: [{ id: "j1", title: "Senior Accountant", archived: false }],
      candidates: [{ candidate_id: "c1", name: "Priya Raman", job_id: "j1", job_title: "Senior Accountant" }],
    });
    render(<WorkspaceSearch nav={NAV} searchRecords />);
    const box = screen.getByRole("combobox", { name: "Search pages, jobs and candidates" });
    fireEvent.change(box, { target: { value: "pirya" } });
    await waitFor(() => expect(api.apiGet).toHaveBeenCalledWith("/search?q=pirya"));
    expect(await screen.findByRole("option", { name: /Priya Raman/ })).toBeTruthy();
    // Pages first (none match), then jobs, then candidates.
    const options = screen.getAllByRole("option").map((option) => option.textContent);
    expect(options[0]).toContain("Senior Accountant");
    await act(async () => {
      fireEvent.keyDown(box, { key: "ArrowDown" });
    });
    expect(box.getAttribute("aria-activedescendant")).toBe(screen.getAllByRole("option")[1].id);
    fireEvent.keyDown(box, { key: "Enter" });
    expect(nav.push).toHaveBeenCalledWith("/org/candidates?job=j1&search=Priya%20Raman");
  });

  it("says so when the record search fails, and still offers pages", async () => {
    api.apiGet.mockRejectedValue(new Error("down"));
    render(<WorkspaceSearch nav={NAV} searchRecords />);
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "zq" } });
    expect(await screen.findByText(/could not be searched/)).toBeTruthy();
  });

  it("closes on Escape", async () => {
    render(<WorkspaceSearch nav={NAV} />);
    const box = screen.getByRole("combobox");
    fireEvent.change(box, { target: { value: "jobs" } });
    await screen.findByRole("listbox");
    fireEvent.keyDown(box, { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
  });
});
