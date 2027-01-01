// @vitest-environment jsdom

/**
 * The Candidates page (build document 2026-12-27, section 10): a job selector
 * synced to `?job=`, one list with seven columns, Add candidates holding the
 * upload, AI matching and the filters, and what the person may do on the
 * chosen job.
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
vi.mock("@/components/ppi-report-modal", () => ({ PPIReportModal: () => null }));
vi.mock("@/components/assessment-transcript", () => ({ AssessmentTranscriptModal: () => null }));
vi.mock("@/components/ai-matching", () => ({ AiMatchingPanel: () => <p>AI matching panel</p> }));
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
  DialogFooter: ({ children }: { children: React.ReactNode }) => <footer>{children}</footer>,
}));
vi.mock("@/components/ui/sheet", () => ({
  Sheet: ({ open, children }: { open: boolean; children: React.ReactNode }) =>
    open ? <div role="dialog" aria-label="Add candidates">{children}</div> : null,
  SheetContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetDescription: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  SheetHeader: ({ children }: { children: React.ReactNode }) => <header>{children}</header>,
  SheetTitle: ({ children }: { children: React.ReactNode }) => <h2>{children}</h2>,
}));

import { CandidateDashboard } from "./candidate-dashboard";

const JOBS = [
  { id: "j1", title: "Platform Engineer", department: "Engineering", requirement_period: "", ratified_at: "2026-12-20T00:00:00Z" },
  { id: "j2", title: "Data Analyst", department: "Finance", requirement_period: "", ratified_at: "2026-12-20T00:00:00Z" },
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
    has_report: true,
    status: "assessment_completed",
    source_type: "applied",
    source_type_label: "Applied",
    applicant_label: null,
    ai_match_status: "scored",
    ai_match_label: "Highly Matching",
    ai_match_status_word: null,
    ai_match_stale: false,
    evidence_tags: [],
    provenance: [],
    profile_age: "new",
    profile_age_label: "",
    review_charged: false,
    vhint_grade: "High",
    join_grade: "Medium",
    compensation_label: "Matching",
    progress_state: "finished",
    progress: null,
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
    expected_pay: "18 LPA",
    notice_period: "30 days",
    education: "B.Tech",
    validation_answers: [],
    ...overrides,
  } as RankedCandidate;
}

function rankedPage(rows: RankedCandidate[]): RankedCandidatesResponse {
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
    under_process: 1,
  };
}

const ROWS = [
  candidate({ link_id: "l-asha", full_name: "Asha Applied" }),
  candidate({
    link_id: "l-ravi",
    full_name: "Ravi Invited",
    status: "assessment_invited",
    has_resume: false,
    has_report: false,
    vhint_grade: null,
    join_grade: null,
    progress_state: "invited",
    progress: "Invitation sent 28 Dec 2026",
    can_compare: false,
    decision_options: [],
  }),
];

function route(path: string) {
  if (path.startsWith("/jobs?")) return Promise.resolve(JOBS);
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

/** What a row's menu holds, opened the way a keyboard opens it. */
function menuOf(name: string) {
  fireEvent.keyDown(screen.getByRole("button", { name: `More for ${name}` }), { key: "Enter" });
  return screen.getAllByRole("menuitem").map((item) => item.textContent);
}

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
  });

  it("writes the chosen job back to the URL", async () => {
    render(<CandidateDashboard />);
    fireEvent.change(await screen.findByLabelText("Job"), { target: { value: "j2" } });
    expect(nav.replace).toHaveBeenCalledWith("/org/candidates?job=j2", { scroll: false });
  });

  it("opens an archived job that a link names, and never chooses one by itself", async () => {
    const archived = { ...JOBS[0], id: "j-old", title: "Talent Partner", archived_at: "2026-12-01T00:00:00Z" };
    api.apiGet.mockImplementation((path: string) =>
      path.startsWith("/jobs?") ? Promise.resolve([archived, ...JOBS]) : route(path)
    );
    render(<CandidateDashboard />);
    await waitFor(() => expect(candidateCalls()[0]).toContain(`/jobs/${JOBS[0].id}/`));
    cleanup();
    api.apiGet.mockClear();
    nav.search = "job=j-old";
    render(<CandidateDashboard />);
    await waitFor(() => expect(candidateCalls()[0]).toContain("/jobs/j-old/"));
    expect(screen.queryByText("This job is not available")).toBeNull();
    expect(screen.getByRole("option", { name: /Talent Partner.*archived/ })).toBeTruthy();
  });

  it("opens a job older than the server's first page", async () => {
    const many = Array.from({ length: 205 }, (_, n) => ({ ...JOBS[0], id: `job-${n}` }));
    api.apiGet.mockImplementation((path: string) => {
      if (!path.startsWith("/jobs?")) return route(path);
      const query = new URLSearchParams(path.split("?")[1]);
      const skip = Number(query.get("skip") ?? 0);
      return Promise.resolve(many.slice(skip, skip + Number(query.get("limit") ?? 100)));
    });
    nav.search = "job=job-204";
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    expect(screen.queryByText("This job is not available")).toBeNull();
  });

  it("offers to read the jobs again when the list fails", async () => {
    let down = true;
    api.apiGet.mockImplementation((path: string) =>
      path.startsWith("/jobs?") && down ? Promise.reject(new Error("The server is busy.")) : route(path)
    );
    render(<CandidateDashboard />);
    expect(await screen.findByText("Your jobs could not be loaded")).toBeTruthy();
    down = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Asha Applied")).toBeTruthy();
    expect(screen.queryByText("Your jobs could not be loaded")).toBeNull();
  });

  it("says so when the linked job is not one the caller can see", async () => {
    nav.search = "job=someone-elses";
    render(<CandidateDashboard />);
    expect(await screen.findByText("This job is not available")).toBeTruthy();
    expect(candidateCalls()).toEqual([]);
  });
});

