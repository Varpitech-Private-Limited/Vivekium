// @vitest-environment jsdom
// A candidate cannot download the V-HINT Analysis (build document section 1
// item 17): no download choice, one plain sentence, and the HR follow-up stays.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const { apiGet } = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiGet }));

import { CANDIDATE_REPORT_SENTENCE, CandidateReportAccess } from "./candidate-report-access";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("says who reads the report and offers no download choice", async () => {
  apiGet.mockResolvedValue({
    report_download: "Consented",
    employer_request: "Pending",
    undertaking: "I will delete my copy.",
    bgv_follow_up: { prompt: "Please remind your previous HR.", employers: [{ employer_name: "Acme", hr_email_masked: "h***@acme.in", status: "Waiting" }] },
  });
  render(<CandidateReportAccess linkId="l1" />);
  expect(screen.getByText(CANDIDATE_REPORT_SENTENCE)).toBeTruthy();
  expect(await screen.findByText("Please remind your previous HR.")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  expect(document.body.textContent).not.toMatch(/allow download|report download by the employer|undertaking/i);
});
