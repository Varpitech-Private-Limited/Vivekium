// @vitest-environment jsdom
import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { STATUS_LABEL, type FilterChoices, type IntelligenceOverview, type IntelligenceSource, type MetricCard, type MetricDetail, type MetricStatus } from "@/lib/intelligence";

const nav = vi.hoisted(() => ({ query: "", listeners: new Set<() => void>() }));
const go = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", async () => {
  const { useSyncExternalStore, useMemo } = await import("react");
  return {
    usePathname: () => "/org/intelligence",
    useRouter: () => ({ push: go, replace: go }),
    useSearchParams: () => {
      const query = useSyncExternalStore(
        (listener) => (nav.listeners.add(listener), () => void nav.listeners.delete(listener)),
        () => nav.query,
      );
      return useMemo(() => new URLSearchParams(query), [query]);
    },
  };
});
vi.mock("@/components/ui/select", async () => (await import("./select-mock")).selectMock);

import { IntelligenceDashboard } from "./dashboard";
import { sinceDay } from "./filters";

const card = (id: string, extra: Partial<MetricCard> = {}): MetricCard => ({
  id, title: id, unit: "count", status: "available", value: 4, display: "4", average: null, median: null,
  numerator: null, denominator: null, sample_size: 9, status_reason: null, missing_inputs: [],
  period: { since: "2026-10-01", until: "2026-12-31" }, last_updated: "2026-12-21T17:00:00Z", section: "demand", ...extra,
});
const gap = (id: string, status: MetricStatus, reason: string, missing: string[] = []) =>
  card(id, { status, value: null, display: null, sample_size: null, status_reason: reason, missing_inputs: missing });

const TITLES = [
  ["demand", "Hiring Demand & Fulfilment"], ["speed", "Hiring Speed & Efficiency"], ["cost", "Hiring Cost & Economics"],
  ["funnel", "Hiring Funnel Effectiveness"], ["quality", "Hiring Quality & Outcomes"],
  ["team", "Hiring Team Performance & Accountability"], ["governance", "Hiring Governance & Requirement Effectiveness"],
];
const METRICS: Record<string, MetricCard[]> = {
  demand: [
    card("Fulfilment rate", { unit: "percent", value: 33.3, display: "33.3%", numerator: 1, denominator: 3, sample_size: 3 }),
    card("approved_positions", { value: 3, display: "3" }),
    card("filled_positions", { value: 1, display: "1" }),
    card("open_positions", { value: 2, display: "2" }),
    card("cancelled_positions", { value: 0, display: "0" }),
    card("sixth measure"),
  ],
  cost: [
    gap("Cost per hire", "needs_hr_input", "HR has not entered the team cost.", ["Recruitment team cost"]),
    gap("Agency cost", "not_applicable", "No agency joiners."),
    card("Total cost", { status: "partial", unit: "money", value: 5, display: "INR 5", status_reason: "Only the external part is known.", missing_inputs: ["Team cost"] }),
  ],
  quality: [gap("Attrition", "waiting", "Nobody has completed 90 days."), gap("Diversity", "not_measurable", "Vivekium does not collect this.")],
  governance: [gap("Feasibility", "needs_external_data", "No market source is connected.")],
  team: [card("Overdue actions", { value: 0, display: "0", sample_size: 12 })],
};
const overview: IntelligenceOverview = {
  sections: TITLES.map(([key, title], index) => ({ key, title, number: index + 1, question: `Question ${index + 1}?`, metrics: METRICS[key] ?? [] })),
  filters_applied: { since: null, until: null },
  conventions: { day_basis: "calendar", currency: "INR", timezone: "Asia/Kolkata", tax_basis: "exclusive", financial_year_start: 4, configured: false },
  computed_at: "2026-12-21T17:00:00Z",
};
const detail: MetricDetail = {
  ...METRICS.demand[0],
  definition: "Positions with a joiner.", purpose: "Shows whether demand is met.", formula: "Filled / approved x 100",
  required_inputs: [{ label: "Approved positions", source: "Job Creation", entered_by: "HR", present: true }, { label: "Joining date", source: "Automatic Vivekium Capture", entered_by: "System", present: false }],
  calculation_rules: ["Cancelled positions are left out."],
  evidence: { numerator: 1, denominator: 3, sample_size: 3 },
  segments: [{ label: "Engineering", value: null, display: null, numerator: 0, denominator: 0, sample_size: 0 }],
  segment_by: "department",
  segment_options: [{ value: "department", label: "Department" }, { value: "job", label: "Requisition" }],
  records: [{ job_id: "j1", job_title: "Platform Engineer", label: "Position 1", detail: "Joined", at: "2026-12-10" }],
  records_total: 12,
  target: { value: 90, source: "HR policy 2026", effective_from: "2026-04-01" },
  calculation_version: "7",
};
const choices: FilterChoices = {
  business_units: [], departments: [{ value: "d1", label: "Engineering" }], locations: [], levels: [{ value: "Junior", label: "Junior" }], role_families: [], jobs: [],
};

