// @vitest-environment jsdom
// A resume that could not be READ is not "no resume": the card says so.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ api: vi.fn(), apiGet: vi.fn() }));
vi.mock("@/lib/api", async (original) => ({ ...(await original<object>()), ...http }));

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
