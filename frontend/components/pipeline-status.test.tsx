// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { cleanup } from "@testing-library/react";

import { StatusActions } from "./pipeline-status";

const apiPost = vi.fn(async () => ({ stage_label: "Shortlisted", email_queued: true }));
vi.mock("@/lib/api", () => ({ apiPost: (...args: unknown[]) => apiPost(...(args as [])) }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));

const props = { linkId: "l1", allowed: [], candidateName: "Priya" };
const options = [{ status: "hold" as const, label: "On hold" }];

afterEach(cleanup);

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
