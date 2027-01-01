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
