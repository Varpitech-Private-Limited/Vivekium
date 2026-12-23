// @vitest-environment jsdom
// A resume that could not be READ is not "no resume": the card says so.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ api: vi.fn(), apiGet: vi.fn() }));
const upload = vi.hoisted(() => ({ uploadDirect: vi.fn() }));
vi.mock("@/lib/direct-upload", () => upload);
vi.mock("@/lib/api", async (original) => ({ ...(await original<object>()), ...http }));

import { ApiError } from "@/lib/api";
import { MainResumeCard } from "./main-resume-card";

afterEach(cleanup);

it("reports a failed read with a retry, never as an empty record", async () => {
  http.apiGet.mockRejectedValueOnce(new Error("offline"));
  render(<MainResumeCard />);
  expect((await screen.findByRole("alert")).textContent).toContain("could not be loaded");
  expect(screen.queryByText("No main resume yet")).toBeNull();

  http.apiGet.mockResolvedValueOnce({ has_resume: true, filename: "asha.pdf" });
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("asha.pdf")).toBeTruthy();
});

it("says why the resume on record could not be read, beside the way to replace it", async () => {
  http.apiGet.mockResolvedValueOnce({ has_resume: true, filename: "asha.docx", problem: "This file could not be read." });
  render(<MainResumeCard />);
  expect((await screen.findByRole("alert")).textContent).toContain("This file could not be read.");
  expect(screen.getByRole("button", { name: "Replace main resume" })).toBeTruthy();
});

it("shows the sentence of a refused upload and takes another file", async () => {
  http.apiGet.mockResolvedValueOnce({ has_resume: false });
  upload.uploadDirect.mockRejectedValueOnce(new ApiError(422, null, "This file could not be opened safely."));
  render(<MainResumeCard />);
  const input = await screen.findByLabelText("Choose a new main resume");
  fireEvent.change(input, { target: { files: [new File(["x"], "bad.docx")] } });
  fireEvent.click(screen.getByRole("button", { name: "Upload main resume" }));
  expect((await screen.findByRole("alert")).textContent).toContain("could not be opened safely");

  upload.uploadDirect.mockResolvedValueOnce("upload-2");
  http.api.mockResolvedValueOnce({ has_resume: true, filename: "good.docx" });
  fireEvent.change(input, { target: { files: [new File(["x"], "good.docx")] } });
  expect(screen.queryByRole("alert")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Upload main resume" }));
  expect(await screen.findByText("good.docx")).toBeTruthy();
});
