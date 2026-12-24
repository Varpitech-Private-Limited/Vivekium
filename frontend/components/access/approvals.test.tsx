// @vitest-environment jsdom
//
// The approvals inbox, and asking for an approval on a job or an application.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Approval } from "@/lib/job-access";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiPatch: vi.fn(),
  apiDelete: vi.fn(),
}));
vi.mock("@/lib/api", () => api);

import { approvalsClient, jobApprovalsClient } from "@/lib/job-access-client";
import { ApprovalsInbox } from "./approvals-inbox";
import { JobApprovalsCard } from "./job-approvals";

const approval = (extra: Partial<Approval> = {}): Approval => ({
  id: "r1",
  workflow_type: "requisition",
  link_id: null,
  mine: true,
  approver_name: "Me Myself",
  reason: null,
  job_id: "job-1",
  job_title: "Data Analyst",
  candidate_name: null,
  requested_by_name: "Arjun Mehta",
  requested_at: "2026-12-20T09:00:00Z",
  due_at: null,
  status: "pending",
  sequence: 1,
  can_decide: true,
  ...extra,
});
const NONE = {
  requisition_approval_required: false,
  framework_approval_required: false,
  decision_approval_required: false,
  requester_may_approve: false,
};

let items: Approval[];
let policy: typeof NONE;
let approvers: { user_id: string; name: string; title: string }[];

beforeEach(() => {
  items = [approval()];
  policy = { ...NONE, requisition_approval_required: true };
  approvers = [
    { user_id: "u2", name: "Kavita Rao", title: "HR Head" },
    { user_id: "u3", name: "Meera Iyer", title: "CEO" },
  ];
  for (const call of Object.values(api)) call.mockReset();
  api.apiPost.mockResolvedValue(undefined);
  api.apiGet.mockImplementation(async (path: string) => {
    if (path.startsWith("/approvals?")) return { items };
    if (path === "/companies/me/access/policy") return policy;
    if (path === "/jobs/job-1/approvers?workflow_type=requisition") return approvers;
    throw new Error(`unexpected ${path}`);
  });
});
afterEach(cleanup);

