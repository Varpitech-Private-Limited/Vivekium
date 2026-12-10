// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { apiGet, apiPost } = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiGet, apiPost }));

import { ReportAccessPanel } from "./report-access-panel";

afterEach(cleanup);

describe("ReportAccessPanel", () => {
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
    render(<ReportAccessPanel linkId="l1" />);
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
