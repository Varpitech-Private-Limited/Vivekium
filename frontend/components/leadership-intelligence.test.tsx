// @vitest-environment jsdom
//
// Leadership Intelligence (2026-09-29, spec 17 and 28). What the screen owns:
// a Functional Head's department is shown and never sent, an AI draft fills
// the fields and is marked as NOT SAVED with the sources it read, nothing is
// saved until Save is pressed, the save carries which draft it started from,
// and the lines the server did not use come back in words. The rules
// themselves (whose stream, which department, what is refused) are the
// server's and are tested there.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
}));
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
// The shell's header pulls the sign-in client; what is under test is the form.
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: () => true, loading: false, capabilities: [] }),
}));

import {
  EmptySeats,
  LeadershipEditor,
  LeadershipOverview,
  REASON_WORDS,
  type LeadershipMe,
} from "./leadership-intelligence";

const HEAD: LeadershipMe = {
  can_author: true,
  refusal: null,
  author_label: "CTO",
  department: { id: "dep-eng", name: "Engineering" },
  profile: null,
};

const FOUNDER: LeadershipMe = { ...HEAD, author_label: "Founder", department: null };

const SAVED = {
  id: "p1",
  version: 2,
  saved_by: "Asha",
  saved_at: "2026-09-29T10:00:00Z",
  goals: "Double the number of merchants we settle for.",
  requirements: "We need aggressive people.",
  ideal_person: "",
  lines_not_used: [{ text: "We need aggressive people.", reason: "not_observable" }],
  used_ai_draft: false,
};

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  api.apiPut.mockReset();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("a department head's page", () => {
  it("asks three questions about the one department and never sends it", async () => {
    api.apiPut.mockResolvedValue({ ...HEAD, profile: null });
    render(<LeadershipEditor me={HEAD} onSaved={() => undefined} />);
    expect(screen.getByText("What Engineering needs")).toBeTruthy();
    expect(screen.getAllByRole("textbox")).toHaveLength(3);
    expect(screen.getByLabelText("Department goals")).toBeTruthy();
    expect(screen.getByLabelText("The ideal person")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Department requirements"), {
      target: { value: "We need engineers who have shipped services to production." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(api.apiPut).toHaveBeenCalled());
    const [path, body] = api.apiPut.mock.calls[0];
    expect(path).toBe("/leadership/me");
    expect(body).toEqual({
      goals: "",
      requirements: "We need engineers who have shipped services to production.",
      ideal_person: "",
      ai_draft_sources: null,
    });
  });
});

describe("the AI draft", () => {
  it("fills the fields, says it is not saved, lists its sources, and saves nothing by itself", async () => {
    api.apiPost.mockResolvedValue({ task_id: "run-1" });
    api.apiGet
      .mockResolvedValueOnce({ status: "pending", fields: {}, sources: [], message: null, generated_by_ai: false })
      .mockResolvedValueOnce({
        status: "drafted",
        fields: {
          requirements: "We need engineers who run services in production.",
          ideal_person: "A new engineer has shipped a service end to end.",
        },
        sources: [
          { key: "company_profile", label: "Company Profile" },
          { key: "department_jobs", label: "Existing jobs" },
        ],
        message: null,
        generated_by_ai: true,
      });
    render(<LeadershipEditor me={HEAD} onSaved={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: /Generate draft with AI/ }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });
    await waitFor(() => expect(screen.getByTestId("ai-draft-badge").textContent).toBe("AI draft, not saved"));
    expect(
      (screen.getByLabelText("Department requirements") as HTMLTextAreaElement).value
    ).toBe("We need engineers who run services in production.");
    expect(screen.getByTestId("draft-sources").textContent).toContain("Company Profile");
    expect(screen.getByTestId("draft-sources").textContent).toContain("Existing jobs");
    // Rule 37.11: nothing was saved by the draft.
    expect(api.apiPut).not.toHaveBeenCalled();

    api.apiPut.mockResolvedValue({ ...HEAD });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(api.apiPut).toHaveBeenCalledTimes(1));
    expect(api.apiPut.mock.calls[0][1].ai_draft_sources).toEqual(["company_profile", "department_jobs"]);
  });

  it("shows the server's sentence when there is nothing to draft from", async () => {
    api.apiPost.mockResolvedValue({ task_id: "run-2" });
    api.apiGet.mockResolvedValue({
      status: "empty",
      fields: {},
      sources: [],
      message: "Write this section yourself.",
      generated_by_ai: false,
    });
    render(<LeadershipEditor me={HEAD} onSaved={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: /Generate draft with AI/ }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("Write this section yourself."));
    expect(screen.queryByTestId("ai-draft-badge")).toBeNull();
  });
});

