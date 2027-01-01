// @vitest-environment jsdom
//
// The Jobs page lists every job of the company, not the newest hundred.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => http);
vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => ({ can: () => false }) }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/components/app-shell", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
// Only what this page asks of each link: next/link keeps it out of the HTML.
vi.mock("next/link", () => ({
  default: ({ href, prefetch, children }: { href: string; prefetch?: boolean; children: React.ReactNode }) => (
    <a href={href} data-prefetch={String(prefetch)}>{children}</a>
  ),
}));

import OrgJobsPage from "./page";

afterEach(cleanup);

it("shows a job older than the server's first page", async () => {
  const jobs = Array.from({ length: 201 }, (_, n) => ({ id: `job-${n}`, title: `Role ${n}`, status: "active" }));
  http.apiGet.mockImplementation(async (path: string) => {
    const query = new URL(path, "http://api.test").searchParams;
    const skip = Number(query.get("skip") ?? 0);
    return jobs.slice(skip, skip + Number(query.get("limit") ?? 100));
  });
  render(<OrgJobsPage />);
  expect((await screen.findAllByText("Role 200", {}, { timeout: 10_000 })).length).toBeGreaterThan(0);
});

it("does not download the page of every job in the list", async () => {
  http.apiGet.mockResolvedValue([{ id: "job-1", title: "Backend Engineer", status: "active" }]);
  render(<OrgJobsPage />);
  const rows = await screen.findAllByRole("link", { name: "Backend Engineer" });
  expect(rows.map((row) => row.getAttribute("data-prefetch"))).toEqual(["false", "false"]);
});