describe("the inbox", () => {
  const show = () => render(<ApprovalsInbox client={approvalsClient} jobHref={(id) => `/org/jobs/${id}`} />);

  it("approves once, however often it is pressed", async () => {
    let finish: () => void = () => undefined;
    api.apiPost.mockReturnValue(new Promise<void>((resolve) => (finish = resolve)));
    show();
    const approve = await screen.findByRole("button", { name: "Approve: Requisition, Data Analyst" });
    expect(api.apiGet).toHaveBeenCalledWith("/approvals?mine=true");
    expect(screen.getByRole("link", { name: "Data Analyst" }).getAttribute("href")).toBe("/org/jobs/job-1");
    fireEvent.click(approve);
    fireEvent.click(approve);
    expect(api.apiPost).toHaveBeenCalledOnce();
    expect(api.apiPost.mock.calls[0]).toEqual(["/approvals/r1/decide", { decision: "approved" }]);
    items = [approval({ status: "approved" })];
    await act(async () => finish());
    expect(await screen.findByText("Nothing is waiting for you")).toBeTruthy();
    expect(screen.getByRole("region", { name: "Decided" })).toBeTruthy();
  });

  it("returns only with a reason", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Return: Requisition, Data Analyst" }));
    const send = screen.getByRole("button", { name: "Return it" }) as HTMLButtonElement;
    const reason = screen.getByLabelText(/What needs to change/);
    expect(send.disabled).toBe(true);
    fireEvent.change(reason, { target: { value: "   " } });
    expect(send.disabled).toBe(true);
    fireEvent.change(reason, { target: { value: " Add the budget " } });
    fireEvent.click(send);
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/approvals/r1/decide", {
        decision: "returned",
        reason: "Add the budget",
      })
    );
  });

  it("offers no decision before an earlier step", async () => {
    items = [approval({ can_decide: false, sequence: 2 })];
    show();
    expect(await screen.findByText(/An earlier approval has to come first/)).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("keeps what they asked for apart from what waits for them", async () => {
    items = [approval({ mine: false, can_decide: false, approver_name: "Kavita Rao" })];
    show();
    expect(await screen.findByText("Nothing is waiting for you")).toBeTruthy();
    expect(screen.getByRole("region", { name: "Asked for by you" }).textContent).toContain("Approver: Kavita Rao");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("shows why it was refused and what is true now, when somebody decided first", async () => {
    api.apiPost.mockRejectedValue(new Error("This was already decided."));
    show();
    const approve = await screen.findByRole("button", { name: /^Approve/ });
    items = [approval({ status: "cancelled" })];
    fireEvent.click(approve);
    expect(await screen.findByText("This was already decided.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^Approve/ })).toBeNull();
  });

  it("says a failed read is a failure, never that nothing is waiting", async () => {
    api.apiGet.mockRejectedValue(new Error("The server is busy."));
    show();
    expect(await screen.findByText("Your approvals could not be loaded")).toBeTruthy();
    expect(screen.queryByText("Nothing is waiting for you")).toBeNull();
  });
});

describe("approvals on a job", () => {
  const client = jobApprovalsClient("job-1");
  const workflows = ["requisition", "framework"] as const;
  const show = (held = ["edit_job_description", "finalize_role_definition"]) =>
    render(<JobApprovalsCard client={client} workflows={workflows} can={(code) => held.includes(code)} />);

  it("draws nothing when the company asks for none", async () => {
    policy = NONE;
    items = [];
    const { container } = show();
    await waitFor(() => expect(api.apiGet).toHaveBeenCalledTimes(2));
    await act(async () => undefined);
    expect(container.textContent).toBe("");
  });

  it("asks the people chosen, in the order they were ticked", async () => {
    items = [];
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Ask for approval" }));
    expect(screen.queryByRole("region", { name: "Skills and outcomes" })).toBeNull();
    fireEvent.click(await screen.findByRole("checkbox", { name: /Meera Iyer/ }));
    fireEvent.click(screen.getByRole("checkbox", { name: /Kavita Rao/ }));
    expect(screen.getByRole("checkbox", { name: /Kavita Rao, HR Head \(step 2\)/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Send request" }));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/approvals", {
        workflow_type: "requisition",
        approver_user_ids: ["u3", "u2"],
      })
    );
  });

  it("keeps the choice on screen beside the server's refusal", async () => {
    items = [];
    api.apiPost.mockRejectedValue(new Error("Kavita Rao cannot approve this."));
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Ask for approval" }));
    fireEvent.click(await screen.findByRole("checkbox", { name: /Kavita Rao/ }));
    fireEvent.click(screen.getByRole("button", { name: "Send request" }));
    expect(await screen.findByText("Kavita Rao cannot approve this.")).toBeTruthy();
    expect(screen.getByRole("checkbox", { name: /Kavita Rao/ }).getAttribute("aria-checked")).toBe("true");
  });

  it("says what to do when nobody else can approve it", async () => {
    items = [];
    approvers = [];
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Ask for approval" }));
    expect(await screen.findByText(/Nobody else may approve this yet/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Send request" })).toBeNull();
  });

  it("names one application when the decision is about one", async () => {
    // The other is about somebody else on the same job.
    items = [approval({ workflow_type: "hiring_decision", link_id: "link-1", status: "approved" })];
    policy = { ...NONE, decision_approval_required: true };
    const decision = jobApprovalsClient("job-1", "link-9");
    const only = ["hiring_decision"] as const;
    render(<JobApprovalsCard client={decision} workflows={only} can={() => true} />);
    expect(await screen.findByText("Not asked for yet.")).toBeTruthy();
    expect(api.apiGet).toHaveBeenCalledWith("/approvals?mine=false&job_id=job-1");
  });

  it("shows where a request stands, and asks again only after a return", async () => {
    items = [approval({ approver_name: "Kavita Rao" })];
    show();
    const region = await screen.findByRole("region", { name: "Requisition" });
    expect(region.textContent).toContain("Kavita Rao: Waiting");
    expect(screen.queryByRole("button", { name: "Ask for approval" })).toBeNull();
    cleanup();
    items = [approval({ status: "returned", reason: "Add the budget" })];
    show();
    expect(await screen.findByRole("button", { name: "Ask for approval" })).toBeTruthy();
    cleanup();
    items = [...items, approval({ id: "r2", status: "approved", requested_at: "2026-12-21T09:00:00Z" })];
    show();
    const settled = await screen.findByRole("region", { name: "Requisition" });
    expect(within(settled).queryByRole("button")).toBeNull();
  });

  it("lets somebody who may not change the job read the state and no more", async () => {
    items = [];
    show([]);
    expect(await screen.findByText("Not asked for yet.")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
