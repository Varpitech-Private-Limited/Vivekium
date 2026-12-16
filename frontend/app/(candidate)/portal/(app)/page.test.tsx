// @vitest-environment jsdom
//
// The portal's apply dialog shows the job's skills by bucket name when the
// payload carries them (CONTRACT v10, point 2), and no skills section for a
// job whose skills were never saved.

import * as React from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/components/motion", () => ({
  Stagger: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  StaggerItem: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));
// The form is not under test here: it has its own file.
vi.mock("@/components/apply-form", () => ({
  ApplyForm: () => null,
  applicationHref: (id: string | null | undefined) => `/portal/applications?focus=${id ?? ""}`,
}));

import PortalJobsPage from "./page";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const LISTED = { id: "job-1", title: "Data Engineer", company_name: "Acrm Corp" };

function serve(full: Record<string, unknown>) {
  http.apiGet.mockImplementation(async (path: string) => {
    if (path === "/portal/jobs") return { jobs: [LISTED] };
    if (path === "/portal/jobs/job-1") return { ...LISTED, ...full };
    throw new Error(`unexpected read ${path}`);
  });
}

async function openApply() {
  render(<PortalJobsPage />);
  fireEvent.click(await screen.findByRole("button", { name: /Apply/ }));
  return screen.findByRole("dialog");
}

describe("the apply dialog", () => {
  it("shows none of the internal skill tiers, even if a payload carries them", async () => {
    serve({
      jd_json: { description: "Build the warehouse." },
      skill_buckets: [
        { bucket: "must_have", label: "Must-have skills", names: ["Python"] },
        { bucket: "nice_to_have", label: "Nice-to-have skills", names: ["Terraform"] },
        { bucket: "behavioural", label: "Behavioural competencies", names: ["Ownership"] },
      ],
    });
    const dialog = await openApply();

    await within(dialog).findByText("Build the warehouse.");
    for (const text of [
      "Must-have skills",
      "Nice-to-have skills",
      "Behavioural competencies",
      "Python",
      "Terraform",
      "Ownership",
    ]) {
      expect(within(dialog).queryByText(text)).toBeNull();
    }
  });
});

describe("the paged search (SEC-A09)", () => {
  it("loads the next page through the server's cursor", async () => {
    const SECOND = { id: "job-2", title: "Data Analyst", company_name: "Acrm Corp" };
    http.apiGet.mockImplementation(async (path: string) => {
      if (path === "/portal/jobs") return { jobs: [] };
      if (path === "/portal/jobs?search=data") return { jobs: [LISTED], next_cursor: "c+1" };
      if (path === "/portal/jobs?search=data&cursor=c%2B1") return { jobs: [SECOND], next_cursor: null };
      throw new Error(`unexpected read ${path}`);
    });
    render(<PortalJobsPage />);
    fireEvent.change(screen.getByRole("searchbox", { name: /Search jobs/ }), {
      target: { value: "data" },
    });
    fireEvent.click(await screen.findByRole("button", { name: "Show more roles" }));

    await screen.findByText("Data Analyst");
    expect(screen.getByText("Data Engineer")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Show more roles" })).toBeNull();
  });
});
