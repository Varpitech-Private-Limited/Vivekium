// @vitest-environment jsdom
//
// Autofill from resume (owner 2026-12-21): the resume becomes the main
// resume, the suggested answers are read once ready, and they fill only the
// fields still empty.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ api: vi.fn(), apiGet: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
vi.mock("@/lib/direct-upload", () => ({ uploadDirect: vi.fn().mockResolvedValue("upload-1") }));

import { ResumeAutofill, mergeSuggested } from "./resume-autofill";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("mergeSuggested", () => {
  it("fills empty answers and never overwrites one the candidate gave", () => {
    expect(
      mergeSuggested(
        { last_company_name: "Typed Ltd", total_experience: "", education: {} },
        {
          last_company_name: "Parsed Ltd",
          total_experience: "4 Years",
          education: { graduation: { course: "B.Tech" } },
        }
      )
    ).toEqual({
      last_company_name: "Typed Ltd",
      total_experience: "4 Years",
      education: { graduation: { course: "B.Tech" } },
    });
  });
});

describe("the autofill section", () => {
  it("saves the main resume, waits for the reading, then hands over the answers", async () => {
    http.api.mockResolvedValue({ has_resume: true });
    http.apiGet
      .mockResolvedValueOnce({ status: "pending", answers: {} })
      .mockResolvedValueOnce({ status: "ready", answers: { total_experience: "4 Years" } });
    const onSuggested = vi.fn();
    render(<ResumeAutofill onSuggested={onSuggested} pollMs={1} />);
    const file = new File(["%PDF-1.4"], "cv.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText(/resume \(pdf or docx/i), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "Autofill" }));

    await waitFor(() => expect(onSuggested).toHaveBeenCalledWith({ total_experience: "4 Years" }));
    expect(http.api).toHaveBeenCalledWith("/portal/me/resume", expect.objectContaining({ method: "PUT" }));
    expect(http.apiGet).toHaveBeenCalledWith("/portal/me/profile-form/autofill");
    expect(await screen.findByText(/filled from your resume/i)).toBeTruthy();
  });

  it("refuses a file that is not a PDF or DOCX before uploading", () => {
    render(<ResumeAutofill onSuggested={vi.fn()} />);
    const file = new File(["x"], "cv.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText(/resume \(pdf or docx/i), { target: { files: [file] } });
    expect(screen.getByText(/choose a pdf or docx resume/i)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Autofill" }) as HTMLButtonElement).disabled).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Autofill" }));
    expect(http.api).not.toHaveBeenCalled();
  });
});
