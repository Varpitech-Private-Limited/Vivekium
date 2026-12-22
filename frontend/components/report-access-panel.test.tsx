// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { apiGet, apiPost } = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiGet, apiPost }));

import { ReportAccessPanel, useReportAccess } from "./report-access-panel";

/** The panel with its own loaded answer, as the report screen holds it. */
function Panel({ can }: { can: (capability: string) => boolean }) {
  return <ReportAccessPanel state={useReportAccess("l1")} can={can} />;
}

afterEach(cleanup);

describe("ReportAccessPanel", () => {
  it("lets a person decide an employer who never filled the form", async () => {
    apiGet.mockResolvedValue({
      consent: { status: null, employer_request: { sent: false, status: null } },
      access: { download_open: true, message: null, download_opens: null, download_closes: null, copy_flag: null, can_request: false, undertaking: "" },
      bgv: {
        state: "In progress",
        employers: [{ verification_id: "v1", name: "PayLeaf", asked: [], status: "Awaiting response", responded_at: null, late: false, confirmed: null }],
      },
    });
    apiPost.mockResolvedValue({});
    render(<Panel can={() => true} />);
    fireEvent.click(await screen.findByRole("button", { name: "Mark confirmed" }));
    await waitFor(() =>
      expect(apiPost).toHaveBeenCalledWith("/bgv/verifications/v1/decision", { verified: true, note: null })
    );
  });

  it("separates verification status, findings and running it, and downloading", async () => {
    const employer = { verification_id: "v1", name: "PayLeaf", asked: ["Pay"], status: "Awaiting response", responded_at: null, late: false, confirmed: null };
    apiGet.mockResolvedValue({
      consent: { status: "Consented", employer_request: { sent: false, status: null } },
      access: { download_open: true, message: null, download_opens: null, download_closes: null, copy_flag: null, can_request: false, undertaking: "" },
      bgv: { state: "In progress", employers: [employer] },
    });
    const show = (...codes: string[]) => render(<Panel can={(code) => codes.includes(code)} />);
    show("view_bgv");
    expect(await screen.findByText("Background verification: In progress")).toBeTruthy();
    expect(screen.queryByText("PayLeaf")).toBeNull();
    expect(screen.queryByRole("region", { name: "Access" })).toBeNull();
    cleanup();
    show("view_bgv", "view_bgv_findings");
    expect(await screen.findByText("PayLeaf")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Mark confirmed" })).toBeNull();
    cleanup();
    show("download_reports");
    expect(await screen.findByRole("region", { name: "Access" })).toBeTruthy();
    expect(screen.queryByText(/Background verification/)).toBeNull();
  });
});
