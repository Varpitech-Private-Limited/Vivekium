// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiPatch: vi.fn(),
  apiDelete: vi.fn(),
}));
vi.mock("@/lib/api", () => api);
const toaster = vi.hoisted(() => ({ toast: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toaster }));

import { ShareDialog } from "./share-dialog";

const member = (user_id: string, name: string, codes: string[]) => ({
  user_id,
  name,
  job_role_label: "Recruiter",
  permissions: codes.map((code) => ({ code, allowed: true })),
});
const onClose = vi.fn();
const show = () =>
  render(
    <ShareDialog jobId="job-1" linkId="link-1" candidateName="Asha Rao" items={["profile", "report"]} onClose={onClose} />
  );

beforeEach(() => {
  onClose.mockReset();
  for (const call of Object.values(api)) call.mockReset();
  api.apiGet.mockResolvedValue({
    members: [member("u1", "Farah Khan", ["view_review_screen", "view_candidate_reports"]), member("u2", "Kiran Das", ["view_review_screen"])],
  });
});
afterEach(cleanup);

it("offers only colleagues who may already see what is shared", async () => {
  api.apiPost.mockResolvedValue(undefined);
  show();
  const colleague = (await screen.findByLabelText(/^Colleague/)) as HTMLSelectElement;
  expect(within(colleague).getAllByRole("option")).toHaveLength(3);
  fireEvent.change(screen.getByLabelText("What to share"), { target: { value: "report" } });
  expect(within(colleague).queryByRole("option", { name: /Kiran Das/ })).toBeNull();
  expect((screen.getByRole("button", { name: "Share" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(colleague, { target: { value: "u1" } });
  fireEvent.click(screen.getByRole("button", { name: "Share" }));
  await waitFor(() =>
    expect(api.apiPost).toHaveBeenCalledWith("/applications/link-1/share", { item: "report", user_id: "u1" })
  );
  await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
});

it("stays open with the server's sentence when it is refused", async () => {
  api.apiPost.mockRejectedValue(new Error("Choose a colleague who may already see this candidate on this job."));
  show();
  fireEvent.change(await screen.findByLabelText(/^Colleague/), { target: { value: "u2" } });
  fireEvent.click(screen.getByRole("button", { name: "Share" }));
  expect(await screen.findByText(/who may already see this candidate on this job\.$/, { selector: "[role=alert] *" })).toBeTruthy();
  expect(onClose).not.toHaveBeenCalled();
});
