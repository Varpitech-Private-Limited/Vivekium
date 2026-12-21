// @vitest-environment jsdom
//
// The Company Profile page (owner walkthrough 2026-12-21): one heading, the
// facts form that starts the research, the polled draft that fills the fields
// without saving them, and the sentence beside a section the research could
// not write.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CompanyProfile, CompanyProfileResearch } from "@/lib/types";

const permissions = vi.hoisted(() => ({ can: (_cap: string): boolean => true, loading: false, capabilities: [] as string[] }));
const api = vi.hoisted(() => ({
  API_BASE: "/api/v1",
  apiGet: vi.fn(),
  apiPatch: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
  apiUpload: vi.fn(),
}));
const toaster = vi.hoisted(() => ({ toast: vi.fn() }));

vi.mock("@/lib/api", () => api);
vi.mock("@/lib/direct-upload", () => ({ uploadDirect: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toaster }));
vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => permissions }));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title, eyebrow }: { title: string; eyebrow?: string }) => (
    <h1 data-eyebrow={eyebrow ?? ""}>{title}</h1>
  ),
}));

import CompanyProfilePage, { POLL_MS } from "./page";

const PROFILE: CompanyProfile = {
  tenant_id: "t1",
  company_name: "Straft Studio",
  website: null,
  headquarters: "Hyderabad",
  industry: "Technology",
  branches: null,
  employee_band: "11 to 50",
  logo_url: null,
  about_company: "Old about text.",
  work_life: "",
  benefits: "",
};

const READY: CompanyProfileResearch = {
  status: "ready",
  about_company: "Straft Studio builds privacy first desktop software.",
  work_life: "Teams work hybrid from Hyderabad.",
  benefits: "",
  sources: ["https://straftstudio.com/about"],
  degraded: false,
  message: null,
  section_messages: {
    benefits: "The research found too little about benefits to write this section. List what the company offers beyond salary.",
  },
};

function routeGets(research: CompanyProfileResearch[]) {
  api.apiGet.mockImplementation(async (path: string) => {
    if (path === "/companies/me/profile") return PROFILE;
    if (path.startsWith("/companies/me/profile/research/")) {
      return research.length > 1 ? research.shift() : research[0];
    }
    throw new Error(`unexpected GET ${path}`);
  });
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  permissions.can = () => true;
  api.apiPost.mockResolvedValue({ task_id: "task-1", profile: { ...PROFILE, website: "straftstudio.com" } });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.clearAllMocks();
});

describe("Company Profile", () => {
  it("has one plain heading and none of the removed copy", async () => {
    routeGets([READY]);
    render(<CompanyProfilePage />);
    const heading = await screen.findByRole("heading", { level: 1 });
    expect(heading.textContent).toBe("Company Profile");
    expect(heading.getAttribute("data-eyebrow")).toBe("");
    const text = document.body.textContent ?? "";
    for (const gone of [
      "Job description sections",
      "Professional company research",
      "Builds a draft",
      "reads best",
      "characters",
      "What the company does, who it serves",
    ]) {
      expect(text).not.toContain(gone);
    }
    // The facts form the research starts from.
    for (const label of ["Company name", "Website", "Headquarters", "Industry", "Branches", "Number of employees"]) {
      expect(screen.getByLabelText(new RegExp(label))).toBeTruthy();
    }
  });

  it("researches from the facts, polls, and fills the draft without saving it", async () => {
    routeGets([{ ...READY, status: "pending" }, READY]);
    render(<CompanyProfilePage />);
    const website = await screen.findByLabelText(/Website/);
    fireEvent.change(website, { target: { value: "https://straftstudio.com" } });
    fireEvent.click(screen.getByRole("button", { name: /Research company/ }));

    await waitFor(() => expect(api.apiPost).toHaveBeenCalled());
    expect(api.apiPost).toHaveBeenCalledWith("/companies/me/profile/research", {
      company_name: "Straft Studio",
      website: "https://straftstudio.com",
      headquarters: "Hyderabad",
      industry: "Technology",
      branches: null,
      employee_band: "11 to 50",
    });
    expect(screen.getByRole("status").textContent).toContain("Reading the company website");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS * 2);
    });

    const about = (await screen.findByLabelText("About the company")) as HTMLTextAreaElement;
    await waitFor(() => expect(about.value).toBe(READY.about_company));
    expect((screen.getByLabelText("Work life") as HTMLTextAreaElement).value).toBe(READY.work_life);
    // The section it could not write says why, in the server's words.
    expect(screen.getByText(READY.section_messages.benefits)).toBeTruthy();
    expect(screen.getByText("Sources the draft was written from")).toBeTruthy();
    // A draft is a proposal: nothing is saved until the person saves it.
    expect(api.apiPatch).not.toHaveBeenCalled();

    api.apiPatch.mockResolvedValue({ ...PROFILE, about_company: READY.about_company });
    fireEvent.click(screen.getByRole("button", { name: /Save profile/ }));
    await waitFor(() =>
      expect(api.apiPatch).toHaveBeenCalledWith("/companies/me/profile", {
        about_company: READY.about_company,
        work_life: READY.work_life,
        benefits: null,
      })
    );
  });

  it("still finishes the research after Strict Mode's second mount, and stops with the page", async () => {
    routeGets([READY]);
    const view = render(<CompanyProfilePage />, { wrapper: React.StrictMode });
    fireEvent.click(await screen.findByRole("button", { name: /Research company/ }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS);
    });
    await waitFor(() =>
      expect((screen.getByLabelText("About the company") as HTMLTextAreaElement).value).toBe(READY.about_company)
    );

    fireEvent.click(screen.getByRole("button", { name: /Research company/ }));
    await act(async () => {});
    const reads = api.apiGet.mock.calls.length;
    view.unmount();
    await vi.advanceTimersByTimeAsync(POLL_MS * 3);
    expect(api.apiGet).toHaveBeenCalledTimes(reads);
  });

  it("says plainly when the research produced nothing", async () => {
    routeGets([
      {
        ...READY,
        about_company: "",
        work_life: "",
        degraded: true,
        message: "The research found too little about this company to write this section.",
      },
    ]);
    render(<CompanyProfilePage />);
    fireEvent.click(await screen.findByRole("button", { name: /Research company/ }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_MS);
    });
    expect((await screen.findByRole("alert")).textContent).toContain("found too little");
    expect((screen.getByLabelText("About the company") as HTMLTextAreaElement).value).toBe("Old about text.");
  });

  it("offers no research, saving or logo upload to someone who cannot edit", async () => {
    permissions.can = () => false;
    routeGets([READY]);
    render(<CompanyProfilePage />);
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("button", { name: /Research company/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Upload logo/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Save profile/ })).toBeNull();
    expect((screen.getByLabelText("About the company") as HTMLTextAreaElement).readOnly).toBe(true);
  });
});