describe("a company leader's page", () => {
  it("asks the same three questions about the company, and none per department", () => {
    render(<LeadershipEditor me={FOUNDER} onSaved={() => undefined} />);
    expect(screen.getByText("What the company needs")).toBeTruthy();
    expect(screen.getAllByRole("textbox")).toHaveLength(3);
    expect(screen.getByLabelText("Company goals")).toBeTruthy();
    expect(screen.getByLabelText("Company requirements")).toBeTruthy();
    expect(screen.getByLabelText("The ideal person")).toBeTruthy();
  });

  it("shows the lines the server did not use, in words", () => {
    render(<LeadershipEditor me={{ ...FOUNDER, profile: SAVED }} onSaved={() => undefined} />);
    const notUsed = screen.getByTestId("lines-not-used").textContent ?? "";
    expect(notUsed).toContain("We need aggressive people.");
    expect(notUsed).toContain(REASON_WORDS.not_observable);
    expect(screen.getByText(/saved by Asha/)).toBeTruthy();
  });
});

describe("the company overview", () => {
  it("names every leader by title, and says who has saved nothing", () => {
    render(
      <LeadershipOverview
        canEdit={false}
        company={{
          company: [{ label: "Founder", name: "Asha", department: null, profile: SAVED }],
          departments: [
            { label: "CFO", name: "Ravi", department: { id: "d1", name: "Finance" }, profile: null },
          ],
        }}
      />
    );
    expect(screen.getByRole("heading", { name: "Asha, Founder" })).toBeTruthy();
    expect(screen.getByText(SAVED.goals)).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Ravi, CFO, Finance" })).toBeTruthy();
    expect(screen.getByText("Nothing saved yet.")).toBeTruthy();
  });
});

describe("a role nobody holds", () => {
  it("opens the role the checklist named, saves for it, and keeps who wrote it", async () => {
    const seat = { label: "Head of People", department: { id: "dep-people", name: "People" }, saved_at: null, profile: null };
    const saved = { ...seat, profile: { ...SAVED, on_behalf: true } };
    api.apiPut.mockResolvedValue({ seats: [saved] });
    const onSaved = vi.fn();
    const { rerender } = render(<EmptySeats seats={[seat]} first="dep-people" onSaved={onSaved} />);
    fireEvent.change(screen.getByLabelText("Department goals"), { target: { value: "Keep every record right." } });
    fireEvent.click(screen.getByRole("button", { name: "Save on their behalf" }));
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith([saved]));
    expect(api.apiPut).toHaveBeenCalledWith("/leadership/on-behalf", {
      department_id: "dep-people", goals: "Keep every record right.", requirements: "", ideal_person: "",
    });
    rerender(<EmptySeats seats={[saved]} first={null} onSaved={onSaved} />);
    expect(screen.getByText(/saved by Asha, because nobody held the role,/)).toBeTruthy();
  });

  it("says a leader's own input exists without showing it", () => {
    const seat = {
      label: "Company leader", department: null, saved_at: SAVED.saved_at, profile: null,
    };
    render(<EmptySeats seats={[seat]} first={null} onSaved={vi.fn()} />);
    expect(screen.getByText(/A leader saved this on .* You cannot read it\./)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Write on their behalf" })).toBeTruthy();
  });
});
