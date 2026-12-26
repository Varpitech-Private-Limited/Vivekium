// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { uploadDirect } from "@/lib/direct-upload";
import { VHintJobPanel } from "./job-panel";
import type { VHintListRow, VHintSettings } from "./types";

vi.mock("@/lib/api", () => ({ api: vi.fn() }));
const granted = vi.hoisted(() => ({ caps: new Set<string>() }));
vi.mock("@/lib/use-job-access", () => ({ useJobAccess: () => ({ can: (code: string) => granted.caps.has(code), error: null }) }));
vi.mock("@/lib/direct-upload", () => ({ uploadDirect: vi.fn(async () => "u1") }));

const settings: VHintSettings = {
  job_title: "Data Engineer",
  job_grade: "Junior",
  emphasis: null,
  outcomes: [],
  pay_min_inr: null,
  pay_max_inr: null,
  joining_window_days: null,
  work_mode: null,
  work_location: null,
  join_stay: {},
  lock_status: "Not locked",
  can_edit: true,
};

const serve = (next: VHintSettings) =>
  vi.mocked(api).mockImplementation(async (path: string) =>
    (path.endsWith("/analyses") ? [] : next) as never
  );
const sent = () =>
  vi.mocked(api).mock.calls.find(([, options]) => options?.method === "PUT")?.[1]?.body as {
    join_stay?: unknown;
  };

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("the candidate list", () => {
  const asked = () => vi.mocked(api).mock.calls.some(([path]) => path.endsWith("/analyses"));

  it("is neither shown to nor asked for by somebody who may not read the reports", async () => {
    serve(settings);
    granted.caps = new Set();
    render(<VHintJobPanel jobId="j" />);
    await screen.findByText("Save");
    expect(screen.queryByRole("heading", { name: "Candidates" })).toBeNull();
    expect(asked()).toBe(false);
  });

  it("is shown to somebody who may", async () => {
    serve(settings);
    granted.caps = new Set(["view_candidate_reports"]);
    render(<VHintJobPanel jobId="j" />);
    expect(await screen.findByRole("heading", { name: "Candidates" })).toBeTruthy();
    await waitFor(() => expect(asked()).toBe(true));
  });

  it("shows the AI at work on an Analysis being written, and opens its report page", async () => {
    const writing = "The assessment is finished. The V-HINT Analysis is being written.";
    const rows: VHintListRow[] = [
      { link_id: "l1", candidate_name: "Asha", status: "Processing", detail: writing, phrase: null, grades: null, decision: null },
      { link_id: "l2", candidate_name: "Ravi", status: "Not available", detail: "Could not be written.", phrase: null, grades: null, decision: null },
    ];
    vi.mocked(api).mockImplementation(async (path: string) =>
      (path.endsWith("/analyses") ? rows : settings) as never
    );
    granted.caps = new Set(["view_candidate_reports"]);
    const { container } = render(<VHintJobPanel jobId="j" />);
    expect((await screen.findByText(writing)).getAttribute("role")).toBe("status");
    expect(container.querySelectorAll(".vk-ai-mark")).toHaveLength(1);
    expect(screen.getByText("Could not be written.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Asha" }).getAttribute("href")).toBe("/org/jobs/j/vhint/l1");
  });
});

describe("Join and Stay settings", () => {
  it("leaves join_stay out of a save that did not touch it", async () => {
    serve(settings);
    render(<VHintJobPanel jobId="j" />);
    fireEvent.click(await screen.findByText("Save"));
    await screen.findByText("Saved.");
    expect(sent()).not.toHaveProperty("join_stay");
  });

  it("saves the answers given, then asks for suggestions", async () => {
    serve(settings);
    render(<VHintJobPanel jobId="j" />);
    fireEvent.change(await screen.findByLabelText(/how many years/), {
      target: { value: "custom" },
    });
    fireEvent.change(screen.getByLabelText("Number of years"), { target: { value: "4" } });
    fireEvent.change(screen.getByLabelText(/buy out/), { target: { value: "No" } });
    fireEvent.change(screen.getByLabelText("Growth (required)"), {
      target: { value: "Partly" },
    });
    fireEvent.click(screen.getByText("Suggest answers"));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/api/v2/vhint/jobs/j/settings/suggest-join-stay", {
        method: "POST",
      })
    );
    expect(sent().join_stay).toMatchObject({
      stay_horizon_years: 4,
      notice_buyout_allowed: false,
      role_offer: { growth: { level: "Partly", example: null } },
    });
  });

  it("hides the buy-out limit and suggestions from a reader, and suggestions once locked", async () => {
    serve({ ...settings, can_edit: false });
    render(<VHintJobPanel jobId="j" />);
    await screen.findByText("For Likely to join");
    expect(screen.queryByLabelText(/up to how much/)).toBeNull();
    expect(screen.queryByText("Suggest answers")).toBeNull();
    cleanup();

    serve({ ...settings, lock_status: "Locked" });
    render(<VHintJobPanel jobId="j" />);
    await screen.findByLabelText(/up to how much/);
    expect(screen.queryByText("Suggest answers")).toBeNull();
    expect(screen.getByLabelText("Reason for a change after the lock")).toBeTruthy();
  });
});

describe("KPI or KRA attachment", () => {
  it("uploads the file, names it to the job, and says it goes at the lock", async () => {
    serve(settings);
    render(<VHintJobPanel jobId="j" />);
    const input = await screen.findByLabelText(/Attach the job's KPIs or KRAs/);
    const file = new File(["%PDF-"], "kpis.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [file] } });
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/api/v2/vhint/jobs/j/settings/kpi-file", {
        method: "POST",
        body: { upload_id: "u1" },
      })
    );
    expect(uploadDirect).toHaveBeenCalledWith("kpi-file", file);
    cleanup();

    serve({ ...settings, kpi_file_attached: true, lock_status: "Locked" });
    render(<VHintJobPanel jobId="j" />);
    await screen.findByText(/A KPI or KRA file is attached/);
    expect(screen.queryByLabelText(/Attach the job's KPIs or KRAs/)).toBeNull();
  });
});
