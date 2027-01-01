// @vitest-environment jsdom
// The three places HR states facts: Central HR Configuration, expenses, and a
// job's requisition.
import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Configuration, Expenses } from "@/lib/intelligence-forms";
import { STANDARD_OPTIONS, type RequisitionView } from "@/lib/requisition";
import { formErrors, formPayload, type FormFieldSpec } from "@/lib/schema-form";

const api = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn(), apiPut: vi.fn() }));
const toast = vi.hoisted(() => vi.fn());
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));
vi.mock("@/components/ui/select", async () => (await import("./select-mock")).selectMock);

import { ConfigurationView } from "./configuration";
import { ExpensesView } from "./expenses";
import { RequisitionPanel } from "./requisition-panel";
import { configurationSource, expenseSource } from "@/lib/intelligence-api";

beforeEach(() => {
  for (const mock of [...Object.values(api), toast]) mock.mockReset();
  api.apiPost.mockResolvedValue({});
});
afterEach(cleanup);
const type = (label: RegExp | string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

const choosePriority = (value: string) => fireEvent.change(screen.getByLabelText(/^Hiring priority/, { selector: "select" }), { target: { value } });

describe("a form described by fields", () => {
  const fields: FormFieldSpec[] = [
    { key: "share", label: "Share", type: "percent", required: true },
    { key: "count", label: "Count", type: "number", min: 1, whole: true },
    { key: "agency", label: "Agency", type: "boolean" },
    { key: "terms", label: "Terms", type: "text", required: true, show_if: { field: "agency", equals: true } },
  ];
  it("asks only for what is shown, and names what is wrong", () => {
    expect(formErrors(fields, { share: "", count: "", agency: false, terms: "" })).toEqual({ share: "Share is needed." });
    expect(formErrors(fields, { share: "101", count: "1.5", agency: true, terms: " " })).toEqual({
      share: "Enter 100 or less.", count: "Enter a whole number.", terms: "Terms is needed.",
    });
    expect(formErrors(fields, { share: "0", count: "0", agency: false, terms: "" })).toEqual({ count: "Enter 1 or more." });
  });
  it("sends a zero as zero, a blank as null, and nothing typed into a field since hidden", () => {
    expect(formPayload(fields, { share: "0", count: "", agency: false, terms: "8%" })).toEqual({ share: 0, count: null, agency: false, terms: null });
  });
});

const configuration: Configuration = {
  kinds: [
    {
      kind: "team_cost", label: "Recruitment team cost", description: "What the team costs.", missing: true, period_required: false, missing_reason: "Nothing covers today.", unlocks: ["Cost per hire"],
      fields: [{ key: "amount", label: "Amount", type: "money", required: true }],
      items: [{ id: "old", kind: "team_cost", summary: "INR 100", effective_from: "2025-01-01", effective_to: "2025-12-31", status: "ended", created_by_name: "Asha", created_at: "2025-01-01" }],
    },
    {
      kind: "bgv", label: "Verification charges", description: "Per check.", missing: false, period_required: false, missing_reason: null, unlocks: ["External cost"], fields: [],
      items: [{ id: "now", kind: "bgv", summary: "INR 900 a check", effective_from: "2026-01-01", effective_to: null, status: "current", created_by_name: null, created_at: "2026-01-01" }],
    },
  ],
};

describe("Central HR Configuration", () => {
  beforeEach(() => void api.apiGet.mockResolvedValue(configuration));

  it("says what is missing and which measure it unlocks, and keeps the history", async () => {
    render(<ConfigurationView source={configurationSource} />);
    expect(await screen.findByText("1 of the 2 items that results depend on have no entry for today.")).toBeTruthy();
    expect(screen.getByText(/Nothing covers today. It is needed for: Cost per hire./)).toBeTruthy();
    expect(screen.getByText("History, 1 ended")).toBeTruthy();
    expect(screen.getByText(/INR 100, 1 Jan 2025 to 31 Dec 2025, added by Asha/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /edit/i })).toBeNull();
  });

  it("checks the form before sending, then sends it once", async () => {
    render(<ConfigurationView source={configurationSource} />);
    fireEvent.click(await screen.findByRole("button", { name: "Add Recruitment team cost" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByText("Amount is needed.")).toBeTruthy();
    expect(screen.getByText("In effect from is needed.")).toBeTruthy();
    expect(document.activeElement?.id).toBe("config-team_cost-amount");
    type(/^Amount/, "50000");
    type(/^In effect from/, "2026-04-01");
    type(/^In effect until/, "2026-03-01");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByText("The end cannot be before the start.")).toBeTruthy();
    expect(api.apiPost).not.toHaveBeenCalled();
    type(/^In effect until/, "");
    const save = screen.getByRole("button", { name: "Save" });
    fireEvent.click(save);
    fireEvent.click(save);
    await waitFor(() => expect(api.apiGet).toHaveBeenCalledTimes(2));
    expect(api.apiPost.mock.calls).toEqual([
      ["/intelligence/configuration", { kind: "team_cost", values: { amount: 50000 }, effective_from: "2026-04-01", effective_to: null }],
    ]);
  });

  it("keeps what was typed when the server refuses it", async () => {
    api.apiPost.mockRejectedValue({ status: 422, detail: { detail: "These dates overlap another item." } });
    render(<ConfigurationView source={configurationSource} />);
    fireEvent.click(await screen.findByRole("button", { name: "Add Recruitment team cost" }));
    type(/^Amount/, "50000");
    type(/^In effect from/, "2026-04-01");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(toast).toHaveBeenCalledWith(expect.objectContaining({ description: "These dates overlap another item." })));
    expect((screen.getByLabelText(/^Amount/) as HTMLInputElement).value).toBe("50000");
  });

  it("ends an item on a day it was in effect", async () => {
    render(<ConfigurationView source={configurationSource} />);
    fireEvent.click(await screen.findByRole("button", { name: "End INR 900 a check" }));
    type(/^Last day in effect/, "2025-06-01");
    fireEvent.click(screen.getByRole("button", { name: "End item" }));
    expect(screen.getByText("The last day cannot be before the item started.")).toBeTruthy();
    type(/^Last day in effect/, "2026-12-31");
    fireEvent.click(screen.getByRole("button", { name: "End item" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/intelligence/configuration/now/end", { effective_to: "2026-12-31" }));
  });

  it("says a failed read failed", async () => {
    api.apiGet.mockRejectedValue(new Error("Offline"));
    render(<ConfigurationView source={configurationSource} />);
    expect(await screen.findByText("The configuration could not be loaded")).toBeTruthy();
  });
});

describe("recruitment expenses", () => {
  const expenses: Expenses = {
    fields: [],
    items: [
      { id: "e1", kind: "actual", kind_label: "Actual", category_label: "Agency fee", amount_display: "INR 500", spent_on: "2026-12-01", description: null, vendor: "Acme", evidence_reference: "INV-1", job_title: "Analyst", created_by_name: null, voided_at: null, void_reason: null },
      { id: "e2", kind: "actual", kind_label: "Actual", category_label: "Portal", amount_display: "INR 9", spent_on: "2026-12-01", description: null, vendor: "Acme", evidence_reference: "INV-1", job_title: null, created_by_name: null, voided_at: "2026-12-03", void_reason: "Entered twice" },
    ],
  };
  it("voids with a reason and never edits", async () => {
    api.apiGet.mockResolvedValue(expenses);
    render(<ExpensesView source={expenseSource} />);
    fireEvent.click(await screen.findByRole("button", { name: "Void INR 500, Agency fee" }));
    fireEvent.click(screen.getByRole("button", { name: "Void expense" }));
    expect(screen.getByText("Give a reason.")).toBeTruthy();
    type(/^Reason/, " Wrong job ");
    fireEvent.click(screen.getByRole("button", { name: "Void expense" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/intelligence/expenses/e1/void", { reason: "Wrong job" }));
    expect(screen.getByText("Voided 3 Dec 2026: Entered twice")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Void INR 9/ })).toBeNull();
  });
});

describe("recording an expense", () => {
  it("lets an optional choice be taken back, and sends what was typed", async () => {
    api.apiGet.mockResolvedValue({ fields: [
      { key: "amount", label: "Amount", type: "money", required: true },
      { key: "job_id", label: "Job", type: "select", required: false, options: [{ value: "j1", label: "Analyst" }] },
    ], items: [] });
    render(<ExpensesView source={expenseSource} />);
    fireEvent.click(await screen.findByRole("button", { name: "Record an expense" }));
    const job = () => screen.getByLabelText("Job", { selector: "select" });
    fireEvent.change(job(), { target: { value: "j1" } });
    fireEvent.change(job(), { target: { value: "__none" } });
    type(/^Amount/, "250.50");
    fireEvent.click(screen.getByRole("button", { name: "Save expense" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/intelligence/expenses", { amount: 250.5, job_id: null }));
  });
});

describe("a job's requisition", () => {
  const view: RequisitionView = {
    requisition: { positions: 3, priority: "Urgent", demand_type: "new", planned_channels: ["referral"], agency_involved: null, bgv_cost: 1200 },
    slots: [
      { id: "s1", number: 1, status: "filled", reason: null, changed_at: "2026-12-01" },
      { id: "s2", number: 2, status: "open", reason: null, changed_at: null },
      { id: "s3", number: 3, status: "cancelled", reason: "Budget cut", changed_at: "2026-12-02" },
    ],
    approved_at: "2026-10-05T09:00:00Z",
    can_enter_approval_date: false,
    ...STANDARD_OPTIONS,
    priorities: ["Urgent", "Normal"],
    changes: [{ field_label: "Job reopened", from: null, to: null, reason: "The posting was renewed", material: false, changed_by_name: null, changed_at: "2026-12-05" }, { field_label: "Number of positions", from: "2", to: "3", reason: "New client", material: true, changed_by_name: "Asha", changed_at: "2026-11-01" }],
    completeness: { completed: 5, total: 6, missing: ["Business unit"] },
    currency: "INR",
    can_edit: true,
  };

  it("shows each position on its own, and what changed since approval", async () => {
    api.apiGet.mockResolvedValue(view);
    render(<RequisitionPanel jobId="j1" />);
    expect(await screen.findByText("3 approved, 1 filled, 1 open, 1 cancelled or closed.")).toBeTruthy();
    expect(screen.getByText(/Cancelled since 2 Dec 2026. Budget cut/)).toBeTruthy();
    expect(screen.getByText(/Missing: Business unit/)).toBeTruthy();
    expect(screen.getByText(/2 to 3. New client/)).toBeTruthy();
    expect(screen.getByText(/The posting was renewed/).textContent).toBe("Job reopened. The posting was renewed5 Dec 2026");
    expect(screen.getByText("Employee referral")).toBeTruthy();
    expect(screen.getByText("INR 1,200")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Cancel position 1" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Close unfilled, position 2" }));
    type(/^Reason/, "Role merged");
    fireEvent.click(screen.getByRole("button", { name: "Close position" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/intelligence/jobs/j1/slots/s2/close", { reason: "Role merged" }));
    await waitFor(() => expect(api.apiGet).toHaveBeenCalledTimes(2));
  });

  it("asks why the number of positions changed after approval", async () => {
    api.apiGet.mockResolvedValue(view);
    api.apiPut.mockResolvedValue({ ...view, requisition: { ...view.requisition, positions: 4 } });
    render(<RequisitionPanel jobId="j1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit requisition" }));
    expect((screen.getByRole("button", { name: "Save requisition" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByLabelText(/^Approval date/)).toBeNull();
    type(/^Number of positions/, "4");
    fireEvent.click(screen.getByRole("button", { name: "Save requisition" }));
    expect(screen.getByText("Say why the number of positions changed after approval.")).toBeTruthy();
    expect(api.apiPut).not.toHaveBeenCalled();
    type(/^Reason for the change/, "Second team");
    fireEvent.click(screen.getByRole("button", { name: "Save requisition" }));
    await waitFor(() => expect(api.apiPut).toHaveBeenCalledWith("/intelligence/jobs/j1/requisition", expect.objectContaining({ positions: 4, change_reason: "Second team", bgv_cost: 1200 })));
    expect(await screen.findByRole("button", { name: "Edit requisition" })).toBeTruthy();
  });

  it("is only read by somebody who may not change it", async () => {
    api.apiGet.mockResolvedValue({ ...view, can_edit: false });
    render(<RequisitionPanel jobId="j1" />);
    await screen.findByText(/3 approved/);
    expect(within(screen.getByRole("region", { name: "Requisition" })).queryAllByRole("button")).toEqual([]);
  });

  it("starts from the usual answers, and asks the approval day, for an older job with nothing stated", async () => {
    api.apiGet.mockResolvedValue({ ...view, requisition: { positions: null, planned_channels: [] }, slots: [], changes: [], can_enter_approval_date: true });
    render(<RequisitionPanel jobId="j1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit requisition" }));
    expect((screen.getByLabelText(/^Number of positions/) as HTMLInputElement).value).toBe("1");
    expect(screen.getByLabelText(/^Approval date/)).toBeTruthy();
    api.apiPut.mockResolvedValue(view);
    choosePriority("Urgent");
    fireEvent.click(screen.getByRole("button", { name: "Save requisition" }));
    // Stating a count for the first time is not a change that needs a reason.
    await waitFor(() => expect(api.apiPut).toHaveBeenCalledWith("/intelligence/jobs/j1/requisition", expect.objectContaining({ positions: 1, change_reason: null })));
  });

  it("says it could not be loaded, and tries again", async () => {
    api.apiGet.mockRejectedValueOnce(new Error("Offline")).mockResolvedValue(view);
    render(<RequisitionPanel jobId="j1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/3 approved/)).toBeTruthy();
  });
});