describe("the header search's link", () => {
  const searches = () => candidateCalls().map((path) => new URLSearchParams(path.split("?")[1]).get("search"));

  it("asks for the searched person only, says so, and can be cleared", async () => {
    nav.search = "job=j2&search=Asha%20Applied";
    const { rerender } = render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    expect(searches().length).toBeGreaterThan(0);
    expect(searches().every((name) => name === "Asha Applied")).toBe(true);
    expect(screen.getByText('Only candidates whose name contains "Asha Applied" are shown.')).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Show all candidates" }));
    expect(nav.replace).toHaveBeenCalledWith("/org/candidates?job=j2", { scroll: false });
    nav.search = "job=j2";
    rerender(<CandidateDashboard />);
    await waitFor(() => expect(searches().at(-1)).toBeNull());
    expect(screen.queryByRole("button", { name: "Show all candidates" })).toBeNull();
  });

  it("follows a second search made from the same page", async () => {
    nav.search = "job=j1&search=Asha";
    const { rerender } = render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    nav.search = "job=j1&search=Ravi";
    rerender(<CandidateDashboard />);
    await waitFor(() => expect(searches().at(-1)).toBe("Ravi"));
  });

  it("does not carry the name to another job", async () => {
    nav.search = "job=j1&search=Asha";
    render(<CandidateDashboard />);
    fireEvent.change(await screen.findByLabelText("Job"), { target: { value: "j2" } });
    expect(nav.replace).toHaveBeenCalledWith("/org/candidates?job=j2", { scroll: false });
  });
});

