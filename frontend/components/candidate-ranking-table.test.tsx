// @vitest-environment jsdom
//
// The Candidates list (build document 2026-12-27, section 10): what the LIST
// owns. Rows in the server's order with the server's words; tick boxes only
// after Send assessments or Compare candidates is pressed, and ticks that
// survive Next; the confirm sentences; 2 to 10 for Compare with an eleventh
// that cannot be ticked; Shortlist, Hold and Not shortlisted with its one
// reason; unfinished candidates greyed and not acted on; Try again for a failed
// report; one card per candidate on a phone. No digit of the list's own making.

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { RankedCandidate, RankedCandidatesResponse } from "@/lib/types";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiFetch: vi.fn(),
  API_BASE: "http://api.test",
}));
const toastApi = vi.hoisted(() => ({ toast: vi.fn() }));

vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => toastApi }));
vi.mock("@/components/candidate-team-review-modal", () => ({ CandidateTeamReviewModal: () => null }));
vi.mock("@/components/ui/dialog", () => ({
  Dialog: ({ open, children }: { open: boolean; children: React.ReactNode }) =>
    open ? <div role="dialog">{children}</div> : null,
  DialogContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  DialogDescription: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  DialogHeader: ({ children }: { children: React.ReactNode }) => <header>{children}</header>,
  DialogTitle: ({ children }: { children: React.ReactNode }) => <h2>{children}</h2>,
  DialogFooter: ({ children }: { children: React.ReactNode }) => <footer>{children}</footer>,
}));

import { CandidateRankingTable } from "./candidate-ranking-table";

function row(overrides: Partial<RankedCandidate>): RankedCandidate {
  return {
    link_id: "link",
    candidate_id: "cand",
    full_name: "Somebody",
    reference_code: "K7QP-2M4X-9TB1",
    email: "a@b.test",
    source: null,
    archived_at: null,
    profile_id: "profile",
    has_resume: true,
    resume_filename: "resume.pdf",
    resume_mime_type: "application/pdf",
    has_report: true,
    status: "assessment_completed",
    source_type: "applied",
    source_type_label: "Applied",
    applicant_label: null,
    ai_match_status: "scored",
    ai_match_label: "Matching",
    ai_match_status_word: null,
    ai_match_stale: false,
    evidence_tags: [],
    provenance: [],
    profile_age: "new",
    profile_age_label: "",
    review_charged: false,
    vhint_grade: "High",
    join_grade: "Medium",
    compensation_label: "Marginally matching",
    progress_state: "finished",
    progress: null,
    consent_label: "Consent given",
    can_send_assessment: false,
    can_send_again: false,
    can_correct_email: false,
    can_compare: true,
    decision_label: null,
    decision_options: [
      { status: "shortlisted", label: "Shortlist" },
      { status: "hold", label: "Hold" },
      { status: "rejected", label: "Not shortlisted" },
    ],
    expected_pay: null,
    notice_period: null,
    education: null,
    validation_answers: [],
    ...overrides,
  } as RankedCandidate;
}

const unfinished = (name: string, over: Partial<RankedCandidate> = {}) =>
  row({
    link_id: `l-${name}`,
    full_name: name,
    has_report: false,
    vhint_grade: null,
    join_grade: null,
    progress_state: "not_invited",
    progress: "Not invited",
    can_send_assessment: true,
    can_compare: false,
    decision_options: [],
    ...over,
  });

function page(rows: RankedCandidate[], over: Partial<RankedCandidatesResponse> = {}): RankedCandidatesResponse {
  return {
    job_id: "j1",
    results: rows,
    total: rows.length,
    page: 1,
    page_size: 10,
    total_pages: 1,
    has_next: false,
    has_previous: false,
    range_start: 1,
    range_end: rows.length,
    under_process: 0,
    ...over,
  };
}

const ALL = (stage: string) => Boolean(stage);

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
beforeEach(() => {
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  toastApi.toast.mockReset();
});

