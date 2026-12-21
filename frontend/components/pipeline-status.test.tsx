// @vitest-environment jsdom
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { cleanup } from "@testing-library/react";

import { PipelineFunnel, StatusActions } from "./pipeline-status";

const apiPost = vi.fn(async (): Promise<unknown> => ({ stage_label: "Shortlisted", email_queued: true }));
const toast = vi.fn();
const permissions = vi.hoisted(() => ({ manages: true }));
const apiGet = vi.fn();
vi.mock("@/lib/api", () => ({
  apiPost: (...args: unknown[]) => apiPost(...(args as [])),
  apiGet: (...args: unknown[]) => apiGet(...args),
}));
vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => ({ can: () => permissions.manages }) }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));
vi.mock("@/components/ui/select", async () => (await import("./intelligence/select-mock")).selectMock);

const props = { linkId: "l1", allowed: [], candidateName: "Priya" };
const options = [{ status: "hold" as const, label: "On hold" }];

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(() => {
  cleanup();
  apiPost.mockClear();
  toast.mockClear();
  permissions.manages = true;
});

describe("PipelineFunnel", () => {
  const PIPELINE = { total: 3, stages: [{ status: "applied", label: "Applied", count: 3 }] };

  it("says a failed read failed, with a retry, and never shows it as nobody", async () => {
    apiGet.mockRejectedValueOnce(new Error("Service unavailable"));
    render(<PipelineFunnel jobId="j1" />);
    expect((await screen.findByRole("alert")).textContent).toContain("Service unavailable");
    apiGet.mockResolvedValueOnce(PIPELINE);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Pipeline, 3 candidates")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("stays away for a job with nobody, and for somebody who may not see it", async () => {
    apiGet.mockResolvedValueOnce({ total: 0, stages: [] });
    const { container } = render(<PipelineFunnel jobId="j1" />);
    await act(async () => {});
    expect(container.textContent).toBe("");
    cleanup();
    apiGet.mockRejectedValueOnce(Object.assign(new Error("Not permitted"), { status: 403 }));
    const refused = render(<PipelineFunnel jobId="j1" />);
    await act(async () => {});
    expect(refused.container.textContent).toBe("");
  });
});

describe("StatusActions", () => {
  it("offers only the moves this person may make on this job", () => {
    render(
      <StatusActions
        {...props}
        status="assessment_completed"
        options={options}
        canMoveTo={(stage) => stage === "shortlisted"}
      />
    );
    expect(screen.getByRole("button", { name: "Shortlist" })).toBeTruthy();
    cleanup();
    render(<StatusActions {...props} status="assessment_completed" options={options} canMoveTo={() => false} />);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("offers Shortlist after a completed assessment, the only way forward", async () => {
    render(<StatusActions {...props} status="assessment_completed" options={options} />);
    fireEvent.click(screen.getByRole("button", { name: "Shortlist" }));
    await waitFor(() =>
      expect(apiPost).toHaveBeenCalledWith("/pipeline/applications/l1/change-status", {
        status: "shortlisted",
        remarks: null,
      }),
    );
  });

  it("does not offer it before the assessment is done", () => {
    render(<StatusActions {...props} status="applied" options={options} />);
    expect(screen.queryByRole("button", { name: "Shortlist" })).toBeNull();
  });
});

describe("an offer's outcome", () => {
  const joined = [{ status: "joined" as const, label: "Joined" }];
  const open = (onChanged = vi.fn()) => {
    render(<StatusActions {...props} status="offer_extended" options={joined} onChanged={onChanged} />);
    fireEvent.click(screen.getByRole("button", { name: "Offer outcome" }));
    return onChanged;
  };

  it("is recorded with its day, once however often it is clicked", async () => {
    const onChanged = open();
    fireEvent.change(screen.getByLabelText(/^What happened/, { selector: "select" }), { target: { value: "declined" } });
    fireEvent.change(screen.getByLabelText(/^Declined on/), { target: { value: "2026-01-05" } });
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Took another role" } });
    const save = screen.getByRole("button", { name: "Record outcome" });
    fireEvent.click(save);
    fireEvent.click(save);
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(apiPost.mock.calls).toEqual([
      ["/intelligence/applications/l1/offer", { event: "declined", on: "2026-01-05", reason: "Took another role" }],
    ]);
  });

  it("needs a day, and not one still to come", () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: "Record outcome" }));
    expect(screen.getByRole("alert").textContent).toBe("Choose the day.");
    fireEvent.change(screen.getByLabelText(/^Accepted on/), { target: { value: "2999-01-01" } });
    fireEvent.click(screen.getByRole("button", { name: "Record outcome" }));
    expect(screen.getByRole("alert").textContent).toBe("This day has not come yet.");
    expect(apiPost).not.toHaveBeenCalled();
  });

  it("keeps the form open with the server's own reason when it is refused", async () => {
    apiPost.mockRejectedValueOnce({ status: 409, detail: { detail: "This offer was already declined." } });
    const onChanged = open();
    fireEvent.change(screen.getByLabelText(/^Accepted on/), { target: { value: "2026-01-05" } });
    fireEvent.click(screen.getByRole("button", { name: "Record outcome" }));
    await waitFor(() => expect(toast).toHaveBeenCalledWith(expect.objectContaining({ description: "This offer was already declined." })));
    expect(screen.getByRole("dialog")).toBeTruthy();
    expect(onChanged).not.toHaveBeenCalled();
  });

  it("asks for the joining day when Joined is chosen from the menu", async () => {
    render(<StatusActions {...props} status="offer_extended" options={joined} />);
    const trigger = screen.getByRole("button", { name: "Move to" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
    fireEvent.click(await screen.findByRole("menuitem", { name: "Joined" }));
    expect(await screen.findByLabelText(/^Joined on/)).toBeTruthy();
    expect(apiPost).not.toHaveBeenCalled();
  });

  it("lets only HR record that a joiner left", async () => {
    render(<StatusActions {...props} status="joined" options={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Record exit" }));
    fireEvent.change(screen.getByLabelText(/^Last working day/), { target: { value: "2026-02-01" } });
    fireEvent.change(screen.getByLabelText(/^Where this is recorded/), { target: { value: "HR system" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Record exit" }));
    await waitFor(() => expect(apiPost).toHaveBeenCalledWith("/intelligence/applications/l1/outcome", { exited_on: "2026-02-01", source: "HR system" }));
    cleanup();
    permissions.manages = false;
    render(<StatusActions {...props} status="joined" options={[]} />);
    expect(screen.getByText("Hired")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
