// @vitest-environment jsdom
//
// The ranked candidate table on the Candidates page.
//
// What is pinned here is what the TABLE owns: it no longer prints the server's
// ordering sentence (owner, 2026-12-21), it renders rows in the server's order (no client sort),
// the AI Match column is a word that opens its evidence, the job's two skill
// lists have a column each, the not-assessed and not-yet-checked states say so,
// an action that is not available yet keeps its place and says why, and nothing
// the table renders in a row carries a percentage or a digit of its own making.
// What the page LOOKS like is measured by `scripts/candidates-layout.mjs`.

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
// Stable across renders: the table lists `toast` in its fetch callback's
// dependencies, and a fresh function per render would refetch for ever.
const toastApi = vi.hoisted(() => ({ toast: vi.fn() }));

vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => ({ can: () => true }) }));
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => toastApi }));
vi.mock("@/components/candidate-team-review-modal", () => ({
  CandidateTeamReviewModal: () => null,
}));
vi.mock("@/components/ui/dialog", () => ({
  Dialog: ({ open, children }: { open: boolean; children: React.ReactNode }) =>
    open ? <div role="dialog">{children}</div> : null,
  DialogContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  DialogDescription: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  DialogHeader: ({ children }: { children: React.ReactNode }) => <header>{children}</header>,
  DialogTitle: ({ children }: { children: React.ReactNode }) => <h2>{children}</h2>,
}));

import { CandidateRankingTable } from "./candidate-ranking-table";

const HEADER =
  "Assessed candidates are ranked mostly on their Tatva Assessment. Everyone else is a resume check only.";

function row(overrides: Partial<RankedCandidate>): RankedCandidate {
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
    report_ready_at: null,
    application_source: "direct",
    source_type: "applied",
    source_type_label: "Applied",
    applicant_label: null,
    profile_age: "new",
    profile_age_label: "New Profile",
    is_new_candidate: false,
    review_charged: false,
    status: "applied",
    stage_label: "Applied",
    status_updated_at: null,
    allowed_transitions: [],
    allowed_transition_options: [],
    validation_answers: [],
    vhint_report_status: "Not available",
    proctoring_report_status: "Not available",
    // Server words with no digit in them, so the sweep below tests what the
    // TABLE adds. A real notice label ("Within 30 days") does carry digits:
    // it is the candidate's application answer, not a score, and it is the
    // server's text rendered as given.
    ctc_match_label: "Within range",
    notice_period_label: "Immediate",
    education_match_label: "Match",
    bgv_status: "not_started",
    bgv_status_label: "Not Started",
    ai_match_status: "pending",
    ai_match_label: null,
    ai_match_status_word: null,
    evidence_tags: [],
    provenance: [],
    ai_match_stale: false,
    ...overrides,
  } as RankedCandidate;
}

// Deliberately NOT in any order a client could compute: a pending row first,
// then the best grade, then a not-assessed row, then a stale legacy grade.
const ROWS: RankedCandidate[] = [
  row({
    link_id: "link-zed",
    full_name: "Zed Pending",
    status: "sourced",
    stage_label: "Sourced",
    source_type: "databank",
    source_type_label: "Databank",
    applicant_label: "Databank, not an applicant",
    ai_match_status: "pending",
    ai_match_status_word: "Not checked yet",
    provenance: ["AI Matching has not read this resume yet."],
  }),
  row({
    link_id: "link-asha",
    full_name: "Asha Scored",
    ai_match_status: "scored",
    ai_match_label: "Highly Matching",
    evidence_tags: [
      { text: "Python", polarity: "positive", skill_group: "must_have", shown_in_row: true },
      { text: "SQL", polarity: "positive", skill_group: "must_have", shown_in_row: true },
      { text: "Kafka", polarity: "positive", skill_group: "nice_to_have", shown_in_row: true },
      { text: "Kubernetes", polarity: "negative", skill_group: "must_have", shown_in_row: true },
      { text: "Payments background", polarity: "positive", skill_group: null, shown_in_row: false },
    ],
    provenance: [
      "Resume check: skills, experience and the role, read from the resume.",
      "Application answers: expected pay within range, available immediately.",
    ],
  }),
  row({
    link_id: "link-mira",
    full_name: "Mira Unassessed",
    ai_match_status: "not_assessed",
    ai_match_status_word: "Not assessed",
    provenance: ["No readable resume text."],
  }),
  row({
    link_id: "link-arun",
    full_name: "Arun Legacy",
    ai_match_status: "legacy",
    ai_match_label: "Partly Matching",
    ai_match_stale: true,
    provenance: ["Checked before evidence tags existed. Run AI Matching to refresh."],
  }),
];