describe("what the person may do on the chosen job", () => {
  it("follows the job, not the account: view alone offers no write and no report", async () => {
    granted.caps = new Set(["view_review_screen", "view_candidate_ratings"]);
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    for (const gone of [/Send assessments/, /Compare candidates/, /^Shortlist$/, /^View the Overall/]) {
      expect(screen.queryByRole("button", { name: gone }), String(gone)).toBeNull();
    }
    expect(screen.getAllByText("Inactive").length).toBeGreaterThan(0);
  });

  it("says so when the role may not read candidate profiles, instead of a failed table", async () => {
    granted.caps = new Set();
    render(<CandidateDashboard />);
    expect(await screen.findByText("Your role on this job does not include candidate profiles")).toBeTruthy();
    expect(screen.queryByText("Could not load candidates")).toBeNull();
  });

  it("names the session notes Conversation notes, never an integrity review", async () => {
    granted.caps = new Set(["view_review_screen", "view_candidate_reports", "integrity_disposition"]);
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const items = menuOf("Asha Applied");
    expect(items).toContain("Conversation notes");
    expect(items.join(" ")).not.toMatch(/integrity/i);
  });

  it("offers Conversation notes only once the assessment is finished", async () => {
    granted.caps = new Set(["view_review_screen", "view_candidate_reports"]);
    render(<CandidateDashboard />);
    await screen.findByText("Ravi Invited");
    expect(menuOf("Ravi Invited")).not.toContain("Conversation notes");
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

describe("the list", () => {
  it("has the seven columns and the number under process above it", async () => {
    const { container } = render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const headers = Array.from(container.querySelectorAll("thead th")).map((th) => (th.textContent ?? "").trim());
    expect(headers).toEqual(["Name", "AI Match", "V-HINT", "Join", "Compensation", "Resume", "Action"]);
    expect(screen.getByText("1 under process")).toBeTruthy();
    expect(container.querySelectorAll("colgroup col").length).toBe(7);
  });

  it("links each resume, in a new tab, and shows a dash when there is none", async () => {
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    const asha = screen.getByText("Asha Applied").closest("tr") as HTMLElement;
    const link = within(asha).getByRole("link", { name: /resume/i });
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("href")).toContain("profile");
    const ravi = screen.getByText("Ravi Invited").closest("tr") as HTMLElement;
    expect(within(ravi).queryByRole("link", { name: /resume/i })).toBeNull();
  });

  it("offers no upload on a job that is not published, and says why", async () => {
    granted.caps = new Set(["view_review_screen", "upload_resumes"]);
    api.apiGet.mockImplementation((path: string) =>
      path.startsWith("/jobs?") ? Promise.resolve([{ ...JOBS[0], ratified_at: null }]) : route(path),
    );
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    fireEvent.click(screen.getByRole("button", { name: /Add candidates/ }));
    expect(screen.getByText(/Publish this job first\. Resumes can be uploaded only after the job is published\./)).toBeTruthy();
    expect(screen.queryByText("Upload Candidate Data Bank")).toBeNull();
  });

  it("keeps upload, AI matching and the filters behind Add candidates", async () => {
    granted.caps = new Set(["view_review_screen", "upload_resumes", "trigger_matching", "view_candidate_ratings"]);
    render(<CandidateDashboard />);
    await screen.findByText("Asha Applied");
    expect(screen.queryByText("Upload Candidate Data Bank")).toBeNull();
    expect(screen.queryByLabelText("AI Match")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Add candidates/ }));
    expect(screen.getByText("Upload Candidate Data Bank")).toBeTruthy();
    expect(screen.getByText("AI matching panel")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("AI Match"), { target: { value: "Matching" } });
    fireEvent.change(screen.getByLabelText("Source"), { target: { value: "databank" } });
    await waitFor(() => {
      const last = new URLSearchParams(candidateCalls().at(-1)?.split("?")[1]);
      expect(last.get("ai_match")).toBe("Matching");
      expect(last.get("source_type")).toBe("databank");
    });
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
    fireEvent.click(screen.getByRole("button", { name: /AI Match details for Asha Applied$/ }));

    nav.search = "job=j2";
    rerender(<CandidateDashboard />);
    expect(screen.queryByText("Asha Applied")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();

    await waitFor(() => expect(answers.j2).toBeTruthy());
    await act(async () =>
      answers.j2(rankedPage([candidate({ link_id: "l-swati", full_name: "Swati Analyst" })]))
    );
    await act(async () => answers.j1(rankedPage(ROWS)));
    expect(screen.getByText("Swati Analyst")).toBeTruthy();
    expect(screen.queryByText("Asha Applied")).toBeNull();
  });
});