let source: { [K in keyof IntelligenceSource]: ReturnType<typeof vi.fn> };
const jobHref = (id: string) => `/org/jobs/${id}`;
const show = (configurationHref?: string) => render(<IntelligenceDashboard source={source as unknown as IntelligenceSource} jobHref={jobHref} configurationHref={configurationHref} />);
const row = (title: string) => within(screen.getByRole("button", { name: title }).closest("li")!);

beforeEach(() => {
  nav.query = "";
  window.location.hash = "";
  go.mockReset();
  go.mockImplementation((url: string) => {
    nav.query = url.split("?")[1] ?? "";
    nav.listeners.forEach((listener) => listener());
  });
  source = { overview: vi.fn(async () => overview), metric: vi.fn(async () => detail), filters: vi.fn(async () => choices) };
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(cleanup);

describe("the dashboard", () => {
  it("is exactly the seven sections, in order, each reachable from the navigator", async () => {
    show();
    const headings = await screen.findAllByRole("heading", { level: 2 });
    expect(headings.map((heading) => heading.textContent)).toEqual(TITLES.map(([, title], index) => `${index + 1}. ${title}`));
    const links = within(screen.getByRole("navigation", { name: "Dashboard sections" })).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toEqual(TITLES.map(([key]) => `#${key}`));
    for (const [key] of TITLES) expect(document.getElementById(key)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Go to section"), { target: { value: "funnel" } });
    expect(window.location.hash).toBe("#funnel");
    expect(document.activeElement?.id).toBe("funnel");
  });

  it("draws the people in each stage under Hiring Funnel Effectiveness, and nowhere else", async () => {
    render(
      <IntelligenceDashboard
        source={source as unknown as IntelligenceSource}
        jobHref={jobHref}
        funnelExtra={<p>People in each stage</p>}
      />,
    );
    await screen.findAllByRole("heading", { level: 2 });
    const stages = screen.getByText("People in each stage");
    expect(stages.closest("section")?.id).toBe("funnel");
  });

  it("follows a link to a section once the results are there", async () => {
    window.location.hash = "team";
    show();
    await screen.findAllByRole("heading", { level: 2 });
    expect((Element.prototype.scrollIntoView as ReturnType<typeof vi.fn>).mock.contexts.map((element) => (element as Element).id)).toContain("team");
  });

  it("says each of the seven statuses in its own words, with the reason and never a zero", async () => {
    show();
    await screen.findByText("33.3%");
    const cases: [string, MetricStatus, string][] = [
      ["Cost per hire", "needs_hr_input", "HR has not entered the team cost."], ["Agency cost", "not_applicable", "No agency joiners."],
      ["Attrition", "waiting", "Nobody has completed 90 days."], ["Diversity", "not_measurable", "Vivekium does not collect this."],
      ["Feasibility", "needs_external_data", "No market source is connected."],
    ];
    for (const [title, status, reason] of cases) {
      const item = row(title);
      expect(item.getAllByText(STATUS_LABEL[status]).length).toBeGreaterThan(0);
      expect(item.getByText(reason)).toBeTruthy();
      expect(item.queryByText(/^0/), title).toBeNull();
      expect(item.queryByText(/Sample size/), title).toBeNull();
    }
    expect(row("Agency cost").getByText("N/A")).toBeTruthy();
    expect(row("Cost per hire").getByText("Missing: Recruitment team cost.")).toBeTruthy();
    expect(row("Total cost").getByText("Only the external part is known. Missing: Team cost.")).toBeTruthy();
    expect(row("Fulfilment rate").getByText(STATUS_LABEL.available)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/measurable today|All metrics/i);
  });

  it("shows a counted zero as a zero, and the counts beside a percentage", async () => {
    show();
    await screen.findByText("33.3%");
    expect(row("Overdue actions").getByText("0")).toBeTruthy();
    expect(row("Overdue actions").getByText("Sample size 12")).toBeTruthy();
    expect(row("Fulfilment rate").getByText("1 of 3, sample size 3")).toBeTruthy();
    expect(row("Fulfilment rate").getByText(/^Updated 21 Dec 2026/)).toBeTruthy();
  });

  it("draws the demand split from the three counts, and nothing for a section with no results", async () => {
    show();
    const figure = await screen.findByRole("figure");
    expect(within(figure).getAllByRole("listitem").map((item) => item.textContent)).toEqual(["1 Filled", "2 Open", "0 Cancelled or closed"]);
  });

  it("folds the rest of a long section", async () => {
    show();
    await screen.findByText("33.3%");
    expect(screen.queryByRole("button", { name: "sixth measure" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show 2 more measures" }));
    expect(screen.getByRole("button", { name: "sixth measure" })).toBeTruthy();
  });

  it("points only somebody who can enter it at the missing HR input", async () => {
    show();
    await screen.findByText("33.3%");
    expect(screen.queryByRole("link", { name: "Open HR Configuration" })).toBeNull();
    cleanup();
    show("/org/intelligence/configuration");
    expect((await screen.findByRole("link", { name: "Open HR Configuration" })).getAttribute("href")).toBe("/org/intelligence/configuration");
  });

  it("says a failed read failed, and reads again on request", async () => {
    source.overview.mockRejectedValueOnce(new Error("The server is busy."));
    show();
    expect(await screen.findByText("The server is busy.")).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("33.3%")).toBeTruthy();
  });
});

describe("the filters", () => {
  it("live in the address and are read from it", async () => {
    nav.query = "department_id=d1&since=2026-10-01&until=2026-12-31";
    show();
    await screen.findByText("33.3%");
    expect(source.overview).toHaveBeenCalledWith("since=2026-10-01&until=2026-12-31&department_id=d1");
    expect((screen.getByLabelText("Department", { selector: "select" }) as HTMLSelectElement).value).toBe("d1");
    expect((screen.getByLabelText("From") as HTMLInputElement).value).toBe("2026-10-01");
    fireEvent.change(screen.getByLabelText("Job level", { selector: "select" }), { target: { value: "Junior" } });
    expect(nav.query).toBe("department_id=d1&since=2026-10-01&until=2026-12-31&level=Junior");
    await waitFor(() => expect(source.overview).toHaveBeenLastCalledWith("since=2026-10-01&until=2026-12-31&department_id=d1&level=Junior"));
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(go).toHaveBeenLastCalledWith("/org/intelligence", { scroll: false });
  });

  it("offers a preset period, and never lets the two dates cross", async () => {
    show();
    await screen.findByText("33.3%");
    fireEvent.change(screen.getByLabelText("Reporting period", { selector: "select" }), { target: { value: "30" } });
    expect(nav.query).toBe(`since=${sinceDay(30)}`);
    expect(sinceDay(30, new Date(2026, 11, 21))).toBe("2026-11-22");
    fireEvent.change(screen.getByLabelText("Reporting period", { selector: "select" }), { target: { value: "custom" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2020-01-01" } });
    expect(nav.query).toBe("since=2020-01-01&until=2020-01-01");
  });

  it("asks for a custom date once it is whole, not for every year on the way to it", async () => {
    nav.query = "since=2026-10-01&until=2026-12-31";
    show();
    await screen.findByText("33.3%");
    const from = screen.getByLabelText("From") as HTMLInputElement;
    const reads = source.overview.mock.calls.length;
    for (const typed of ["0002-10-01", "0020-10-01", "0202-10-01"]) {
      fireEvent.change(from, { target: { value: typed } });
      expect(from.value).toBe(typed);
    }
    expect(go).not.toHaveBeenCalled();
    expect(source.overview).toHaveBeenCalledTimes(reads);
    fireEvent.change(from, { target: { value: "2025-10-01" } });
    expect(go).toHaveBeenCalledTimes(1);
    expect(nav.query).toBe("since=2025-10-01&until=2026-12-31");

    // Left half typed, it goes back to the date that is applied.
    fireEvent.change(from, { target: { value: "0002-10-01" } });
    fireEvent.blur(from);
    expect(from.value).toBe("2025-10-01");
    // Emptied, it clears when the person leaves it.
    fireEvent.change(from, { target: { value: "" } });
    expect(go).toHaveBeenCalledTimes(1);
    fireEvent.blur(from);
    expect(nav.query).toBe("until=2026-12-31");
  });

  it("ignores a slow answer for filters that have moved on", async () => {
    let late: (value: IntelligenceOverview) => void = () => {};
    source.overview.mockImplementationOnce(() => new Promise((resolve) => (late = resolve)));
    show();
    await waitFor(() => expect(screen.getByRole("option", { name: "Engineering" })).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Department", { selector: "select" }), { target: { value: "d1" } });
    await screen.findByText("33.3%");
    late({ ...overview, sections: [] });
    await Promise.resolve();
    expect(screen.getByText("33.3%")).toBeTruthy();
  });
});

describe("the definition panel", () => {
  it("opens from a measure with everything the specification asks for, and gives focus back", async () => {
    show();
    const opener = await screen.findByRole("button", { name: "Fulfilment rate" });
    opener.focus();
    fireEvent.click(opener);
    expect(nav.query).toBe("metric=Fulfilment+rate");
    const dialog = await screen.findByRole("dialog", { name: "Fulfilment rate" });
    const panel = within(dialog);
    await panel.findByText("Positions with a joiner.");
    expect(panel.getAllByRole("heading", { level: 3 }).map((heading) => heading.textContent)).toEqual([
      "What it helps you decide", "Definition", "Formula", "Required inputs", "Data status", "Calculation rules",
      "Result evidence", "Breakdown", "Records", "Target", "Freshness",
    ]);
    const words = dialog.textContent ?? "";
    for (const part of [
      "Shows whether demand is met.", "Filled / approved x 100", "Source: Job Creation. Entered by: HR.", "Joining date, Missing", "Entered by: System",
      "Cancelled positions are left out.", "Period: 1 Oct 2026 to 31 Dec 2026", "Numerator1", "Denominator3", "Sample size3",
      "Showing 1 of 12 records", "90%, from HR policy 2026, in effect since 1 Apr 2026", "Last updated 21 Dec 2026", "Calculation version 7",
    ]) expect(words).toContain(part);
    expect(panel.getByRole("row", { name: /Engineering N\/A/ })).toBeTruthy();
    expect(panel.getByRole("link", { name: "Platform Engineer" }).getAttribute("href")).toBe("/org/jobs/j1");
    expect(dialog.contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(nav.query).toBe("");
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("opens from its own link with the filters applied, and regroups the breakdown", async () => {
    nav.query = "metric=open_positions&department_id=d1";
    source.metric.mockResolvedValue({ ...detail, id: "open_positions" });
    show();
    const panel = within(await screen.findByRole("dialog"));
    await panel.findByText("Positions with a joiner.");
    expect(source.metric).toHaveBeenCalledWith("open_positions", "department_id=d1");
    fireEvent.change(panel.getByLabelText("Group by", { selector: "select" }), { target: { value: "job" } });
    await waitFor(() => expect(source.metric).toHaveBeenLastCalledWith("open_positions", "department_id=d1&segment_by=job"));
  });

  it("opens the records behind one breakdown row, and back to every record", async () => {
    nav.query = "metric=vhint_overall_result";
    const words = {
      ...detail, id: "vhint_overall_result", unit: "words" as const, segment_by: "job",
      segments: [{ label: "Platform Engineer: High", word: "High", job_id: "j1", value: 2, display: "2", numerator: 2, denominator: 3, sample_size: 3 }],
    };
    source.metric.mockResolvedValue(words);
    show();
    const panel = within(await screen.findByRole("dialog"));
    fireEvent.click(await panel.findByRole("button", { name: "Open the records for Platform Engineer: High" }));
    await waitFor(() => expect(source.metric).toHaveBeenLastCalledWith("vhint_overall_result", "word=High&job_id=j1"));
    fireEvent.click(await panel.findByRole("button", { name: "Show every record" }));
    await waitFor(() => expect(source.metric).toHaveBeenLastCalledWith("vhint_overall_result", ""));
  });

  it("says when it could not be loaded", async () => {
    nav.query = "metric=nope";
    source.metric.mockRejectedValueOnce(new Error("Not found"));
    show();
    expect(await screen.findByText("This measure could not be loaded")).toBeTruthy();
    expect(screen.getByText("Not found")).toBeTruthy();
  });
});