function page(overrides: Partial<RankedCandidatesResponse> = {}): RankedCandidatesResponse {
  return {
    job_id: "job-1",
    grade: "non_managerial",
    ranking_header: HEADER,
    results: ROWS,
    total: ROWS.length,
    page: 1,
    page_size: 25,
    total_pages: 1,
    has_next: false,
    has_previous: false,
    range_start: 1,
    range_end: ROWS.length,
    new_candidate_count: 0,
    ...overrides,
  };
}

/** Every text node inside the table body, minus the reference code, which is
 *  an identifier label (letters and digits by design), not a signal. */
function bodyText(container: HTMLElement): string {
  const body = container.querySelector("tbody");
  if (!body) throw new Error("the table has no body");
  const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
  const parts: string[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.parentElement?.closest("[data-reference-code]")) continue;
    parts.push(node.textContent ?? "");
  }
  return parts.join(" ");
}

async function renderTable(response = page()) {
  api.apiGet.mockResolvedValue(response);
  const utils = render(
    <CandidateRankingTable
      jobId="job-1"
      onOpenReport={vi.fn()}
      onOpenTranscript={vi.fn()}
    />,
  );
  await screen.findByText("Asha Scored");
  return utils;
}

afterEach(cleanup);
beforeEach(() => {
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  toastApi.toast.mockReset();
});

