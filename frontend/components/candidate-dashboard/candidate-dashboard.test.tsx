// @vitest-environment jsdom

/**
 * The Candidates page (owner, 2026-12-21): a job selector synced to `?job=`,
 * the table for that job with every column the owner listed and a resume
 * link, cells that wrap rather than force a sideways scroll, server-side
 * filters, and "tick, then Send assessment invitations" just above the table.
 */

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Job, RankedCandidate, RankedCandidatesResponse } from "@/lib/types";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiFetch: vi.fn(),
  API_BASE: "http://api.test",
}));
const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
const toastApi = vi.hoisted(() => ({ toast: vi.fn() }));
const granted = vi.hoisted(() => ({ caps: new Set<string>() }));

vi.mock("@/lib/api", () => api);
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace }),
  usePathname: () => "/org/candidates",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: () => true, loading: false }),
}));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toastApi }));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/components/pipeline-status", async (original) => ({
  ...(await original<typeof import("@/components/pipeline-status")>()),
  PipelineFunnel: () => null,
}));
vi.mock("@/components/ppi-report-modal", () => ({ PPIReportModal: () => null }));
vi.mock("@/components/assessment-transcript", () => ({ AssessmentTranscriptModal: () => null }));
vi.mock("@/components/email-composition-modal", () => ({ EmailCompositionModal: () => null }));
vi.mock("@/components/candidate-team-review-modal", () => ({ CandidateTeamReviewModal: () => null }));
vi.mock("@/components/databank-upload", () => ({
  DatabankUpload: () => <button type="button">Upload Candidate Data Bank</button>,
}));
vi.mock("./panels", () => ({ ReadyPickProfilePanel: () => null, StageSheet: () => null }));
vi.mock("@/components/ui/dialog", () => ({
  Dialog: ({ open, children }: { open: boolean; children: React.ReactNode }) =>
    open ? <div role="dialog">{children}</div> : null,
  DialogContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  DialogDescription: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  DialogHeader: ({ children }: { children: React.ReactNode }) => <header>{children}</header>,
  DialogTitle: ({ children }: { children: React.ReactNode }) => <h2>{children}</h2>,
}));

import { CandidateDashboard } from "./candidate-dashboard";

const JOBS = [
  { id: "j1", title: "Platform Engineer", department: "Engineering", requirement_period: "" },
  { id: "j2", title: "Data Analyst", department: "Finance", requirement_period: "" },
] as unknown as Job[];

function candidate(overrides: Partial<RankedCandidate>): RankedCandidate {
  return {
    link_id: "link",
    candidate_id: "cand",
    full_name: "Somebody",
    reference_code: "K7QP-2M4X-9TB1",
    email: null,
    source: null,
    archived_at: null,
    profile_id: "profile",
    has_resume: true,
    resume_filename: "resume.pdf",
    resume_mime_type: "application/pdf",
    has_report: false,
    status: "applied",
    source_type: "applied",
    source_type_label: "Applied",
    applicant_label: null,
    ai_match_label: "Highly Matching",
    ai_match_status_word: null,
    ai_match_stale: false,
    evidence_tags: [],
    provenance: [],
    profile_age: "new",
    profile_age_label: "",
    is_new_candidate: false,
    review_charged: false,
    allowed_transitions: [],
    allowed_transition_options: [],
    ctc_match_label: "Within range",
    notice_period_label: "Immediate",
    education_match_label: "Matches",
    bgv_status_label: "Not Required",
    validation_answers: [],
    ...overrides,
  } as RankedCandidate;
}

function rankedPage(rows: RankedCandidate[]): RankedCandidatesResponse {
  return {
    job_id: "j1",
    grade: "non_managerial",
    ranking_header: "Resume check only. Real skills are tested in the assessment.",
    results: rows,
    total: rows.length,
    page: 1,
    page_size: 25,
    total_pages: 1,
    has_next: false,
    has_previous: false,
    range_start: 1,
    range_end: rows.length,
    new_candidate_count: 0,
  } as RankedCandidatesResponse;
}

const ROWS = [
  candidate({ link_id: "l-asha", full_name: "Asha Applied" }),
  candidate({
    link_id: "l-ravi",
    full_name: "Ravi Invited",
    status: "assessment_invited",
    has_resume: false,
  }),
];

function route(path: string) {
  if (path === "/jobs") return Promise.resolve(JOBS);
  if (path === "/companies/me/profile") return Promise.resolve({ company_name: "Acme" });
  if (path.endsWith("/access")) {
    return Promise.resolve({ permissions: [...granted.caps], job_role: "recruiter", reach: "assigned" });
  }
  if (path.startsWith("/jobs/")) return Promise.resolve(rankedPage(ROWS));
  return Promise.reject(new Error(`unexpected ${path}`));
}

