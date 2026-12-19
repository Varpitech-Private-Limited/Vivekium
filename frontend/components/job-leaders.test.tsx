// @vitest-environment jsdom
//
// The Leaders tab: who was asked and where they are, both sides of a
// disagreement, and a Confirm that stays shut until the server has nothing
// missing and says what it does before it does it.

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPatch: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
}));
const granted = vi.hoisted(() => ({ all: true }));
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => {
  const toast = vi.fn();
  return { useToast: () => ({ toast }) };
});
vi.mock("@/components/app-shell", () => ({ PageHeader: () => null }));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: () => granted.all, loading: false, capabilities: [] }),
}));

import { JobLeadersPanel, type JobLeaders, type LeaderInvite } from "./job-leaders";

function invite(overrides: Partial<LeaderInvite> = {}): LeaderInvite {
  return {
    id: "i1",
    leader_type: "ceo",
    leader_type_label: "CEO",
    name: "John Doe",
    email: "john@example.com",
    status: "submitted",
    due_at: "2026-12-30T12:00:00Z",
    submitted_at: "2026-12-20T09:00:00Z",
    last_reminded_at: null,
    ...overrides,
  };
}

const SAID = [
  { name: "John Doe", leader_type_label: "CEO", text: "Cut the backlog: to 10 breaks" },
  { name: "Jane Roe", leader_type_label: "Functional Head", text: "Cut the backlog: to 50 breaks" },
];

function leaders(overrides: Partial<JobLeaders["brief"]> = {}, invites = [invite()]): JobLeaders {
  return {
    invites,
    brief: {
      version: 3,
      topics: [
        {
          topic: "expected_results",
          label: "Expected results",
          text: "Cut the backlog: to 10 breaks",
          edited: false,
          required: true,
          said: SAID,
          not_used: [],
        },
      ],
      conflicts: [],
      missing: [],
      confirmed: false,
      confirmed_at: null,
      confirmed_by: null,
      note: null,
      ...overrides,
    },
  };
}

const CONFLICT = { topic: "expected_results", label: "Expected results", kind: "different_target", statements: SAID };
const confirmButton = () => screen.getByRole<HTMLButtonElement>("button", { name: "Confirm the role" });

beforeEach(() => {
  granted.all = true;
  Object.values(api).forEach((mock) => mock.mockReset());
  api.apiGet.mockResolvedValue(leaders());
});
afterEach(cleanup);

