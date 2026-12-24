// @vitest-environment jsdom
//
// Privacy Consent (owner 2026-12-21): exactly two sections, Accept / Reject
// per consent saved at once, and a PDF copy of the candidate's data.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPut: vi.fn(), apiFetch: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));

import PrivacyConsentPage from "./page";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const ITEM = {
  key: "profile_retention",
  stage: "A",
  text: "My profile may be considered by employers.",
  version: 1,
  required: true,
  consented_at: "2026-12-01T00:00:00+00:00",
  consented_version: 1,
  wording_current: true,
  decision: "accepted",
  decided_at: "2026-12-01T00:00:00+00:00",
};
const RETENTION = {
  retain_assessment: null,
  retain_assessment_updated_at: null,
  retain_video: true,
  retain_video_updated_at: "2026-12-02T00:00:00+00:00",
};

function load() {
  http.apiGet.mockImplementation((path: string) =>
    Promise.resolve(path === "/portal/me/consents" ? { items: [ITEM], history: [] } : RETENTION)
  );
}

describe("Privacy Consent", () => {
  it("has exactly the two sections and none of the removed ones", async () => {
    load();
    const { container } = render(<PrivacyConsentPage />);
    expect(screen.getByRole("heading", { level: 1, name: "Privacy Consent" })).toBeTruthy();
    await screen.findByText(ITEM.text);
    expect(screen.getByText("Your consents")).toBeTruthy();
    expect(screen.getByText("Copy of your data")).toBeTruthy();
    const text = container.textContent ?? "";
    for (const removed of ["Nominate", "data request", "Privacy notice", "DPDP", "Data Protection Act", "video"]) {
      expect(text).not.toContain(removed);
    }
  });

  it.each(["Privacy Policy", "Terms of Service"])("opens the %s to read, saving nothing", async (name) => {
    load();
    render(<PrivacyConsentPage />);
    await screen.findByText(ITEM.text);
    fireEvent.click(screen.getByRole("button", { name }));
    expect(screen.getByRole("dialog", { name })).toBeTruthy();
    expect(http.apiPut).not.toHaveBeenCalled();
  });

  it("rejects a catalogue consent at once and shows the saved answer", async () => {
    load();
    http.apiPut.mockResolvedValue({
      items: [{ ...ITEM, consented_at: null, decision: "rejected", decided_at: "2026-12-21T00:00:00+00:00" }],
    });
    render(<PrivacyConsentPage />);
    await screen.findByText(ITEM.text);
    fireEvent.click(screen.getByLabelText("Reject", { selector: "#profile_retention-rejected" }));
    await waitFor(() =>
      expect(http.apiPut).toHaveBeenCalledWith("/portal/me/consents/profile_retention", {
        decision: "rejected",
      })
    );
    expect(await screen.findByText(/needed to apply for jobs/)).toBeTruthy();
  });

  it("saves a retention choice through the retention route", async () => {
    load();
    http.apiPut.mockResolvedValue({ ...RETENTION, retain_assessment: true });
    render(<PrivacyConsentPage />);
    await screen.findByText(ITEM.text);
    fireEvent.click(screen.getByLabelText("Accept", { selector: "#retain_assessment-accepted" }));
    await waitFor(() =>
      expect(http.apiPut).toHaveBeenCalledWith("/portal/me/retention-consents", {
        retain_assessment: true,
      })
    );
  });

  it("downloads the data as a PDF from the server", async () => {
    load();
    http.apiFetch.mockResolvedValue(new Response(new Blob(["%PDF-1.4"]), { status: 200 }));
    const createObjectURL = vi.fn(() => "blob:1");
    Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() });
    render(<PrivacyConsentPage />);
    fireEvent.click(screen.getByRole("button", { name: /download my data/i }));
    await waitFor(() => expect(http.apiFetch).toHaveBeenCalledWith("/portal/me/data.pdf"));
    await waitFor(() => expect(createObjectURL).toHaveBeenCalled());
  });
});
