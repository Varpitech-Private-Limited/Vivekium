// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { downloadFile } = vi.hoisted(() => ({ downloadFile: vi.fn() }));
vi.mock("@/lib/download", () => ({ downloadFile }));

import { VHintDownloads } from "./downloads";
import type { ReportAccess } from "@/components/report-access-panel";

afterEach(() => {
  cleanup();
  downloadFile.mockReset();
});

function access(status: string | null, open: boolean): ReportAccess {
  return {
    consent: { status, employer_request: { sent: false, status: null } },
    access: {
      download_open: open,
      message: null,
      download_opens: null,
      download_closes: null,
      copy_flag: null,
      can_request: false,
      undertaking: "",
    },
    bgv: null,
  };
}

describe("VHintDownloads", () => {
  it("saves the report and the Q and A from their own routes", async () => {
    downloadFile.mockResolvedValue(undefined);
    render(<VHintDownloads linkId="l1" access={access("Consented", true)} />);
    fireEvent.click(screen.getByRole("button", { name: "Download report" }));
    await waitFor(() => expect(downloadFile).toHaveBeenCalledWith("/api/v2/vhint/links/l1/pdf"));
    fireEvent.click(await screen.findByRole("button", { name: "Download questions and answers" }));
    await waitFor(() => expect(downloadFile).toHaveBeenCalledWith("/api/v2/vhint/links/l1/qa-pdf"));
  });

  it("offers nothing while the candidate's choice keeps the download closed", () => {
    render(<VHintDownloads linkId="l1" access={access("Did not consent", false)} />);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("shows the server's sentence when an earlier application is refused", async () => {
    // No download choice recorded: the server applies the earlier consent rule.
    downloadFile.mockRejectedValue(new Error("The candidate consented to view-only access."));
    render(<VHintDownloads linkId="l1" access={access(null, false)} />);
    fireEvent.click(screen.getByRole("button", { name: "Download report" }));
    expect((await screen.findByRole("alert")).textContent).toContain("view-only");
  });
});