describe("the Leaders tab", () => {
  it("invites a leader and shows every seat with its state", async () => {
    api.apiGet.mockResolvedValue(leaders({}, []));
    api.apiPost.mockResolvedValue(
      leaders({}, [
        invite({ id: "a", name: "Ann", status: "invited", submitted_at: null }),
        invite({ id: "b", name: "Ben", status: "opened", submitted_at: null }),
        invite({ id: "c", name: "Cat", status: "overdue", submitted_at: null }),
        invite({ id: "d", name: "Dev" }),
        invite({ id: "e", name: "Eve", status: "revoked" }),
      ])
    );
    render(<JobLeadersPanel jobId="job-1" />);
    await screen.findByText("No leader is invited");
    fireEvent.change(screen.getByLabelText(/^Leader/), { target: { value: "ceo" } });
    fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: "Ann " } });
    fireEvent.change(screen.getByLabelText(/^Work email/), { target: { value: "ann@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Invite leader" }));
    const list = await screen.findByRole("list", { name: "Invited leaders" });
    expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/leaders", {
      leader_type: "ceo",
      name: "Ann",
      email: "ann@example.com",
    });
    for (const word of ["Invited", "Opened", "Overdue", "Submitted", "Withdrawn"]) {
      expect(within(list).getByText(word)).toBeTruthy();
    }
    expect(screen.queryByRole("button", { name: "Resend the link to Eve" })).toBeNull();
  });

  it("saves a typed due date once, on leaving the field", async () => {
    const open = leaders({}, [invite({ status: "opened", submitted_at: null })]);
    api.apiGet.mockResolvedValue(open);
    api.apiPatch.mockResolvedValue(open);
    render(<JobLeadersPanel jobId="job-1" />);
    const field = await screen.findByLabelText(/^Due date for/);
    fireEvent.change(field, { target: { value: "0002-01-05" } });
    fireEvent.change(field, { target: { value: "2027-01-05" } });
    expect(api.apiPatch).not.toHaveBeenCalled();
    fireEvent.blur(field);
    await waitFor(() => expect(api.apiPatch).toHaveBeenCalledTimes(1));
    expect(api.apiPatch.mock.calls[0][1]).toEqual({
      due_at: new Date("2027-01-05T23:59:59").toISOString(),
    });
  });

  it("resends at once, and withdraws only after a confirmation", async () => {
    api.apiPost.mockResolvedValue(leaders());
    render(<JobLeadersPanel jobId="job-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Resend the link to John Doe" }));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/leaders/i1/resend")
    );
    const withdraw = await screen.findByRole<HTMLButtonElement>("button", {
      name: "Withdraw the invitation to John Doe",
    });
    await waitFor(() => expect(withdraw.disabled).toBe(false));
    fireEvent.click(withdraw);
    expect(api.apiPost).toHaveBeenCalledTimes(1);
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Withdraw" })
    );
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenLastCalledWith("/jobs/job-1/leaders/i1/revoke")
    );
  });

  it("puts a disagreement side by side and saves what the company decides", async () => {
    const disputed = leaders({
      conflicts: [CONFLICT],
      missing: ["settle the disagreement on: Expected results"],
    });
    disputed.brief.topics[0].text = "";
    api.apiGet.mockResolvedValue(disputed);
    api.apiPut.mockResolvedValue(leaders({ version: 4 }));
    render(<JobLeadersPanel jobId="job-1" />);
    const group = await screen.findByRole("group", { name: "Disagreement on Expected results" });
    for (const said of SAID) expect(within(group).getByText(said.text)).toBeTruthy();
    expect(screen.getByRole<HTMLTextAreaElement>("textbox", { name: /Expected results/ }).value).toBe("");
    expect(confirmButton().disabled).toBe(true);
    expect(screen.getByText("settle the disagreement on: Expected results")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Use John Doe's answer on Expected results" }));
    fireEvent.click(screen.getByRole("button", { name: "Save brief" }));
    await waitFor(() =>
      expect(api.apiPut).toHaveBeenCalledWith("/jobs/job-1/role-brief", {
        version: 3,
        topics: { expected_results: SAID[0].text },
      })
    );
    await waitFor(() => expect(confirmButton().disabled).toBe(false));
  });

  it("explains the gate before it confirms, then tells the page", async () => {
    const onConfirmed = vi.fn();
    api.apiPost.mockResolvedValue(
      leaders({ confirmed: true, confirmed_by: "Jane Roe", confirmed_at: "2026-12-21T09:00:00Z" })
    );
    render(<JobLeadersPanel jobId="job-1" onConfirmed={onConfirmed} />);
    await screen.findByText("Set the results");
    fireEvent.click(confirmButton());
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog.textContent).toContain("Nothing about this job reaches candidates before you confirm");
    expect(api.apiPost).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Confirm the role" }));
    await screen.findByText(/Jane Roe confirmed this role/);
    expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/role-brief/confirm", { version: 3 });
    expect(onConfirmed).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("shows the server's refusal and a way to read the latest answers", async () => {
    api.apiPost.mockRejectedValue(new Error("The brief changed while you were reading it."));
    render(<JobLeadersPanel jobId="job-1" />);
    await screen.findByText("Set the results");
    fireEvent.click(confirmButton());
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Confirm the role" })
    );
    await screen.findByText("The brief changed while you were reading it.");
    fireEvent.click(screen.getByRole("button", { name: "Read the latest answers" }));
    await waitFor(() => expect(api.apiGet).toHaveBeenCalledTimes(2));
  });

  it("is read-only for somebody who may only read it", async () => {
    granted.all = false;
    render(<JobLeadersPanel jobId="job-1" />);
    await screen.findByText("Set the results");
    expect(screen.getAllByTestId("read-only-notice")).toHaveLength(2);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("offers a retry when the leaders could not be loaded", async () => {
    api.apiGet.mockRejectedValueOnce(new Error("We couldn't reach the server."));
    render(<JobLeadersPanel jobId="job-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    await screen.findByText("Set the results");
  });
});
