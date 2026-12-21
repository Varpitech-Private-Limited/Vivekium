// @vitest-environment jsdom
//
// Applying from a shared link (owner 2026-12-21): the job is named while an
// incomplete profile is completed, and the application renders only once the
// profile is complete.

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useParams: () => ({ job_uuid: "job-1" }) }));
const http = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/components/candidate-profile-form", () => ({
  CandidateProfileForm: () => <p>PROFILE FORM</p>,
}));
vi.mock("@/components/apply-form", () => ({
  ApplyForm: ({ jobId }: { jobId: string }) => <p>APPLY FORM {jobId}</p>,
}));

import ApplyFromLinkPage from "./page";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function serve(complete: boolean) {
  http.apiGet.mockImplementation((path: string) =>
    Promise.resolve(
      path === "/portal/jobs/job-1"
        ? { id: "job-1", title: "Data Engineer", company_name: "Acme" }
        : { complete }
    )
  );
}

describe("applying from a shared link", () => {
  it("names the job and asks for the profile first when it is incomplete", async () => {
    serve(false);
    render(<ApplyFromLinkPage />);
    expect(await screen.findByRole("heading", { level: 1, name: "Apply for Data Engineer" })).toBeTruthy();
    expect(screen.getByText("Complete your profile first")).toBeTruthy();
    expect(screen.getByText("PROFILE FORM")).toBeTruthy();
    expect(screen.queryByText(/APPLY FORM/)).toBeNull();
  });

  it("shows the application once the profile is complete", async () => {
    serve(true);
    render(<ApplyFromLinkPage />);
    expect(await screen.findByText("APPLY FORM job-1")).toBeTruthy();
    expect(screen.queryByText("PROFILE FORM")).toBeNull();
  });
});