describe("the rows", () => {
  it("are in the server's order with the server's words, and no digit of their own", async () => {
    api.apiGet.mockResolvedValue(
      page([row({ link_id: "a", full_name: "Asha" }), unfinished("Ravi", { progress_state: "invited", progress: "Invitation sent 28 Dec 2026" })]),
    );
    const { container } = render(<CandidateRankingTable jobId="j1" canOpenReport canMoveTo={ALL} />);
    await screen.findByText("Asha");
    const names = Array.from(container.querySelectorAll("[data-candidate-name]")).map((n) => n.textContent);
    expect(names).toEqual(["Asha", "Ravi"]);
    const asha = screen.getByText("Asha").closest("tr") as HTMLElement;
    expect(within(asha).getByText("High")).toBeTruthy();
    expect(within(asha).getByText("Medium")).toBeTruthy();
    expect(within(asha).getByText("Marginally matching")).toBeTruthy();
    expect(asha.textContent).not.toMatch(/\d|%/);
  });

  it("shows the consent label under the V-HINT status, in no column of its own", async () => {
    api.apiGet.mockResolvedValue(
      page([row({ link_id: "a", full_name: "Asha" }), unfinished("Ravi", { consent_label: "Delete by 30 Apr 2027" })]),
    );
    const { container } = render(<CandidateRankingTable jobId="j1" canOpenReport canMoveTo={ALL} />);
    const asha = (await screen.findByText("Asha")).closest("tr") as HTMLElement;
    const grade = within(asha).getByText("High");
    expect(grade.closest("td")?.textContent).toContain("Consent given");
    const ravi = screen.getByText("Ravi").closest("tr") as HTMLElement;
    expect(within(ravi).getByText("Delete by 30 Apr 2027")).toBeTruthy();
    expect(container.querySelectorAll("th")).toHaveLength(asha.querySelectorAll("td").length);
  });

  it("greys an unfinished candidate, says where they stand, and offers no decision", async () => {
    api.apiGet.mockResolvedValue(page([unfinished("Ravi", { progress_state: "in_progress", progress: "In progress" })]));
    render(<CandidateRankingTable jobId="j1" canMoveTo={ALL} />);
    const ravi = (await screen.findByText("Ravi")).closest("tr") as HTMLElement;
    expect(ravi.getAttribute("data-unfinished")).toBe("true");
    expect(within(ravi).getByText("In progress")).toBeTruthy();
    expect(within(ravi).getByText("Inactive")).toBeTruthy();
    expect(within(ravi).queryByRole("button", { name: "Shortlist" })).toBeNull();
  });

  it("labels a report carried from the earlier job and opens that report", async () => {
    api.apiGet.mockResolvedValue(
      page([row({ full_name: "Carried", earlier_report: true, report_link_id: "old-link", progress_state: "not_invited", progress: "Not invited" })]),
    );
    render(<CandidateRankingTable jobId="j1" canOpenReport />);
    const carried = (await screen.findByText("Carried")).closest("tr") as HTMLElement;
    expect(within(carried).getByText("From the earlier job")).toBeTruthy();
    api.apiGet.mockResolvedValueOnce({ overall: { narrative: "Shipped the ledger move." } });
    fireEvent.click(within(carried).getByRole("button", { name: /View the Overall Analysis/ }));
    await screen.findByText("Shipped the ledger move.");
    expect(api.apiGet).toHaveBeenLastCalledWith("/api/v2/vhint/links/old-link");
    // The full report opens in a new tab, like the resume, reading the earlier job's report.
    const full = screen.getByRole("link", { name: /Open the full report of Carried/ });
    expect(full.getAttribute("target")).toBe("_blank");
    expect(full.getAttribute("rel")).toBe("noopener");
    expect(full.getAttribute("href")).toBe("/org/jobs/j1/vhint/link?report=old-link");
  });

  it("names the resume link with the word it shows", async () => {
    api.apiGet.mockResolvedValue(page([row({ full_name: "Mira" })]));
    render(<CandidateRankingTable jobId="j1" canOpenResume />);
    const link = await screen.findByRole("link", { name: "View the resume of Mira, opens in a new tab" });
    expect(link.textContent).toBe("View");
  });

  it("opens a finished report in a new tab, like the resume", async () => {
    api.apiGet.mockResolvedValue(page([unfinished("Mira", { progress_state: "completed", progress: "Report ready", has_report: true })]));
    render(<CandidateRankingTable jobId="j1" canOpenReport />);
    const link = await screen.findByRole("link", { name: /the report of Mira, opens in a new tab/ });
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("href")).toBe("/org/jobs/j1/vhint/l-Mira");
  });

  it("sends again an assessment email that was not delivered, to the address it shows", async () => {
    api.apiGet.mockResolvedValue(
      page([unfinished("Ravi", { email: "ravi@mailbox.in", progress_state: "not_delivered", progress: "Email not delivered", can_send_again: true, can_correct_email: true })]),
    );
    api.apiPost.mockResolvedValue({ queued: true });
    render(<CandidateRankingTable jobId="j1" canSend />);
    const ravi = (await screen.findByText("Ravi")).closest("tr") as HTMLElement;
    expect(within(ravi).getByText("Email not delivered")).toBeTruthy();
    fireEvent.click(within(ravi).getByRole("button", { name: "Send again" }));
    const dialog = await screen.findByRole("dialog");
    const input = within(dialog).getByLabelText("Email address") as HTMLInputElement;
    expect(input.value).toBe("ravi@mailbox.in");
    fireEvent.click(within(dialog).getByRole("button", { name: "Send" }));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/pipeline/applications/l-Ravi/assessment-email", { email: "ravi@mailbox.in" }),
    );
  });

  it("corrects the address of an email that arrived, and never sends it to the same one", async () => {
    api.apiGet.mockResolvedValue(
      page([unfinished("Ravi", { email: "wrong@mailbox.in", progress_state: "invited", progress: "Invitation sent 28 Dec 2026", can_correct_email: true })]),
    );
    api.apiPost.mockResolvedValue({ queued: true });
    render(<CandidateRankingTable jobId="j1" canSend />);
    expect(await screen.findByText("Invitation sent 28 Dec 2026")).toBeTruthy();
    fireEvent.keyDown(screen.getByRole("button", { name: "More for Ravi" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("menuitem", { name: "Correct email" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/the link sent to the earlier one stops working/)).toBeTruthy();
    const send = within(dialog).getByRole("button", { name: "Send" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText("Email address"), { target: { value: "right@mailbox.in" } });
    fireEvent.click(send);
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/pipeline/applications/l-Ravi/assessment-email", { email: "right@mailbox.in" }),
    );
  });

  it("keeps the address of a candidate who has an account", async () => {
    api.apiGet.mockResolvedValue(
      page([unfinished("Ravi", { email: "ravi@mailbox.in", progress_state: "not_delivered", progress: "Email not delivered", can_send_again: true })]),
    );
    render(<CandidateRankingTable jobId="j1" canSend />);
    fireEvent.click(await screen.findByRole("button", { name: "Send again" }));
    const input = within(await screen.findByRole("dialog")).getByLabelText("Email address") as HTMLInputElement;
    expect(input.readOnly).toBe(true);
  });

  it("offers no Send again while the invitation is being sent or was sent", async () => {
    api.apiGet.mockResolvedValue(
      page([
        unfinished("Ravi", { progress_state: "sending", progress: "Sending invitation" }),
        unfinished("Asha", { progress_state: "invited", progress: "Invitation sent 28 Dec 2026" }),
      ]),
    );
    render(<CandidateRankingTable jobId="j1" canSend />);
    expect(await screen.findByText("Sending invitation")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Send again" })).toBeNull();
  });

  it("asks for the report again from a failed one", async () => {
    api.apiGet.mockResolvedValue(page([unfinished("Ravi", { progress_state: "failed", progress: "Report failed" })]));
    api.apiPost.mockResolvedValue({});
    render(<CandidateRankingTable jobId="j1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/api/v2/vhint/links/l-Ravi/retry"));
  });

  const listWidth = (width: number) =>
    vi.stubGlobal(
      "ResizeObserver",
      class {
        constructor(private readonly changed: (entries: { contentRect: { width: number } }[]) => void) {}
        observe() {
          this.changed([{ contentRect: { width } }]);
        }
        disconnect() {}
      },
    );

  // 1020 is the 1366 by 768 laptop with the sidebar open (an owner decision), 934 a 1280 window.
  it.each([1020, 1026])("is the table where its columns fit, %i px", async (width) => {
    listWidth(width);
    api.apiGet.mockResolvedValue(page([row({ full_name: "Asha" })]));
    const { container } = render(<CandidateRankingTable jobId="j1" />);
    await screen.findByText("Asha");
    expect(container.querySelectorAll("thead th")).toHaveLength(7);
    expect(container.querySelector("[data-card]")).toBeNull();
  });

  it.each([272, 474, 834, 934])("is one card per candidate where they do not, %i px, with the same buttons", async (width) => {
    listWidth(width);
    api.apiGet.mockResolvedValue(page([row({ full_name: "Asha" })]));
    const { container } = render(<CandidateRankingTable jobId="j1" canMoveTo={ALL} />);
    await screen.findByText("Asha");
    expect(container.querySelector("table")).toBeNull();
    const card = container.querySelector("[data-card]") as HTMLElement;
    expect(within(card).getByRole("button", { name: "Shortlist" })).toBeTruthy();
  });
});

describe("Send assessments", () => {
  it("shows tick boxes only after it is pressed, for the not yet invited", async () => {
    api.apiGet.mockResolvedValue(page([row({ full_name: "Asha" }), unfinished("Ravi")]));
    render(<CandidateRankingTable jobId="j1" canSend />);
    await screen.findByText("Asha");
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Send assessments" }));
    expect((screen.getByLabelText("Tick Asha") as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByLabelText("Tick Ravi") as HTMLInputElement).disabled).toBe(false);
  });

  it("selects all, confirms in one sentence and sends", async () => {
    api.apiGet.mockImplementation((path: string) =>
      Promise.resolve(path.endsWith("/invitable") ? { link_ids: Array.from({ length: 48 }, (_, i) => `l${i}`) } : page([unfinished("Ravi")])),
    );
    api.apiPost.mockResolvedValue({ invited: 48, skipped: [] });
    render(<CandidateRankingTable jobId="j1" canSend />);
    await screen.findByText("Ravi");
    fireEvent.click(screen.getByRole("button", { name: "Send assessments" }));
    fireEvent.click(screen.getByRole("button", { name: "Select all" }));
    await screen.findByText("48 selected");
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(screen.getByText("48 candidates will receive the assessment email.")).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/credit/i);
    fireEvent.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/pipeline/jobs/j1/select-candidates", {
      link_ids: Array.from({ length: 48 }, (_, i) => `l${i}`),
    }));
  });

  it("keeps the ticks when the team presses Next", async () => {
    api.apiGet.mockImplementation((path: string) =>
      Promise.resolve(
        path.includes("page=2")
          ? page([unfinished("Two")], { page: 2, total_pages: 2, has_previous: true })
          : page([unfinished("One")], { total_pages: 2, has_next: true }),
      ),
    );
    render(<CandidateRankingTable jobId="j1" canSend />);
    await screen.findByText("One");
    fireEvent.click(screen.getByRole("button", { name: "Send assessments" }));
    fireEvent.click(screen.getByLabelText("Tick One"));
    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    fireEvent.click(await screen.findByLabelText("Tick Two"));
    expect(screen.getByText("2 selected")).toBeTruthy();
  });
});

