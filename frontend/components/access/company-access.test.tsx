// @vitest-environment jsdom
//
// The company's own rules: role limits, and which steps need approval.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPut: vi.fn(),
  apiPost: vi.fn(),
  apiPatch: vi.fn(),
  apiDelete: vi.fn(),
}));
vi.mock("@/lib/api", () => api);

import { companyAccessClient } from "@/lib/job-access-client";
import { ApprovalPolicyCard, RoleLimitsCard } from "./company-access";

const capability = (code: string, label: string, denied: boolean, allowed_by_product = true) => ({
  code,
  label,
  group: "Job",
  allowed_by_product,
  denied,
});
const ROLES = [
  {
    role: "recruiter",
    label: "Recruiter",
    can_edit: true,
    capabilities: [
      capability("publish_job", "Publish the job", false),
      capability("delete_job", "Archive the job", true),
      capability("manage_staff", "Manage staff", false, false),
    ],
  },
  { role: "ceo", label: "CEO", can_edit: false, capabilities: [capability("view_all_jobs", "View every job", false)] },
];
const POLICY = {
  requisition_approval_required: false,
  framework_approval_required: false,
  decision_approval_required: true,
  requester_may_approve: false,
};

beforeEach(() => {
  for (const call of Object.values(api)) call.mockReset();
  api.apiGet.mockImplementation(async (path: string) =>
    path.endsWith("/ceilings") ? { roles: ROLES } : POLICY
  );
});
afterEach(cleanup);

const toggle = (name: string) => screen.getByRole("switch", { name }) as HTMLButtonElement;
const checked = (name: string) => toggle(name).getAttribute("aria-checked");

it("sends every permission switched off for the role, and locks what the product never gives", async () => {
  api.apiPut.mockResolvedValue({});
  render(<RoleLimitsCard client={companyAccessClient} />);
  await screen.findByRole("switch", { name: "Publish the job" });
  expect(checked("Archive the job")).toBe("false");
  expect(toggle("Manage staff").disabled).toBe(true);
  expect(checked("Manage staff")).toBe("false");
  expect(screen.getByText("Vivekium never gives this to the Recruiter role.")).toBeTruthy();
  const save = screen.getByRole("button", { name: "Save limits" }) as HTMLButtonElement;
  expect(save.disabled).toBe(true);
  fireEvent.click(toggle("Publish the job"));
  fireEvent.click(save);
  await waitFor(() =>
    expect(api.apiPut).toHaveBeenCalledWith("/companies/me/access/ceilings", {
      role: "recruiter",
      denied: ["publish_job", "delete_job"],
    })
  );
  expect(await screen.findByText(/Limits for Recruiter are saved/)).toBeTruthy();
});

it("never carries one role's unsaved switches to another", async () => {
  render(<RoleLimitsCard client={companyAccessClient} />);
  fireEvent.click(await screen.findByRole("switch", { name: "Publish the job" }));
  fireEvent.change(screen.getByLabelText("Role"), { target: { value: "ceo" } });
  expect(checked("View every job")).toBe("true");
  // Somebody else sets this role's limits: read, not changed.
  expect(toggle("View every job").disabled).toBe(true);
  expect(screen.getByText("You have read-only access")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Role"), { target: { value: "recruiter" } });
  expect(checked("Publish the job")).toBe("true");
});

it("saves an approval rule as it is switched, and leaves it as it was when refused", async () => {
  render(<ApprovalPolicyCard client={companyAccessClient} />);
  const name = "A job needs approval before it is published";
  await screen.findByRole("switch", { name });
  expect(screen.getAllByRole("switch")).toHaveLength(4);
  api.apiPut.mockRejectedValueOnce(new Error("This is not part of your access."));
  fireEvent.click(toggle(name));
  expect(await screen.findByText("This is not part of your access.")).toBeTruthy();
  expect(checked(name)).toBe("false");
  api.apiPut.mockImplementation(async (_: string, body: unknown) => body);
  fireEvent.click(toggle(name));
  await waitFor(() => expect(checked(name)).toBe("true"));
  expect(api.apiPut).toHaveBeenLastCalledWith("/companies/me/access/policy", {
    ...POLICY,
    requisition_approval_required: true,
  });
});
