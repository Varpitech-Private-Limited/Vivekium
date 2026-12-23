// @vitest-environment jsdom

/**
 * The Dashboard (owner, 2026-12-21): tables, the total across jobs by default,
 * one job's table when a job is chosen (`?job=`), and no narrative cards.
 */

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { DashboardStageCount, DashboardSummary } from "@/lib/types";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(public status: number, message: string) {
      super(message);
    }
  },
}));
const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));

vi.mock("@/lib/api", () => api);
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace }),
  usePathname: () => "/org/dashboard",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title, actions }: { title: string; actions?: React.ReactNode }) => (
    <header>
      <h1>{title}</h1>
      {actions}
    </header>
  ),
}));
vi.mock("@/components/export-xlsx-button", () => ({
  ExportXlsxButton: ({ rows }: { rows: unknown[] }) => (
    <button type="button" data-rows={rows.length}>
      Export .xlsx
    </button>
  ),
}));

const account = vi.hoisted(() => ({ can: () => true }));
vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => account }));

import { DashboardSummaryView, exportRows } from "./dashboard-summary";

const ORDER = [
  "sourced", "applied", "assessment_invited", "assessment_in_progress",
  "assessment_completed", "shortlisted", "interview_scheduled",
  "interview_completed", "offer_extended", "joined", "hold", "rejected",
];

function stages(counts: Record<string, number>): DashboardStageCount[] {
  return ORDER.map((status) => ({ status, label: status, count: counts[status] ?? 0 }));
}

const ALL: DashboardSummary = {
  jobs: [
    { job_id: "j1", title: "Platform Engineer", stages: stages({ applied: 3, shortlisted: 1 }), total: 4 },
    { job_id: "j2", title: "Data Analyst", stages: stages({ applied: 2, joined: 1 }), total: 3 },
  ],
  totals: stages({ applied: 5, shortlisted: 1, joined: 1 }),
  total: 7,
};

const ONE: DashboardSummary = {
  jobs: [{ ...ALL.jobs[1], stages: ALL.jobs[1].stages.map((s) => ({ ...s, label: `Label ${s.status}` })) }],
  totals: ALL.jobs[1].stages,
  total: 3,
};

function route(path: string) {
  if (path === "/jobs?include_archived=true") {
    return Promise.resolve([
      { id: "j1", title: "Platform Engineer", department: "", posting_start_date: "2026-12-01T00:00:00Z" },
      { id: "j2", title: "Data Analyst", department: "", posting_start_date: "2026-12-01T00:00:00Z" },
      { id: "j3", title: "Unpublished Draft", department: "", posting_start_date: null },
    ]);
  }
  if (path === "/jobs/j2/access") {
    return Promise.resolve({ permissions: ["view_dashboard"], job_role: null, reach: "company" });
  }
  if (path === "/dashboard/summary") return Promise.resolve(ALL);
  if (path === "/dashboard/summary?job_id=j2") return Promise.resolve(ONE);
  return Promise.reject(new Error(`unexpected ${path}`));
}

afterEach(cleanup);
beforeEach(() => {
  api.apiGet.mockReset().mockImplementation(route);
  nav.replace.mockReset();
  nav.search = "";
});

describe("export", () => {
  it("needs its own permission, asked of the chosen job", async () => {
    render(<DashboardSummaryView />);
    expect(await screen.findByRole("button", { name: "Export .xlsx" })).toBeTruthy();
    cleanup();
    nav.search = "job=j2";
    render(<DashboardSummaryView />);
    await screen.findByRole("table");
    expect(screen.queryByRole("button", { name: "Export .xlsx" })).toBeNull();
  });
});

describe("the dashboard", () => {
  it("shows the total across jobs by default, with a totals row", async () => {
    render(<DashboardSummaryView />);
    const table = await screen.findByRole("table", { name: "People per stage, every job" });
    const headers = within(table)
      .getAllByRole("columnheader")
      .map((th) => th.textContent);
    expect(headers).toEqual([
      "Job", "Sourced", "Applied", "Invited", "Assessing", "Assessed", "Shortlisted",
      "Interview set", "Interviewed", "Offer out", "Joined", "On hold", "Rejected", "Total",
    ]);
    const totals = within(table).getByRole("rowheader", { name: "All jobs" }).closest("tr") as HTMLElement;
    const cells = Array.from(totals.querySelectorAll("td")).map((td) => td.textContent);
    expect(cells[1]).toBe("5");
    expect(cells.at(-1)).toBe("7");
    expect(api.apiGet).toHaveBeenCalledWith("/dashboard/summary");
    expect((screen.getByLabelText("Job") as HTMLSelectElement).value).toBe("");
  });

  it("says the job list failed instead of hiding the picker, and keeps the figures", async () => {
    api.apiGet.mockImplementation((path: string) =>
      path === "/jobs?include_archived=true" ? Promise.reject(new api.ApiError(503, "Service unavailable")) : route(path)
    );
    render(<DashboardSummaryView />);
    expect((await screen.findByRole("alert")).textContent).toContain("The list of jobs could not be loaded");
    expect(await screen.findByRole("table", { name: "People per stage, every job" })).toBeTruthy();
    expect(screen.queryByLabelText("Job")).toBeNull();
  });

  it("has no narrative cards", async () => {
    render(<DashboardSummaryView />);
    await screen.findByRole("table");
    expect(screen.queryByText("Worth a look first")).toBeNull();
    expect(screen.queryByText("Jobs worked")).toBeNull();
    expect(screen.queryByText("Where your candidates are")).toBeNull();
  });

  it("shows one job's table when a job is chosen, from the URL", async () => {
    nav.search = "job=j2";
    render(<DashboardSummaryView />);
    const table = await screen.findByRole("table", { name: "People per stage, Data Analyst" });
    expect(api.apiGet).toHaveBeenCalledWith("/dashboard/summary?job_id=j2");
    expect(within(table).getByText("Label joined").closest("tr")?.textContent).toContain("1");
    expect(within(table).getByRole("rowheader", { name: "Total" }).closest("tr")?.textContent).toContain("3");
  });

  it("writes the chosen job to the URL, and All jobs clears it", async () => {
    render(<DashboardSummaryView />);
    const select = await screen.findByLabelText("Job");
    fireEvent.change(select, { target: { value: "j1" } });
    expect(nav.replace).toHaveBeenCalledWith("/org/dashboard?job=j1", { scroll: false });
    fireEvent.change(select, { target: { value: "" } });
    expect(nav.replace).toHaveBeenLastCalledWith("/org/dashboard", { scroll: false });
  });

  it("exports one row per job plus the totals row", async () => {
    render(<DashboardSummaryView />);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Export .xlsx" }).getAttribute("data-rows")).toBe("3")
    );
    const rows = exportRows(ALL);
    expect(rows.at(-1)).toMatchObject({ job: "All jobs", Applied: 5, total: 7 });
    expect(rows[0]).toMatchObject({ job: "Platform Engineer", Shortlisted: 1, total: 4 });
  });
});
