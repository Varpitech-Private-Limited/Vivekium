// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const search = { value: "" };
vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "job-1", linkId: "11111111-1111-4111-8111-111111111111" }),
  useSearchParams: () => new URLSearchParams(search.value),
}));
vi.mock("@/lib/use-job-access", () => ({ useJobAccess: () => ({ can: () => true }) }));
vi.mock("@/lib/job-access-client", () => ({ jobApprovalsClient: () => ({}) }));
vi.mock("@/components/access/job-approvals", () => ({ JobApprovalsCard: () => null }));
vi.mock("@/components/vhint/report-screen", () => ({
  VHintReportScreen: ({ linkId, back }: { linkId: string; back: React.ReactNode }) => (
    <div>
      {back}
      <p>{`Report of ${linkId}`}</p>
    </div>
  ),
}));

import VHintReportPage from "./page";

describe("the report page opened in a new tab", () => {
  afterEach(cleanup);
  beforeEach(() => {
    search.value = "";
  });

  it("reads this job's application and offers the way back to the Candidates page", () => {
    render(<VHintReportPage />);
    expect(screen.getByText("Report of 11111111-1111-4111-8111-111111111111")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Back to the candidate list" }).getAttribute("href")).toBe("/org/candidates?job=job-1");
  });

  it("reads a report carried from the earlier job by its application id", () => {
    search.value = "report=22222222-2222-4222-8222-222222222222";
    render(<VHintReportPage />);
    expect(screen.getByText("Report of 22222222-2222-4222-8222-222222222222")).toBeTruthy();
  });

  it("refuses anything that is not an application id, so no path is put into a request", () => {
    search.value = "report=../../admin";
    render(<VHintReportPage />);
    expect(screen.getByText("Report of 11111111-1111-4111-8111-111111111111")).toBeTruthy();
  });
});
