// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
  ApiError: class extends Error {
    constructor(public status: number) {
      super("refused");
    }
  },
}));
vi.mock("@/lib/api", () => api);

const session = vi.hoisted(() => ({
  granted: new Set<string>(),
  user: { id: "owner", role: "client" },
  logout: vi.fn(),
}));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: (name: string) => session.granted.has(name) }),
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ user: session.user, logout: session.logout }),
}));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title, actions }: { title: string; actions?: React.ReactNode }) => (
    <header>
      <h1>{title}</h1>
      {actions}
    </header>
  ),
}));

import StaffPage from "./page";

const MEMBER = {
  id: "r1",
  email: "john.doe@example.com",
  full_name: "John Doe",
  role: "recruiter",
  status: "active",
  can_manage: true,
  reports_to_id: "owner",
};
const CHART = [
  {
    id: "owner",
    name: "Jane Roe",
    role: "client",
    role_label: "Company Owner",
    title: "Company Owner",
    reports: [
      { id: "r1", name: "John Doe", role: "recruiter", role_label: "Recruiter", title: "Recruiter", reports: [] },
    ],
  },
  { id: "md", name: "Sam Poe", role: "md", role_label: "MD", title: "MD", reports: [] },
];
const AUDIT = {
  has_more: false,
  entries: [
    {
      id: "a1",
      at: "2026-12-19T10:00:00Z",
      action: "staff_role_changed",
      summary: "Role changed from Interviewer to Recruiter",
      actor_name: "Jane Roe",
      target_name: "John Doe",
    },
  ],
};

let chartAnswer: () => Promise<unknown>;

beforeEach(() => {
  session.granted = new Set(["view_staff", "manage_staff", "transfer_ownership", "view_staff_audit"]);
  chartAnswer = () => Promise.resolve(CHART);
  api.apiGet.mockImplementation((path: string) => {
    if (path.endsWith("/org-chart")) return chartAnswer();
    if (path.includes("/audit")) return Promise.resolve(AUDIT);
    if (path.endsWith("/departments")) return Promise.resolve([]);
    return Promise.resolve([MEMBER]);
  });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

// Radix activates a tab on mousedown, not on click.
async function openTab(name: string) {
  fireEvent.mouseDown(await screen.findByRole("tab", { name }), { button: 0 });
}

describe("the staff page's org chart", () => {
  it("nests each person under their manager and names who has none", async () => {
    render(<StaffPage />);
    await openTab("Org chart");
    const reports = await screen.findByRole("list", { name: "Reports to Jane Roe" });
    expect(within(reports).getByText("John Doe")).toBeTruthy();
    const unplaced = screen.getByRole("list", { name: "No manager set" });
    expect(within(unplaced).getByText("Sam Poe")).toBeTruthy();
    expect(within(unplaced).queryByText("John Doe")).toBeNull();
  });

  it("says when it is empty, and offers a retry when it fails", async () => {
    chartAnswer = () => Promise.reject(new Error("The server did not answer."));
    render(<StaffPage />);
    await openTab("Org chart");
    expect(await screen.findByText("The server did not answer.")).toBeTruthy();
    chartAnswer = () => Promise.resolve([]);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("No one to show yet")).toBeTruthy();
  });
});

describe("ownership and the audit log", () => {
  it("transfers only after the dialog is confirmed, then signs out", async () => {
    api.apiPost.mockResolvedValue({ ...MEMBER, role: "client" });
    render(<StaffPage />);
    fireEvent.click((await screen.findAllByRole("button", { name: "Transfer ownership" }))[0]);
    expect(api.apiPost).not.toHaveBeenCalled();
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Transfer ownership" }));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/companies/me/staff/r1/transfer-ownership")
    );
    await waitFor(() => expect(session.logout).toHaveBeenCalledOnce());
  });

  it("shows the audit log in the server's words", async () => {
    render(<StaffPage />);
    await openTab("Audit log");
    expect(await screen.findByText(/Role changed from Interviewer to Recruiter/)).toBeTruthy();
  });

  it("offers neither without the capability", async () => {
    session.granted = new Set(["view_staff"]);
    render(<StaffPage />);
    expect((await screen.findAllByText("John Doe")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Transfer ownership" })).toBeNull();
    expect(screen.queryByRole("tab", { name: "Audit log" })).toBeNull();
  });
});

describe("the edit form", () => {
  it("leaves the reporting line out of the request when it was not changed", async () => {
    api.apiPut.mockResolvedValue(MEMBER);
    render(<StaffPage />);
    fireEvent.click((await screen.findAllByRole("button", { name: "Edit" }))[0]);
    expect(await screen.findByLabelText("Reports to")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(api.apiPut).toHaveBeenCalled());
    expect(api.apiPut.mock.calls[0][1]).not.toHaveProperty("reports_to_id");
  });

  it("tells somebody without access so, and claims nothing about the team", async () => {
    session.granted = new Set();
    api.apiGet.mockReset();
    api.apiGet.mockRejectedValue(new api.ApiError(403));
    render(<StaffPage />);
    expect(await screen.findByText("The team is not part of your access")).toBeTruthy();
    expect(screen.queryByText("You have read-only access")).toBeNull();
    expect(api.apiGet).not.toHaveBeenCalledWith("/companies/me/staff/org-chart");
  });

  it("keeps the company's own name for a seat when something else changes", async () => {
    const president = { ...MEMBER, role: "ceo", role_title: "Group President" };
    api.apiGet.mockImplementation((path: string) =>
      Promise.resolve(path.endsWith("/org-chart") ? CHART : path.endsWith("/departments") ? [] : [president])
    );
    api.apiPut.mockResolvedValue(president);
    render(<StaffPage />);
    expect((await screen.findAllByText("Group President")).length).toBeGreaterThan(0);
    fireEvent.click(screen.getAllByRole("button", { name: "Edit" })[0]);
    expect(await screen.findByLabelText(/^Role/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(api.apiPut).toHaveBeenCalled());
    expect(api.apiPut.mock.calls[0][1]).toMatchObject({ role: "ceo", role_title: "Group President" });
  });
});
