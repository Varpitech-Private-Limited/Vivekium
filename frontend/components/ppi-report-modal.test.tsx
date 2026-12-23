// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/components/vhint/report-screen", () => ({
  VHintReportScreen: ({ linkId, inDialog }: { linkId: string; inDialog?: boolean }) => (
    <div>{`Report of ${linkId}${inDialog ? ", in the dialog" : ""}`}</div>
  ),
}));

import { PPIReportModal } from "./ppi-report-modal";

const props = { can: () => true, onOpenChange: () => undefined, linkId: "link-1", candidateName: "Fixture Candidate", jobTitle: "Platform Engineer" };

afterEach(cleanup);

describe("PPIReportModal", () => {
  it("opens the V-HINT Analysis of one candidate and says it is permanent", async () => {
    render(<PPIReportModal {...props} open />);
    expect(screen.getByRole("dialog", { name: "V-HINT Analysis" })).toBeTruthy();
    expect(screen.getByText(/Fixture Candidate, Platform Engineer\. A permanent record/)).toBeTruthy();
    expect(await screen.findByText("Report of link-1, in the dialog", {}, { timeout: 5000 })).toBeTruthy();
  });

  it("loads nothing while it is closed", () => {
    render(<PPIReportModal {...props} open={false} />);
    expect(screen.queryByText(/Report of/)).toBeNull();
  });
});
