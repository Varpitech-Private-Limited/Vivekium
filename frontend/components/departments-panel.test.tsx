// @vitest-environment jsdom
//
// Departments are set up here and nowhere else (W-55): added, renamed and
// removed by a holder of `manage_departments`, read by everybody else. A
// refusal is the server's own sentence.

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import type { StaffMember } from "@/lib/types";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
}));
const held = vi.hoisted(() => ({ manage: true }));
vi.mock("@/lib/api", () => api);
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: () => held.manage }),
}));

import { DepartmentsPanel } from "./departments-panel";

const FINANCE = { id: "d1", name: "Finance", is_active: true };
const HEAD = {
  id: "u1",
  email: "ravi@example.com",
  full_name: "Ravi",
  role: "functional_head",
  role_title: "CFO",
  status: "active",
  department_id: "d1",
} as StaffMember;

beforeEach(() => {
  held.manage = true;
  for (const call of Object.values(api)) call.mockReset();
  api.apiGet.mockResolvedValue([FINANCE]);
});
afterEach(cleanup);

it("lists each department with who heads it, and adds one", async () => {
  api.apiPost.mockResolvedValue({ id: "d2", name: "Engineering", is_active: true });
  render(<DepartmentsPanel staff={[HEAD]} onRenamed={() => undefined} />);
  expect(await screen.findByText("Finance")).toBeTruthy();
  expect(screen.getByText("Ravi")).toBeTruthy();

  fireEvent.change(screen.getByLabelText("New department name"), {
    target: { value: " Engineering " },
  });
  fireEvent.click(screen.getByRole("button", { name: "Add department" }));
  expect(await screen.findByText("Engineering")).toBeTruthy();
  expect(api.apiPost).toHaveBeenCalledWith("/companies/departments", { name: "Engineering" });
  expect(screen.getByText("No department head yet")).toBeTruthy();
});

it("renames one and has the team read again", async () => {
  const onRenamed = vi.fn();
  api.apiPut.mockResolvedValue({ ...FINANCE, name: "Finance and Legal" });
  render(<DepartmentsPanel staff={[]} onRenamed={onRenamed} />);
  fireEvent.click(await screen.findByRole("button", { name: "Rename Finance" }));
  fireEvent.change(screen.getByLabelText("New name for Finance"), {
    target: { value: "Finance and Legal" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("Finance and Legal")).toBeTruthy();
  await waitFor(() => expect(onRenamed).toHaveBeenCalled());
});

it("shows the server's reason when a department cannot be removed", async () => {
  api.apiDelete.mockRejectedValue(new Error("Ravi heads Finance. Move them first."));
  render(<DepartmentsPanel staff={[HEAD]} onRenamed={() => undefined} />);
  fireEvent.click(await screen.findByRole("button", { name: "Remove Finance" }));
  fireEvent.click(await screen.findByRole("button", { name: "Remove" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Ravi heads Finance. Move them first."
  );
  expect(screen.getByText("Finance")).toBeTruthy();
});

it("is a list to read for anybody else", async () => {
  held.manage = false;
  render(<DepartmentsPanel staff={[]} onRenamed={() => undefined} />);
  expect(await screen.findByText("Finance")).toBeTruthy();
  expect(screen.queryAllByRole("button")).toHaveLength(0);
});
