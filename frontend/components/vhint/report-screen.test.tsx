// @vitest-environment jsdom
// Where a report opens: loading, not ready with the reason, failed, ready with
// its one download, and the work that follows a reading.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { api, apiGet, apiPost, downloadFile } = vi.hoisted(() => ({ api: vi.fn(), apiGet: vi.fn(), apiPost: vi.fn(), downloadFile: vi.fn() }));
vi.mock("@/lib/api", () => ({
  api,
  apiGet,
  apiPost,
  ApiError: class ApiError extends Error {
    constructor(public status: number, public detail: unknown, message?: string) {
      super(message);
    }
  },
}));
vi.mock("@/lib/download", () => ({ downloadFile }));
vi.mock("./feedback", () => ({ VHintFeedback: () => <p>Feedback form</p> }));

import { ApiError } from "@/lib/api";
import type { VHintReportOut } from "@/lib/vhint-report-v14";
import { SAMPLE_REPORT } from "./report-fixture";
import { VHintReportScreen, WRITING_POLL_MS } from "./report-screen";

const report: VHintReportOut = {
  ...SAMPLE_REPORT,
  job_id: "job-data",
  decision: null,
  can_decide: true,
};
const access = (status: string | null, over: object = {}) => ({
  consent: { status, employer_request: { sent: false, status: null } },
  access: { download_open: true, message: null, download_opens: null, download_closes: null, copy_flag: null, can_request: false, undertaking: "I will delete my copy.", ...over },
  bgv: null,
  retention: {
    label: "Delete by 30 Apr 2027",
    statement: "If you do not become an employee of this company, how long may it keep your V-HINT report, interview answers and background verification?",
    records: ["V-HINT report", "interview answers", "background verification"],
    period: "3 months",
    consented_at: "2026-12-30T10:15:00+00:00",
    delete_by: "2027-04-30",
  },
});
const open = (can: (capability: string) => boolean = () => true) => render(<VHintReportScreen linkId="l1" can={can} />);
const DOWNLOAD = "Download V-HINT Report (PDF)";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("VHintReportScreen", () => {
  it("shows the report with one download that saves the server's file", async () => {
    api.mockResolvedValue(report);
    apiGet.mockResolvedValue(access("Consented"));
    downloadFile.mockResolvedValue(undefined);
    open();
    expect(screen.getByText("Loading the report")).toBeTruthy();
    const button = await screen.findByRole("button", { name: DOWNLOAD });
    expect(screen.getByRole("heading", { name: "Overall analysis" })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /download/i })).toHaveLength(1);
    fireEvent.click(button);
    expect(await screen.findByRole("button", { name: "Preparing the PDF" })).toBeTruthy();
    await waitFor(() => expect(screen.getByRole("button", { name: DOWNLOAD })).toBeTruthy());
    expect(downloadFile).toHaveBeenCalledWith("/api/v2/vhint/links/l1/pdf");
    // The chosen period beside the Download button (owner, 2026-12-29).
    expect(screen.getByTestId("consent-period").textContent).toBe("Consent period: 3 months");
    for (const text of ["Hiring manager's decision", "Feedback form"]) expect(screen.getByText(text)).toBeTruthy();
    // Video playback is removed (owner, 2026-12-28).
    expect(screen.queryByText("Session video")).toBeNull();
  });

  it.each([
    ["the report", () => Promise.resolve(report)],
    ["a failure", () => Promise.reject(new Error("The server could not be reached."))],
  ])("draws what follows the report only with %s, so nothing is pushed down", async (_name, answer) => {
    let arrive: () => void = () => undefined;
    api.mockReturnValueOnce(new Promise((resolve) => (arrive = () => resolve(undefined))).then(answer));
    apiGet.mockResolvedValue(access("Consented"));
    open();
    await waitFor(() => expect(apiGet).toHaveBeenCalled());
    const after = () => screen.queryByRole("region", { name: "After the report" });
    expect(after()).toBeNull();
    arrive();
    await waitFor(() => expect(after()).toBeTruthy());
  });

  it("says in plain words why a download failed, and offers it again", async () => {
    api.mockResolvedValue(report);
    apiGet.mockResolvedValue(access(null));
    downloadFile.mockRejectedValue(new Error("The PDF could not be made. Try again in a minute."));
    open();
    fireEvent.click(await screen.findByRole("button", { name: DOWNLOAD }));
    expect(await screen.findByText("The PDF could not be made. Try again in a minute.")).toBeTruthy();
    expect((screen.getByRole("button", { name: DOWNLOAD }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("offers the download before the access answer arrives", async () => {
    api.mockResolvedValue(report);
    apiGet.mockReturnValue(new Promise(() => undefined));
    open();
    expect(await screen.findByRole("button", { name: DOWNLOAD })).toBeTruthy();
  });

  it("puts the reason and the request in place of the download after a refusal", async () => {
    api.mockResolvedValue(report);
    const refused = access("Did not consent", { download_open: false, message: "The candidate chose view only.", can_request: true });
    apiGet.mockResolvedValue(refused);
    apiPost.mockResolvedValue(refused);
    open();
    const ask = (await screen.findByRole("button", { name: /ask the candidate/i })) as HTMLButtonElement;
    expect(screen.getByText("The candidate chose view only.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: DOWNLOAD })).toBeNull();
    expect(ask.disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(ask);
    await waitFor(() => expect(apiPost).toHaveBeenCalledWith("/api/v2/report-access/links/l1/request", { undertaking: true }));
  });

  it("does not promise that the report can still be read when a refusal comes without a reason", async () => {
    api.mockResolvedValue(report);
    apiGet.mockResolvedValue(access("Withdrawn", { download_open: false, message: null }));
    open();
    const region = await screen.findByRole("region", { name: "Download not available" });
    expect(region.textContent).toMatch(/no current consent to share this report/);
    expect(region.textContent).not.toMatch(/read it|view it/i);
  });

  it("tells a reader without the download permission why there is no button", async () => {
    api.mockResolvedValue(report);
    apiGet.mockResolvedValue(access("Consented"));
    open((capability) => capability !== "download_reports");
    expect(await screen.findByText(/does not include downloading it/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: DOWNLOAD })).toBeNull();
  });

  it("says what a report that is not ready waits for", async () => {
    apiGet.mockResolvedValue(access(null));
    api.mockImplementation((path: string) =>
      path.endsWith("/state")
        ? Promise.resolve({ state: "waiting", message: "There is no V-HINT Analysis yet.", waiting_for: ["The candidate has not finished the assessment."] })
        : Promise.reject(new ApiError(404, null, "The V-HINT Analysis is not ready yet."))
    );
    open();
    expect(await screen.findByText("There is no V-HINT Analysis yet. The candidate has not finished the assessment.")).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/proctoring report/i);
    api.mockResolvedValue(report);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    expect(await screen.findByRole("button", { name: DOWNLOAD })).toBeTruthy();
  });

  it("shows a report being written as it goes, then opens it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const line = {
      operation_id: "op1", sequence: 2, kind: "document_parsed", task: "assessment_report",
      text: "Reading the answers this candidate gave during the assessment.", detail: "",
      source: "event", terminal: false,
    };
    const writing = {
      state: "being_written", message: "The V-HINT Analysis is being written.", waiting_for: [],
      activity: { operation_id: "op1", task: "assessment_report", label: "Writing the V-HINT Analysis", state: "running", line, log: [line] },
    };
    apiGet.mockResolvedValue(access(null));
    api.mockImplementation((path: string) =>
      path.endsWith("/state") ? Promise.resolve(writing) : Promise.reject(new ApiError(404, null, writing.message))
    );
    open();
    expect(await screen.findByText("Writing the V-HINT Analysis")).toBeTruthy();
    expect((await screen.findAllByText(line.text)).length).toBeGreaterThan(0);
    expect(screen.queryByText("The report is not ready")).toBeNull();
    api.mockImplementation((path: string) =>
      path.endsWith("/state")
        ? Promise.resolve({ state: "ready", message: "The V-HINT Analysis is ready.", waiting_for: [] })
        : Promise.resolve(report)
    );
    await vi.advanceTimersByTimeAsync(WRITING_POLL_MS);
    expect(await screen.findByRole("button", { name: DOWNLOAD })).toBeTruthy();
    vi.useRealTimers();
  });

  it("says that a report could not be written, in the server's words", async () => {
    const sentence = "The V-HINT Analysis could not be written after several attempts.";
    api.mockImplementation((path: string) =>
      path.endsWith("/state") ? Promise.resolve({ state: "failed", message: sentence, waiting_for: [] }) : Promise.reject(new ApiError(404, null, sentence)),
    );
    apiGet.mockResolvedValue(access(null));
    open();
    expect(await screen.findByText("Report failed")).toBeTruthy();
    expect(screen.getByText(sentence)).toBeTruthy();
    expect(screen.queryByText("The report is not ready")).toBeNull();
    expect(screen.queryByRole("button", { name: DOWNLOAD })).toBeNull();
    // Without the server's leave to try again, it can only be asked about again.
    expect(screen.getByRole("button", { name: "Check again" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("orders a failed report again with Try again, then shows it being written", async () => {
    const sentence = "The V-HINT Analysis could not be written after several attempts.";
    let retried = false;
    api.mockImplementation((path: string, init?: { method?: string }) => {
      if (init?.method === "POST") {
        retried = true;
        return Promise.resolve({ state: "being_written", message: "The V-HINT Analysis is being written.", waiting_for: [] });
      }
      if (path.endsWith("/state")) {
        return Promise.resolve(
          retried
            ? { state: "being_written", message: "The V-HINT Analysis is being written.", waiting_for: [] }
            : { state: "failed", message: sentence, waiting_for: [], can_retry: true },
        );
      }
      return Promise.reject(new ApiError(404, null, sentence));
    });
    apiGet.mockResolvedValue(access(null));
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Writing the V-HINT Analysis")).toBeTruthy();
    expect(api).toHaveBeenCalledWith("/api/v2/vhint/links/l1/retry", { method: "POST" });
    expect(screen.queryByText("Report failed")).toBeNull();
  });

  it("says why Try again did not work", async () => {
    api.mockImplementation((path: string, init?: { method?: string }) =>
      init?.method === "POST"
        ? Promise.reject(new Error("Your access on this job does not include this."))
        : path.endsWith("/state")
          ? Promise.resolve({ state: "failed", message: "Failed.", waiting_for: [], can_retry: true })
          : Promise.reject(new ApiError(404, null, "Failed.")),
    );
    apiGet.mockResolvedValue(access(null));
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Your access on this job does not include this.")).toBeTruthy();
  });

  it("shows the server's sentence and a retry when the report could not be loaded", async () => {
    apiGet.mockResolvedValue(access(null));
    api.mockRejectedValue(new ApiError(500, null, "Something went wrong on our side."));
    open();
    expect(await screen.findByText("Something went wrong on our side.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("records a decision and shows the server's refusal", async () => {
    api.mockResolvedValueOnce(report);
    apiGet.mockResolvedValue(access(null));
    open();
    await screen.findByRole("button", { name: DOWNLOAD });
    api.mockRejectedValueOnce(new Error("Give a reason."));
    fireEvent.click(screen.getByRole("button", { name: "Hold" }));
    expect(await screen.findByText("Give a reason.")).toBeTruthy();
    api.mockResolvedValueOnce({ ...report, decision: { choice: "Hold", reason: "Pay first", at: "2026-12-23T00:00:00Z" } });
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Pay first" } });
    fireEvent.click(screen.getByRole("button", { name: "Hold" }));
    expect(await screen.findByText("Recorded: Hold. Pay first")).toBeTruthy();
    expect(api).toHaveBeenLastCalledWith("/api/v2/vhint/links/l1/manager-decision", { method: "POST", body: { decision: "Hold", reason: "Pay first" } });
  });
});
