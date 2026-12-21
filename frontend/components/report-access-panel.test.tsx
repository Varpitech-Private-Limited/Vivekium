// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { apiGet, apiPost } = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiGet, apiPost }));

import { ReportAccessPanel } from "./report-access-panel";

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
    render(<ReportAccessPanel can={() => true} linkId="l1" />);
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
    const show = (...codes: string[]) => render(<ReportAccessPanel can={(code) => codes.includes(code)} linkId="l1" />);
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

  it("sends the request only with the undertaking ticked", async () => {
    const access = {
      consent: { status: "Did not consent", employer_request: { sent: false, status: null } },
      access: {
        download_open: false,
        message: "View only.",
        download_opens: null,
        download_closes: null,
        copy_flag: null,
        can_request: true,
        undertaking: "I will delete my copy.",
      },
      bgv: null,
    };
    apiGet.mockResolvedValue(access);
    apiPost.mockResolvedValue(access);
    render(<ReportAccessPanel can={() => true} linkId="l1" />);
    const button = await screen.findByRole("button", { name: /ask the candidate/i });
    expect((button as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(button);
    await waitFor(() =>
      expect(apiPost).toHaveBeenCalledWith("/api/v2/report-access/links/l1/request", {
        undertaking: true,
      })
    );
  });
});
