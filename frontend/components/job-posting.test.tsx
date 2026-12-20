// @vitest-environment jsdom
//
// The job posting as a candidate reads it (CONTRACT v10; shapes in
// docs/release/2026-09-vivekium/s4-api-shapes.md). What is pinned:
//
// * the recruiter's Final Job Posting renders the server's preview: title,
//   band, the JD document and the company narrative, with the grade said to be
//   outside the posting;
// * the Must-have, Nice-to-have and Behavioural skills are never part of it,
//   even if a payload carried them (W-56).

import * as React from "react";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PostingPreview } from "@/lib/types";

const http = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => http);

import {
  FinalJobPostingPreview,
  experienceBandText,
} from "./job-posting";

afterEach(cleanup);
beforeEach(() => http.apiGet.mockReset());

function preview(overrides: Partial<PostingPreview> = {}): PostingPreview {
  return {
    job_id: "job-1",
    title: "Backend Engineer",
    department: "Platform",
    grade: "managerial",
    grade_label: "Managerial",
    experience_band: "3 to 6 years",
    jd_markdown: "Build the ingestion services.\n\nOwn the event pipeline.",
    company_name: "Acrm Corp",
    about_company: "We build payroll software.",
    work_life: "Hybrid, three days in the office.",
    benefits: null,
    skills_saved: true,
    published: false,
    public_application_url: null,
    publish_blocked_reason: null,
    frozen: false,
    frozen_at: null,
    frozen_reason: null,
    ...overrides,
  };
}

describe("experienceBandText", () => {
  it("reads the band in the employer page's words", () => {
    expect(experienceBandText(3, 6)).toBe("3 to 6 years experience");
    expect(experienceBandText(2, null)).toBe("2+ years experience");
    expect(experienceBandText(null, 4)).toBe("Up to 4 years experience");
    expect(experienceBandText(null, undefined)).toBeNull();
  });
});

describe("FinalJobPostingPreview", () => {
  it("reads the server's preview and renders the posting a candidate reads", async () => {
    http.apiGet.mockResolvedValue(preview());
    render(<FinalJobPostingPreview jobId="job-1" />);

    const posting = await screen.findByRole("article", { name: "Posting preview" });
    expect(http.apiGet).toHaveBeenCalledWith(
      "/api/v2/assessments/jobs/job-1/posting-preview"
    );
    expect(within(posting).getByText("Backend Engineer")).toBeTruthy();
    expect(within(posting).getByText("Acrm Corp")).toBeTruthy();
    expect(within(posting).getByText("Platform · 3 to 6 years")).toBeTruthy();
    expect(within(posting).getByText(/Build the ingestion services\./)).toBeTruthy();
    expect(within(posting).getByText("About the company")).toBeTruthy();
    expect(within(posting).getByText("Hybrid, three days in the office.")).toBeTruthy();
    // An empty narrative section is not a heading over nothing.
    expect(within(posting).queryByText("Benefits")).toBeNull();
  });

  it("says the grade sets the assessment and keeps it OUT of the posting", async () => {
    http.apiGet.mockResolvedValue(preview());
    render(<FinalJobPostingPreview jobId="job-1" />);

    const posting = await screen.findByRole("article", { name: "Posting preview" });
    expect(
      screen.getByText(/It sets the assessment and is not shown on the posting\./)
    ).toBeTruthy();
    expect(within(posting).queryByText(/Managerial/)).toBeNull();
    expect(posting.textContent).not.toMatch(/Grade/);
  });

  it("never shows the skill matrix, whatever the payload carries", async () => {
    http.apiGet.mockResolvedValue({
      ...preview(),
      skill_buckets: [{ bucket: "must_have", label: "Must-have skills", names: ["Terraform"] }],
    });
    render(<FinalJobPostingPreview jobId="job-1" />);
    const posting = await screen.findByRole("article", { name: "Posting preview" });
    expect(posting.textContent).not.toMatch(/must-have|nice-to-have|behavioural|Terraform/i);
  });

  it("re-reads when its key changes, and says a failed read with a retry", async () => {
    http.apiGet.mockRejectedValueOnce(new Error("Service unavailable"));
    const { rerender } = render(<FinalJobPostingPreview jobId="job-1" reloadKey="a" />);
    expect(await screen.findByText("The posting preview could not be loaded")).toBeTruthy();
    expect(screen.getByText("Service unavailable")).toBeTruthy();

    http.apiGet.mockResolvedValue(preview());
    rerender(<FinalJobPostingPreview jobId="job-1" reloadKey="b" />);
    await screen.findByRole("article", { name: "Posting preview" });
    await waitFor(() => expect(http.apiGet).toHaveBeenCalledTimes(2));
  });
});
