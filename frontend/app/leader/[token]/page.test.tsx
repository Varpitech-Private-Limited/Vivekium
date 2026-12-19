// @vitest-environment jsdom
//
// The invited leader's page: it needs no sign-in, saves while they type, sends
// only when asked, lets them send again, closes when the role is confirmed and
// says the server's sentence when the link has ended.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => {
  class ApiError extends Error {
    constructor(
      public status: number,
      public detail: unknown,
      message?: string
    ) {
      super(message);
    }
  }
  return { api: vi.fn(), apiGet: vi.fn(), ApiError };
});
vi.mock("@/lib/api", () => http);
vi.mock("next/navigation", () => ({ useParams: () => ({ token: "seat.1.mac" }) }));

import LeaderInputPage, { type LeaderInputView } from "./page";

const PATH = "/leader-inputs/seat.1.mac";

function view(overrides: Partial<LeaderInputView> = {}): LeaderInputView {
  return {
    name: "John Doe",
    leader_type: "ceo",
    company_name: "Example Co",
    job_title: "Data Engineer",
    due_at: "2026-12-30T12:00:00Z",
    submitted_at: null,
    has_unsent_changes: false,
    role_confirmed: false,
    questions: [
      { topic: "judged_on", label: "What the role will be judged on", question: "What will it be?" },
      { topic: "expected_results", label: "Expected results", question: "What results?" },
    ],
    answers: {
      business_direction: "",
      function_mandate: "",
      leadership_expectations: "",
      judged_on: "",
      expected_results: [],
    },
    ...overrides,
  };
}

const judged = () => screen.getByLabelText("What the role will be judged on");
const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

beforeEach(() => {
  http.api.mockReset();
  http.apiGet.mockReset();
  http.apiGet.mockResolvedValue(view());
  http.api.mockImplementation(async (_path, { body }) =>
    view({
      answers: body.answers,
      submitted_at: body.submit ? "2026-12-20T09:00:00Z" : null,
      has_unsent_changes: !body.submit,
    })
  );
  window.scrollTo = vi.fn();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("the invited leader's page", () => {
  it("saves a draft while they type, without sending it", async () => {
    render(<LeaderInputPage />);
    await screen.findByRole("heading", { level: 1, name: "Data Engineer at Example Co" });
    expect(http.apiGet).toHaveBeenCalledWith(PATH);
    vi.useFakeTimers();
    fireEvent.change(judged(), { target: { value: "Files are" } });
    fireEvent.change(judged(), { target: { value: "Files are reconciled" } });
    await act(() => vi.advanceTimersByTimeAsync(1500));
    expect(http.api).toHaveBeenCalledTimes(1);
    expect(http.api.mock.calls[0][1].body).toMatchObject({
      submit: false,
      answers: { judged_on: "Files are reconciled", expected_results: [] },
    });
    expect(screen.getByText("Draft saved")).toBeTruthy();
  });

  it("names what is missing beside the question and sends nothing", async () => {
    render(<LeaderInputPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Send answers" }));
    expect(screen.getByText("Please write a little more.")).toBeTruthy();
    expect(screen.getByText("Add at least one expected result.")).toBeTruthy();
    expect(document.activeElement).toBe(judged());
    expect(http.api).not.toHaveBeenCalled();
  });

  it("sends the answers, and lets them send a change afterwards", async () => {
    render(<LeaderInputPage />);
    await screen.findByRole("button", { name: "Send answers" });
    type("What the role will be judged on", "Files are reconciled every day");
    type("Result", "Cut the backlog");
    type("How you will know", "Ten open breaks");
    fireEvent.click(screen.getByRole("button", { name: "Send answers" }));
    await screen.findByText(/Your answers are sent/);
    expect(http.api.mock.calls.at(-1)?.[1].body).toMatchObject({
      submit: true,
      answers: { expected_results: [{ outcome: "Cut the backlog", measure: "Ten open breaks" }] },
    });
    type("Result", "Clear the backlog");
    fireEvent.click(screen.getByRole("button", { name: "Send changed answers" }));
    await waitFor(() =>
      expect(http.api.mock.calls.filter(([, o]) => o.body.submit)).toHaveLength(2)
    );
  });

  it("is read-only once the role is confirmed", async () => {
    http.apiGet.mockResolvedValue(
      view({ role_confirmed: true, submitted_at: "2026-12-20T09:00:00Z" })
    );
    render(<LeaderInputPage />);
    await screen.findByText(/answers are closed/);
    expect(judged().closest("fieldset")?.disabled).toBe(true);
    expect(screen.queryByRole("button", { name: /Send/ })).toBeNull();
  });

  it("shows the server's sentence for an expired link, and no form", async () => {
    http.apiGet.mockRejectedValue(new http.ApiError(410, null, "This link has expired."));
    render(<LeaderInputPage />);
    expect((await screen.findByRole("alert")).textContent).toContain("This link has expired.");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("offers a retry when the questions could not be read", async () => {
    http.apiGet.mockRejectedValueOnce(new http.ApiError(0, null, "We couldn't reach the server."));
    render(<LeaderInputPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    await screen.findByRole("button", { name: "Send answers" });
  });
});
