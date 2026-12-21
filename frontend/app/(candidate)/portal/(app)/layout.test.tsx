// @vitest-environment jsdom
//
// The Updates badge follows the reading: opening the Updates page marks the
// feed read, and the badge beside it says so without a reload.

import { act, cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => api);
vi.mock("@/components/app-shell", () => ({
  AppShell: ({ nav, children }: { nav: { label: string; badge?: number }[]; children: ReactNode }) => (
    <>
      <p data-testid="badge">{nav.find((item) => item.label === "Updates")?.badge}</p>
      {children}
    </>
  ),
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

import PortalLayout from "./layout";
import UpdatesPage from "./updates/page";

const FEED = {
  updates: [
    {
      id: "u1", kind: "invited", title: "You are invited", body: "Sit the assessment.", link_path: null,
      job_title: null, company_name: null, emailed: false, read_at: null, unread: true,
      created_at: "2026-12-20T10:00:00Z",
    },
  ],
  unread_count: 1, total: 1, page: 1, page_size: 20, has_next: false,
};
const badge = () => screen.getByTestId("badge").textContent;

/** The first count, answered when the test says so. */
let countArrives: (count: number) => void;
function serve() {
  api.apiGet.mockImplementation((path: string) => {
    if (path === "/portal/updates/summary") {
      return new Promise((resolve) => (countArrives = (unread_count) => resolve({ unread_count })));
    }
    if (path.startsWith("/portal/updates?")) return Promise.resolve(FEED);
    return Promise.resolve({ unread_count: 0 });
  });
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("the Updates badge", () => {
  it("clears when the page marks the feed read, and a late first count does not bring it back", async () => {
    serve();
    let marked: (body: { unread_count: number }) => void = () => {};
    api.apiPost.mockReturnValue(new Promise((resolve) => (marked = resolve)));
    render(<PortalLayout><UpdatesPage /></PortalLayout>);
    await screen.findByText("You are invited");
    await act(async () => countArrives(1));
    expect(badge()).toBe("1");
    await act(async () => marked({ unread_count: 0 }));
    expect(badge()).toBe("0");
    // The rows that were new still read as new for this visit.
    expect(screen.getByText("(unread)")).toBeTruthy();
    cleanup();

    api.apiPost.mockResolvedValue({ unread_count: 0 });
    render(<PortalLayout><UpdatesPage /></PortalLayout>);
    await screen.findByText("You are invited");
    await act(async () => countArrives(1));
    expect(badge()).toBe("0");
  });

  it("keeps its count when the feed could not be marked read", async () => {
    serve();
    api.apiPost.mockRejectedValue(new Error("Service unavailable"));
    render(<PortalLayout><UpdatesPage /></PortalLayout>);
    await screen.findByText("You are invited");
    await act(async () => countArrives(1));
    expect(badge()).toBe("1");
  });
});