describe("CandidateRankingTable", () => {
  it("does not print the server's ordering sentence above the table", async () => {
    await renderTable(
      page({ ranking_header: "Resume check only. Real skills are tested in the assessment." })
    );
    expect(screen.queryByTestId("ranking-header")).toBeNull();
    expect(screen.queryByText(/Resume check only/)).toBeNull();
  });

  it("keeps the server's row order and never sorts on the client", async () => {
    const { container } = await renderTable();
    const names = Array.from(container.querySelectorAll("[data-candidate-name]"));
    expect(names.map((name) => name.textContent)).toEqual([
      "Zed Pending",
      "Asha Scored",
      "Mira Unassessed",
      "Arun Legacy",
    ]);
  });

  it("shows no percentage and no digit anywhere in the rows", async () => {
    const { container } = await renderTable();
    const text = bodyText(container);
    expect(text).not.toMatch(/%/);
    expect(text).not.toMatch(/\d/);
    // The retired columns are gone from the header too.
    const headers = Array.from(container.querySelectorAll("thead th")).map(
      (th) => (th.textContent ?? "").trim(),
    );
    expect(headers).toContain("AI Match");
    expect(headers).not.toContain("Match");
    expect(headers.join(" | ")).not.toMatch(/AI Rating|%/);
  });

  it("puts each of the job's skill lists in its own column, with screen reader prefixes", async () => {
    await renderTable();
    const asha = screen.getByText("Asha Scored").closest("tr") as HTMLElement;
    expect(within(asha).getByText("Highly Matching")).toBeTruthy();
    const headers = screen.getAllByRole("columnheader").map((th) => th.textContent);
    const cell = (label: string) => asha.querySelectorAll("td")[headers.indexOf(label)];
    expect(Array.from(cell("Must-have").querySelectorAll("[data-polarity]")).map((tag) => tag.textContent)).toEqual([
      "Evidenced: Python",
      "Evidenced: SQL",
      "Not evidenced: Kubernetes",
    ]);
    expect(cell("Nice-to-have").textContent).toBe("Evidenced: Kafka");
    // A line cut short by its column can still be read whole.
    expect(cell("Must-have").querySelector("[title]")?.getAttribute("title")).toContain(
      "Not evidenced: Kubernetes",
    );
  });

  it("opens one row's details under it, with what no column has room for", async () => {
    await renderTable();
    fireEvent.click(screen.getByRole("button", { name: "Show details for Asha Scored" }));
    expect(screen.getByText("Payments background")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show details for Zed Pending" }));
    expect(screen.queryByText("Payments background")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Hide details for Zed Pending" }));
    expect(screen.queryByRole("button", { name: /^Hide details/ })).toBeNull();
  });

  it("says Not checked yet, Not assessed and Out of date in words", async () => {
    await renderTable();
    const zed = screen.getByText("Zed Pending").closest("tr") as HTMLElement;
    expect(within(within(zed).getByTestId("ai-match-cell")).getByText("Not checked yet")).toBeTruthy();
    const mira = screen.getByText("Mira Unassessed").closest("tr") as HTMLElement;
    expect(within(within(mira).getByTestId("ai-match-cell")).getByText("Not assessed")).toBeTruthy();
    const arun = screen.getByText("Arun Legacy").closest("tr") as HTMLElement;
    expect(within(arun).getByText("Partly Matching")).toBeTruthy();
    expect(within(arun).getByText("Out of date")).toBeTruthy();
  });

  it("renders the applicant label under the procurement badge", async () => {
    await renderTable();
    const zed = screen.getByText("Zed Pending").closest("tr") as HTMLElement;
    const label = within(zed).getByText("Databank, not an applicant");
    const badge = within(zed).getByText("Databank");
    expect(label.closest("td")).toBe(badge.closest("td"));
    const asha = screen.getByText("Asha Scored").closest("tr") as HTMLElement;
    expect(within(asha).queryByText(/not an applicant/)).toBeNull();
  });

  it("opens the AI Match details from the row, with every tag and the provenance", async () => {
    await renderTable();
    fireEvent.click(screen.getByRole("button", { name: "AI Match details for Asha Scored" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Payments background")).toBeTruthy();
    expect(
      within(dialog).getByText(
        "Resume check: skills, experience and the role, read from the resume.",
      ),
    ).toBeTruthy();
  });

  it("records the review of an Old Profile when its details are opened", async () => {
    const old = row({
      link_id: "link-old",
      full_name: "Asha Scored",
      profile_age: "old",
      profile_age_label: "Old Profile",
      ai_match_status: "scored",
      ai_match_label: "Matching",
    });
    api.apiPost.mockResolvedValue({ profile_age: "old", charged: true, subunits_charged: 3 });
    await renderTable(page({ results: [old], total: 1, range_end: 1 }));
    fireEvent.click(screen.getByRole("button", { name: "AI Match details for Asha Scored" }));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/candidates/link-old/review"),
    );
  });
});

/** A row's menu, opened the way a keyboard opens it. */
function openMenu(name: string) {
  fireEvent.keyDown(screen.getByRole("button", { name: `More actions for ${name}` }), { key: "Enter" });
  return screen.getAllByRole("menuitem").map((item) => item.textContent);
}

describe("a row's actions", () => {
  const everything = () => ({
    onOpenReport: vi.fn(),
    onOpenTranscript: vi.fn(),
    onOpenEvidence: vi.fn(),
    onOpenIntegrity: vi.fn(),
    onOpenVideo: vi.fn(),
    onOpenMessages: vi.fn(),
    onOpenBackgroundCheck: vi.fn(),
    onShare: vi.fn(),
  });
  const show = async (results: RankedCandidate[], props = {}) => {
    api.apiGet.mockResolvedValue(page({ results }));
    render(<CandidateRankingTable jobId="job" {...props} />);
    await screen.findByText(results[0].full_name);
  };
  const ready = row({ full_name: "Ready", link_id: "l-ready", has_report: true, video_status: "Ready", video_status_detail: "The assessment video is ready to preview." });
  const waiting = row({
    full_name: "Waiting",
    link_id: "l-wait",
    vhint_report_detail: "The candidate has not completed the assessment yet.",
    video_status: "Processing",
    video_status_detail: "The recording is still being processed. Check back shortly.",
  });

  it("keeps an action that is not available yet in its place, with the server's reason", async () => {
    const handlers = everything();
    await show([waiting], { ...handlers, canDownloadReport: true });
    for (const label of ["V-HINT", "PDF"]) {
      const button = screen.getByRole("button", { name: new RegExp(`^${label}.*has not completed the assessment yet`) });
      expect(button.getAttribute("aria-disabled")).toBe("true");
      fireEvent.click(button);
      expect(toastApi.toast).toHaveBeenLastCalledWith({
        title: `${label} is not available yet`,
        description: "The candidate has not completed the assessment yet.",
      });
    }
    expect(handlers.onOpenReport).not.toHaveBeenCalled();
    expect(api.apiFetch).not.toHaveBeenCalled();
  });

  it("opens a V-HINT Analysis that is being written, so its progress shows, but keeps its PDF closed", async () => {
    const handlers = everything();
    const writing = row({
      full_name: "Writing",
      link_id: "l-writing",
      vhint_report_status: "Processing",
      vhint_report_detail: "The assessment is finished. The V-HINT Analysis is being written.",
    });
    await show([writing, ready], { ...handlers, canDownloadReport: true });
    const vhint = screen.getByRole("button", {
      name: "V-HINT Analysis of Writing is being written. Click to see its progress",
    });
    // Vivekium AI at work shows on the row without a click; a ready row keeps its plain icon.
    expect(vhint.querySelector('[data-thinking="true"]')).toBeTruthy();
    const done = screen.getByRole("button", { name: "V-HINT Analysis of Ready" });
    expect(done.querySelector('[data-thinking="true"]')).toBeNull();
    fireEvent.click(vhint);
    expect(handlers.onOpenReport).toHaveBeenCalledWith(writing);
    const pdf = screen.getByRole("button", { name: /^PDF.*being written/ });
    expect(pdf.getAttribute("aria-disabled")).toBe("true");
  });

  it("has a Video button only where a video from an earlier assessment is stored", async () => {
    const handlers = everything();
    // An AI interview records no video: its row reports none, or no status at all.
    const none = row({ full_name: "None", link_id: "l-none", video_status: "No recording", video_status_detail: "There is no recording yet." });
    const interview = row({ full_name: "Interview", link_id: "l-new", has_report: true });
    await show([ready, waiting, none, interview], handlers);
    const buttons = screen.getAllByRole("button", { name: /video of/i });
    expect(buttons.map((button) => button.getAttribute("aria-label"))).toEqual(["Stored video of Ready"]);
    expect(screen.queryByRole("button", { name: /Retry/ })).toBeNull();
    fireEvent.click(buttons[0]);
    expect(handlers.onOpenVideo).toHaveBeenCalledWith(ready);
  });

  it("saves the PDF in one click and says why when the server refuses", async () => {
    await show([ready], { ...everything(), canDownloadReport: true });
    api.apiFetch.mockResolvedValue(
      new Response(JSON.stringify({ detail: "The candidate consented to view-only access." }), { status: 403 }),
    );
    fireEvent.click(screen.getByRole("button", { name: /^PDF of/ }));
    expect(screen.getByRole("button", { name: /^PDF for Ready is downloading/ })).toBeTruthy();
    await waitFor(() =>
      expect(toastApi.toast).toHaveBeenCalledWith(
        expect.objectContaining({ description: "The candidate consented to view-only access." }),
      ),
    );
    expect(api.apiFetch).toHaveBeenCalledWith("/api/v2/vhint/links/l-ready/pdf");
    expect(screen.getByRole("button", { name: /^PDF of/ })).toBeTruthy();
  });

  it("holds the rest in the menu and leaves out what the reader may not open", async () => {
    const handlers = everything();
    await show([ready], { ...handlers, canReview: true });
    expect(openMenu("Ready")).toEqual([
      "Questions and answers",
      "Candidate evidence",
      "Validation answers",
      "Messages",
      "Background check",
      "Team review",
      "Integrity review",
      "Share",
    ]);
    fireEvent.click(screen.getByRole("menuitem", { name: "Background check" }));
    expect(handlers.onOpenBackgroundCheck).toHaveBeenCalledWith(ready);
    cleanup();
    await show([ready]);
    expect(openMenu("Ready")).toEqual(["Validation answers"]);
    for (const gone of [/^V-HINT/, /^PDF/, /^Video/]) expect(screen.queryByRole("button", { name: gone })).toBeNull();
    expect(screen.queryByRole("columnheader", { name: "Decision" })).toBeNull();
  });

  it("offers team review to a panel member who may not decide", async () => {
    await show([ready], { canReview: true });
    expect(openMenu("Ready")).toContain("Team review");
    expect(screen.queryByRole("button", { name: /Move to/ })).toBeNull();
  });
});

describe("a narrow screen", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows each candidate as a card with the same actions, and no table", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
    api.apiGet.mockResolvedValue(page());
    render(<CandidateRankingTable jobId="job" onOpenVideo={vi.fn()} onOpenReport={vi.fn()} onEmail={vi.fn()} />);
    await screen.findByText("Asha Scored");
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getAllByRole("button", { name: /^V-HINT Analysis of/ })).toHaveLength(ROWS.length);
    expect(screen.queryByRole("button", { name: /video of/i })).toBeNull();
    expect(screen.getByLabelText("Select Asha Scored")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show details for Asha Scored" }));
    expect(screen.getByText("Payments background")).toBeTruthy();
  });
});