function candidateCalls(): string[] {
  return api.apiGet.mock.calls
    .map(([path]) => String(path))
    .filter((path) => /^\/jobs\/[^/]+\/candidates/.test(path));
}

afterEach(cleanup);
beforeEach(() => {
  api.apiGet.mockReset().mockImplementation(route);
  api.apiPost.mockReset();
  nav.replace.mockReset();
  nav.search = "";
  toastApi.toast.mockReset();
  granted.caps = new Set(["send_outreach", "view_review_screen"]);
});

describe("the job selector", () => {
  it("defaults to the first job and lists every visible job", async () => {
    render(<CandidateDashboard />);
    const select = (await screen.findByLabelText("Job")) as HTMLSelectElement;
    expect(select.value).toBe("j1");
    expect(Array.from(select.options).map((o) => o.textContent)).toEqual([
      "Platform Engineer, Engineering",
      "Data Analyst, Finance",
    ]);
    await screen.findByText("Asha Applied");
    expect(candidateCalls()[0]).toMatch(/^\/jobs\/j1\/candidates\?/);
  });

  it("reads the job from ?job= so a view is linkable", async () => {
    nav.search = "job=j2";
    render(<CandidateDashboard />);
    const select = (await screen.findByLabelText("Job")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("j2"));
    await screen.findByText("Asha Applied");
    expect(candidateCalls().every((path) => path.startsWith("/jobs/j2/"))).toBe(true);
    expect(screen.getByRole("heading", { name: "Data Analyst" })).toBeTruthy();
  });

  it("writes the chosen job back to the URL", async () => {
    render(<CandidateDashboard />);
    fireEvent.change(await screen.findByLabelText("Job"), { target: { value: "j2" } });
    expect(nav.replace).toHaveBeenCalledWith("/org/candidates?job=j2", { scroll: false });
  });

  it("says so when the linked job is not one the caller can see", async () => {
    nav.search = "job=someone-elses";
    render(<CandidateDashboard />);
    expect(await screen.findByText("This job is not available")).toBeTruthy();
    expect(candidateCalls()).toEqual([]);
  });
});

describe("what the person may do on the chosen job", () => {
  it("follows the job, not the account: view alone offers no write and no report", async () => {
    granted.caps = new Set(["view_candidate_ratings"]);
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    for (const gone of [/Upload/, /Run AI matching/, /Send assessment invitations/, /V-HINT/, /Q&A/, /Candidate Evidence/, /^Review$/]) {
      expect(screen.queryByRole("button", { name: gone }), String(gone)).toBeNull();
    }
    expect(screen.queryByRole("columnheader", { name: "Actions" })).toBeNull();
  });

  it("separates the report from the answers behind it, and from sharing it", async () => {
    granted.caps = new Set(["view_candidate_reports"]);
    render(<CandidateDashboard />);
    await waitFor(() => expect(screen.getAllByRole("button", { name: /V-HINT/ })).toHaveLength(2));
    expect(screen.queryByRole("button", { name: "Q&A" })).toBeNull();
    // Reading is not sharing.
    expect(screen.queryByRole("button", { name: "Share" })).toBeNull();
    cleanup();
    granted.caps = new Set(["view_candidate_reports", "share_reports"]);
    render(<CandidateDashboard />);
    await waitFor(() => expect(screen.getAllByRole("button", { name: "Share" })).toHaveLength(2));
  });

  it("shows nothing of a job whose team they have left", async () => {
    api.apiGet.mockImplementation((path: string) =>
      path.endsWith("/access")
        ? Promise.reject(Object.assign(new Error("Not found"), { status: 404 }))
        : route(path)
    );
    render(<CandidateDashboard />);
    expect(await screen.findByText("This job is not available")).toBeTruthy();
    expect(screen.queryByText("Asha Applied")).toBeNull();
  });
});

