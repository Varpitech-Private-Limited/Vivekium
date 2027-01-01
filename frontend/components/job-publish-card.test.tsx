// @vitest-environment jsdom
//
// The Publish card (ReadyPick release, Phase 1). The gate itself is the API's
// (PUBLISH_JOB plus a saved JD and saved skills); what the card owns is that it reads the checklist
// from the server, shows the server's blocking
// sentence as written, offers Publish only to somebody holding the
// capability, and calls the ONE publish route.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { READ_ONLY_TITLE } from "@/lib/permissions";
import type { Job } from "@/lib/types";

const api = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
const { apiGet, apiPost } = api;

vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));

import { JobPublishCard, PUBLISH_AND_LOCK_SENTENCE, type JobSetupStatus } from "./job-publish-card";

function setup(overrides: Partial<JobSetupStatus> = {}): JobSetupStatus {
  return {
    job_id: "job-1",
    jd_ready: true,
    skills_draft_status: "drafted",
    skills_saved: true,
    skills_locked: false,
    grade_locked: false,
    published: false,
    ready_for_candidates: true,
    publish_blocked_reason: null,
    ...overrides,
  };
}

const JOB = {
  id: "job-1",
  title: "Backend Engineer",
  public_application_url: "https://app.vivekium.com/apply/job-1",
} as unknown as Job;

afterEach(cleanup);
beforeEach(() => {
  apiGet.mockReset();
  apiPost.mockReset();
});

describe("JobPublishCard", () => {
  it("reads the checklist from the setup route and reports it upward", async () => {
    apiGet.mockResolvedValue(setup({ skills_saved: false }));
    const onSetup = vi.fn();
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} onSetup={onSetup} />);

    await screen.findByText("Skills saved");
    expect(apiGet).toHaveBeenCalledWith("/api/v2/assessments/jobs/job-1/setup");
    expect(onSetup).toHaveBeenCalledWith(expect.objectContaining({ skills_saved: false }));
    expect(screen.getAllByText("Done")).toHaveLength(1);
    expect(screen.getAllByText("Not yet")).toHaveLength(1);
  });

  it("reports a failed read upward, so the page stops waiting for it", async () => {
    apiGet.mockRejectedValue(new Error("The server could not be reached."));
    const onSetup = vi.fn();
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} onSetup={onSetup} />);
    await screen.findByText("The publishing checklist could not be loaded");
    expect(onSetup.mock.calls).toEqual([[null]]);
  });

  it("names the JD and the skills only", async () => {
    // A job publishes once its JD and skills are saved.
    apiGet.mockResolvedValue(setup());
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} />);

    const checklist = await screen.findByRole("list", { name: "Publishing checklist" });
    const items = Array.from(checklist.querySelectorAll("li")).map((li) => li.textContent);
    expect(items).toEqual(["Job descriptionDone", "Skills savedDone"]);
    const button = screen.getByRole("button", { name: /Publish job/ }) as HTMLButtonElement;
    expect(button.disabled).toBe(false);
  });

  it("shows the server's blocking sentence verbatim and does not offer a publish it would refuse", async () => {
    const reason = "Before this job can be published, save its skills.";
    apiGet.mockResolvedValue(
      setup({ skills_saved: false, publish_blocked_reason: reason })
    );
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} />);

    expect(await screen.findByText(reason)).toBeTruthy();
    const button = screen.getByRole("button", { name: /Publish job/ }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });

  it("publishes through the one publish route and re-reads the checklist", async () => {
    apiGet
      .mockResolvedValueOnce(setup())
      .mockResolvedValue(setup({ published: true }));
    apiPost.mockResolvedValue({ ...JOB });
    const onPublished = vi.fn();
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} onPublished={onPublished} />);

    fireEvent.click(await screen.findByRole("button", { name: /Publish job/ }));
    // Publishing locks the job, so the owner's confirmation comes first.
    expect(apiPost).not.toHaveBeenCalled();
    fireEvent.click(await screen.findByRole("button", { name: "Publish and lock" }));
    await waitFor(() => expect(apiPost).toHaveBeenCalledWith("/jobs/job-1/publish"));
    expect(onPublished).toHaveBeenCalled();
    expect(await screen.findByText("This job is published.")).toBeTruthy();
    expect(
      (screen.getByLabelText("Application link") as HTMLInputElement).value
    ).toBe("https://app.vivekium.com/apply/job-1");
  });

  it("shows a publish refusal in the server's words", async () => {
    apiGet.mockResolvedValue(setup());
    apiPost.mockRejectedValue(new Error("You are not assigned to this job."));
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} />);

    fireEvent.click(await screen.findByRole("button", { name: /Publish job/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Publish and lock" }));
    expect(await screen.findByText("You are not assigned to this job.")).toBeTruthy();
  });

  it("asks before publishing in the owner's words, and Go back and edit publishes nothing", async () => {
    apiGet.mockResolvedValue(setup());
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} />);

    fireEvent.click(await screen.findByRole("button", { name: /Publish job/ }));
    expect(await screen.findByText(PUBLISH_AND_LOCK_SENTENCE)).toBeTruthy();
    expect(PUBLISH_AND_LOCK_SENTENCE).toBe(
      "Please check if any changes are required. Once published, this job will be locked and no further changes will be allowed. The job is valid for 30 days from publishing. After 30 days, it can be activated as a new job."
    );
    fireEvent.click(screen.getByRole("button", { name: "Go back and edit" }));
    await waitFor(() => expect(screen.queryByText(PUBLISH_AND_LOCK_SENTENCE)).toBeNull());
    expect(apiPost).not.toHaveBeenCalled();
  });

  it("offers no Publish control without the capability, and says so through the one notice", async () => {
    apiGet.mockResolvedValue(setup());
    render(<JobPublishCard canPublish={false} jobId="job-1" job={JOB} />);

    await screen.findByText("Skills saved");
    expect(screen.queryByRole("button", { name: /Publish job/ })).toBeNull();
    expect(screen.getByText(READ_ONLY_TITLE)).toBeTruthy();
  });

  it("says a published job cannot invite while its skills are unsaved", async () => {
    apiGet.mockResolvedValue(
      setup({ published: true, skills_saved: false, ready_for_candidates: false })
    );
    render(<JobPublishCard canPublish jobId="job-1" job={JOB} />);

    expect(
      await screen.findByText(/cannot be invited to the assessment until the skills are saved again/)
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Publish job/ })).toBeNull();
  });

  it("shows no application link for a closed job", async () => {
    apiGet.mockResolvedValue(setup({ published: true }));
    render(
      <JobPublishCard canPublish
        jobId="job-1"
        job={{ ...JOB, closed_at: "2026-09-20T00:00:00Z" } as Job}
      />
    );

    expect(
      await screen.findByText("This job has been closed. New applications have stopped.")
    ).toBeTruthy();
    expect(screen.queryByLabelText("Application link")).toBeNull();
  });

  it("shows no application link once the server gives none, because the posting has ended", async () => {
    apiGet.mockResolvedValue(setup({ published: true }));
    render(<JobPublishCard canPublish jobId="job-1" job={{ ...JOB, public_application_url: null } as Job} />);

    expect(await screen.findByText("This job is published.")).toBeTruthy();
    expect(screen.queryByLabelText("Application link")).toBeNull();
    expect(screen.queryByRole("link", { name: "Preview" })).toBeNull();
  });
});