describe("Compare candidates", () => {
  it("takes 2 to 10 finished candidates and an eleventh cannot be ticked", async () => {
    const rows = Array.from({ length: 11 }, (_, i) => row({ link_id: `c${i}`, full_name: `Cand ${String.fromCharCode(65 + i)}` }));
    api.apiGet.mockResolvedValue(page(rows));
    render(<CandidateRankingTable jobId="j1" canCompare canOpenReport />);
    await screen.findByText("Cand A");
    fireEvent.click(screen.getByRole("button", { name: "Compare candidates" }));
    fireEvent.click(screen.getByLabelText("Tick Cand A"));
    expect((screen.getByRole("button", { name: "Compare" }) as HTMLButtonElement).disabled).toBe(true);
    rows.slice(1, 10).forEach((r) => fireEvent.click(screen.getByLabelText(`Tick ${r.full_name}`)));
    expect((screen.getByLabelText("Tick Cand K") as HTMLInputElement).disabled).toBe(true);
    api.apiGet.mockResolvedValueOnce({
      results: [{ link_id: "c1", full_name: "Cand B", vhint_grade: "Very High", reason: "Led the move." }],
    });
    fireEvent.click(screen.getByRole("button", { name: "Compare" }));
    expect(screen.getByText("10 candidates selected.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "OK" }));
    await screen.findByText("Led the move.");
    expect(String(api.apiGet.mock.calls.at(-1)?.[0])).toMatch(/^\/jobs\/j1\/candidates\/compare\?link_ids=c0/);
    const open = screen.getByRole("link", { name: /Open the report of Cand B, opens in a new tab/ });
    expect(open.getAttribute("target")).toBe("_blank");
    expect(open.getAttribute("href")).toBe("/org/jobs/j1/vhint/c1");
  });
});

describe("Profile", () => {
  it("shows the email address as a mailto link", async () => {
    api.apiGet.mockResolvedValue(page([row({ full_name: "Asha", email: "asha@example.com" })]));
    render(<CandidateRankingTable jobId="j1" />);
    fireEvent.keyDown(await screen.findByRole("button", { name: "More for Asha" }), { key: "Enter" });
    fireEvent.click(screen.getByRole("menuitem", { name: "Profile" }));
    const link = screen.getByRole("link", { name: "asha@example.com" });
    expect(link.getAttribute("href")).toBe("mailto:asha@example.com");
    expect(screen.getByText("Email")).toBeTruthy();
  });
});

describe("Action", () => {
  it("shortlists in one click", async () => {
    api.apiGet.mockResolvedValue(page([row({ link_id: "a", full_name: "Asha" })]));
    api.apiPost.mockResolvedValue({});
    render(<CandidateRankingTable jobId="j1" canMoveTo={ALL} />);
    fireEvent.click(await screen.findByRole("button", { name: "Shortlist" }));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/pipeline/applications/a/change-status", { status: "shortlisted" }),
    );
  });

  it("needs one reason for Not shortlisted, and the text for Other", async () => {
    api.apiGet.mockResolvedValue(page([row({ link_id: "a", full_name: "Asha" })]));
    api.apiPost.mockResolvedValue({});
    render(<CandidateRankingTable jobId="j1" canMoveTo={ALL} />);
    fireEvent.click(await screen.findByRole("button", { name: "Not shortlisted" }));
    const save = screen.getByRole("button", { name: "Save" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    fireEvent.click(screen.getByLabelText("Other"));
    expect(save.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("The reason"), { target: { value: "Budget frozen" } });
    fireEvent.click(save);
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/pipeline/applications/a/change-status", {
        status: "rejected",
        reason: "other",
        remarks: "Budget frozen",
      }),
    );
  });

  it("after Shortlist offers the next steps from the same control", async () => {
    api.apiGet.mockResolvedValue(
      page([
        row({
          full_name: "Asha",
          status: "shortlisted",
          decision_label: "Shortlisted",
          decision_options: [
            { status: "interview_scheduled", label: "Interview" },
            { status: "offer_extended", label: "Offer" },
          ],
        }),
      ]),
    );
    render(<CandidateRankingTable jobId="j1" canMoveTo={ALL} />);
    const control = await screen.findByRole("button", { name: /^Shortlisted\. Next step for Asha/ });
    fireEvent.keyDown(control, { key: "Enter" });
    expect(screen.getAllByRole("menuitem").map((i) => i.textContent)).toEqual(["Interview", "Offer"]);
  });
});