describe("the table", () => {
  it("has every column the owner listed, in one row of headers", async () => {
    granted.caps = new Set(["send_outreach", "decide_profile", "view_candidate_reports", "view_detailed_analysis"]);
    const { container } = render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const headers = Array.from(container.querySelectorAll("thead th"))
      .map((th) => (th.textContent ?? "").trim())
      .filter(Boolean);
    expect(headers).toEqual([
      "Candidate",
      "AI Match",
      "CTC Match",
      "Notice Period",
      "Education",
      "BGV Status",
      "Status",
      "Resume",
      "Reports",
      "Actions",
    ]);
    const asha = screen.getByText("Asha Applied").closest("tr") as HTMLElement;
    // Source sits under the name; the reports are grouped in one cell.
    const who = asha.querySelector('td[data-label="Candidate"]') as HTMLElement;
    expect(within(who).getByText("Applied")).toBeTruthy();
    expect(within(asha).getByRole("button", { name: /V-HINT pending/ })).toBeTruthy();
    expect(within(asha).getByRole("button", { name: /Q&A/ })).toBeTruthy();
    expect(within(asha).getByRole("button", { name: /Validation/ })).toBeTruthy();
  });

  it("links each resume, in a new tab, and says None when there is none", async () => {
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const asha = screen.getByText("Asha Applied").closest("tr") as HTMLElement;
    const link = within(asha).getByRole("link", { name: /resume/i });
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("href")).toContain("profile");
    const ravi = screen.getByText("Ravi Invited").closest("tr") as HTMLElement;
    expect(within(ravi).queryByRole("link", { name: /resume/i })).toBeNull();
    expect(within(ravi).getByRole("button", { name: "None" })).toBeTruthy();
  });

  it("fixes the column widths and wraps text, with no forced minimum width", async () => {
    const { container } = render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const table = container.querySelector("table") as HTMLTableElement;
    expect(table.className).toContain("table-fixed");
    expect(table.className).not.toMatch(/min-w-\[/);
    // One width per header, from one list.
    expect(container.querySelectorAll("colgroup col").length).toBe(
      container.querySelectorAll("thead th").length
    );
    const cell = screen.getAllByText("Within range")[0].closest("td") as HTMLElement;
    expect(cell.className).toContain("break-words");
    // Narrow widths stack each row into a card that names every field.
    expect(cell.getAttribute("data-label")).toBe("CTC Match");
    // The vague lines are gone.
    expect(screen.queryByText(/Resume check only/)).toBeNull();
    expect(screen.queryByText(/job settings and candidates/)).toBeNull();
  });

  it("sends the filters to the server", async () => {
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    fireEvent.change(screen.getByLabelText("AI Match"), { target: { value: "Matching" } });
    fireEvent.change(screen.getByLabelText("Source"), { target: { value: "databank" } });
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "shortlisted" } });
    await waitFor(() => {
      const last = new URLSearchParams(candidateCalls().at(-1)?.split("?")[1]);
      expect(last.get("ai_match")).toBe("Matching");
      expect(last.get("source_type")).toBe("databank");
      expect(last.get("status")).toBe("shortlisted");
    });
  });

  it("invites the ticked applicants from the bar just above the table", async () => {
    api.apiPost.mockResolvedValue({ invited: 1, skipped: [] });
    const { container } = render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const send = screen.getByRole("button", { name: /Send assessment invitations/ });
    expect((send as HTMLButtonElement).disabled).toBe(true);

    // The bar comes before the table in reading order.
    const bar = screen.getByRole("group", { name: "Selected candidates" });
    const table = container.querySelector("table") as HTMLElement;
    expect(bar.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    fireEvent.click(screen.getByLabelText("Select Asha Applied"));
    fireEvent.click(screen.getByLabelText("Select Ravi Invited"));
    // Only the one still at Applied can be invited.
    await waitFor(() => expect(send.textContent).toContain("(1)"));
    fireEvent.click(send);
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/pipeline/jobs/j1/select-candidates", {
        link_ids: ["l-asha"],
      })
    );
  });
});

describe("changing the job", () => {
  it("takes the last job's rows away at once and never brings them back", async () => {
    const answers: Record<string, (value: unknown) => void> = {};
    api.apiGet.mockImplementation((path: string) => {
      const job = /^\/jobs\/([^/]+)\/candidates/.exec(path)?.[1];
      return job ? new Promise((resolve) => (answers[job] = resolve)) : route(path);
    });
    const { rerender } = render(<CandidateDashboard />);
    await waitFor(() => expect(answers.j1).toBeTruthy());
    await act(async () => answers.j1(rankedPage(ROWS)));
    fireEvent.click(screen.getByRole("button", { name: "AI Match details for Asha Applied" }));

    nav.search = "job=j2";
    rerender(<CandidateDashboard />);
    expect(screen.queryByText("Asha Applied")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();

    await waitFor(() => expect(answers.j2).toBeTruthy());
    await act(async () =>
      answers.j2(rankedPage([candidate({ link_id: "l-zoya", full_name: "Zoya Analyst" })]))
    );
    await act(async () => answers.j1(rankedPage(ROWS)));
    expect(screen.getByText("Zoya Analyst")).toBeTruthy();
    expect(screen.queryByText("Asha Applied")).toBeNull();
  });
});
