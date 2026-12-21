// @vitest-environment jsdom
//
// An answer that arrives after the reader has moved on (another candidate, job,
// thread, search or filter) must neither show nor act on the screen it left.
// Every request here stays open until the test answers it, out of order.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { RankedCandidate } from "@/lib/types";

const http = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiPatch: vi.fn(),
  apiDelete: vi.fn(),
}));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const toastApi = vi.hoisted(() => ({ toast: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toastApi }));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: () => true, loading: false }),
}));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/components/motion", () => ({
  FadeIn: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Stagger: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  StaggerItem: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));
vi.mock("@/components/apply-form", () => ({ ApplyForm: () => null, applicationHref: () => "" }));
vi.mock("@/components/customer-detail-panel", () => ({
  CustomerDetailPanel: ({ customer }: { customer: { name: string } | null }) => (
    <p data-testid="customer-detail">{customer?.name ?? "Loading"}</p>
  ),
}));

import PortalJobsPage from "@/app/(candidate)/portal/(app)/page";
import ProviderCustomersPage from "@/app/(super-admin)/admin/page";
import { AssessmentTranscriptModal } from "./assessment-transcript";
import { BDCustomersPage } from "./bd/customers";
import { ReachPage } from "./bd/reach-page";
import { StageSheet } from "./candidate-dashboard/panels";
import { CandidateRankingTable } from "./candidate-ranking-table";
import { CandidateTeamReviewModal } from "./candidate-team-review-modal";
import { EmailCompositionModal } from "./email-composition-modal";
import { SupportProviderQueue } from "./support-provider-queue";

type Request = {
  path: string;
  resolve: (value: unknown) => void;
  reject: (error: Error) => void;
};
let open: Request[] = [];

function hold(path: string) {
  return new Promise((resolve, reject) => open.push({ path, resolve, reject }));
}

/** Take the oldest open request matching `match`, waiting until it is made. */
async function request(match: string | RegExp): Promise<Request> {
  const at = () =>
    open.findIndex(({ path }) =>
      typeof match === "string" ? path === match : match.test(path),
    );
  await waitFor(() => expect(at()).toBeGreaterThanOrEqual(0));
  return open.splice(at(), 1)[0];
}

const answer = (held: Request, value: unknown) => act(async () => held.resolve(value));
const refuse = (held: Request) => act(async () => held.reject(new Error("Late refusal")));

beforeEach(() => {
  open = [];
  for (const call of Object.values(http)) call.mockReset().mockImplementation(hold);
  toastApi.toast.mockReset();
  Element.prototype.scrollIntoView = vi.fn();
  Element.prototype.hasPointerCapture = vi.fn(() => false);
});
afterEach(cleanup);

/* ── The ranked candidate table ───────────────────────────────── */

const ranked = (name: string, over: Record<string, unknown> = {}) => ({
  link_id: `link-${name}`,
  candidate_id: `cand-${name}`,
  full_name: name,
  status: "applied",
  source_type_label: "Applied",
  evidence_tags: [],
  provenance: [],
  allowed_transitions: [],
  allowed_transition_options: [],
  validation_answers: [],
  profile_age: "new",
  ...over,
});
const rankedPage = (rows: unknown[], over: Record<string, unknown> = {}) => ({
  results: rows,
  total: 60,
  page: 1,
  total_pages: 3,
  has_next: true,
  has_previous: true,
  range_start: 1,
  range_end: 25,
  new_candidate_count: 0,
  ...over,
});

describe("the candidate table", () => {
  const table = (filters = {}) => <CandidateRankingTable jobId="j1" filters={filters} />;

  it("keeps the filtered rows when the unfiltered answer lands last", async () => {
    const { rerender } = render(table());
    const all = await request("/jobs/j1/candidates?page=1");
    rerender(table({ sourceType: "databank" }));
    const filtered = await request(/source_type=databank/);

    await answer(filtered, rankedPage([ranked("Filtered")]));
    await answer(all, rankedPage([ranked("Everyone")]));
    expect(screen.getByText("Filtered")).toBeTruthy();
    expect(screen.queryByText("Everyone")).toBeNull();
  });

  it("asks a new filter for page 1 only, never for the page it was on", async () => {
    const { rerender } = render(table());
    await answer(await request(/page=1/), rankedPage([ranked("One")]));
    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    await answer(await request(/page=2/), rankedPage([ranked("Two")]));

    rerender(table({ sourceType: "databank" }));
    await request("/jobs/j1/candidates?page=1&source_type=databank");
    expect(
      http.apiGet.mock.calls.filter(([path]) => /page=2.*databank/.test(String(path))),
    ).toEqual([]);
  });

  it("re-reads with the filter on screen when a write ends after it changed", async () => {
    const { rerender } = render(table());
    await answer(await request(/page=1/), rankedPage([ranked("Old", { profile_age: "old" })]));
    fireEvent.click(screen.getByRole("button", { name: "AI Match details for Old" }));
    const review = await request(/\/review$/);
    rerender(table({ sourceType: "databank" }));
    await answer(await request(/source_type=databank/), rankedPage([ranked("Filtered")]));

    await answer(review, {});
    expect((await request(/candidates\?/)).path).toContain("source_type=databank");
  });
});

/* ── Panels that belong to one candidate ──────────────────────── */

describe("the team review panel", () => {
  const modal = (linkId: string) => (
    <CandidateTeamReviewModal linkId={linkId} candidateName={linkId} open onOpenChange={vi.fn()} />
  );
  const reviews = (remarks: string) => ({
    overall_rating: null,
    overall_remarks: null,
    reviews: [
      {
        id: remarks,
        reviewer_name: "Me",
        is_current_user: true,
        rating: "pass",
        remarks,
        ai_rewritten_remarks: null,
      },
    ],
  });
  const remarksBox = () => screen.getByLabelText("Your remarks") as HTMLTextAreaElement;

  it("never fills one candidate's form with another's remarks", async () => {
    const { rerender } = render(modal("a"));
    const first = await request("/candidates/links/a/team-reviews");
    rerender(modal("b"));
    const second = await request("/candidates/links/b/team-reviews");

    await answer(second, reviews("About B"));
    await answer(first, reviews("About A"));
    expect(remarksBox().value).toBe("About B");
  });

  it("has nothing of the last candidate to save when the next one fails to load", async () => {
    const { rerender } = render(modal("a"));
    await answer(await request("/candidates/links/a/team-reviews"), reviews("About A"));
    rerender(modal("b"));
    await refuse(await request("/candidates/links/b/team-reviews"));

    const save = screen.getByRole("button", { name: "Save my review" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
  });

  it("drops a rewrite and a save that end under the next candidate", async () => {
    const { rerender } = render(modal("a"));
    await answer(await request("/candidates/links/a/team-reviews"), reviews("About A"));
    fireEvent.click(screen.getByRole("button", { name: /clarify with AI/ }));
    fireEvent.click(screen.getByRole("button", { name: "Save my review" }));
    const rewrite = await request(/rewrite$/);
    const saved = await request("/candidates/links/a/team-reviews");
    rerender(modal("b"));
    await answer(await request("/candidates/links/b/team-reviews"), reviews("About B"));

    await answer(rewrite, { rewritten_remarks: "Clearer words about A", used_ai: true });
    await answer(saved, reviews("Saved about A"));
    expect(screen.queryByDisplayValue("Clearer words about A")).toBeNull();
    expect(screen.queryByText("Saved about A")).toBeNull();
  });
});

describe("the stage sheet", () => {
  const person = (id: string) => ({
    job_id: "j1",
    link_id: id,
    candidate_id: id,
    full_name: id,
    system_id: "",
  });
  const A = person("a");
  const B = person("b");
  const sheet = (row: typeof A) => (
    <StageSheet row={row} open onOpenChange={vi.fn()} onMoved={vi.fn()} canDisposition />
  );
  const stage = (label: string) => ({
    stage: label,
    stage_label: label,
    stored_status: label,
    allowed_transitions: [{ status: `after-${label}`, label: `Move on from ${label}` }],
    can_move: true,
    disabled_reason: null,
    under_integrity_review: true,
  });

  it("offers only the moves of the candidate it names", async () => {
    const { rerender } = render(sheet(A));
    const first = await request(/candidates\/a\/stage/);
    rerender(sheet(B));
    await answer(await request(/candidates\/b\/stage/), stage("Interview"));

    await answer(first, stage("Applied"));
    expect(screen.getByRole("button", { name: "Move on from Interview" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Move on from Applied" })).toBeNull();
  });

  it.each([
    ["move", "Move on from Applied", /a\/stage$/],
    ["disposition", "cleared", /a\/integrity-disposition$/],
  ])("ignores a %s that ends after the next candidate opened", async (_, button, path) => {
    const { rerender } = render(sheet(A));
    await answer(await request(/candidates\/a\/stage/), stage("Applied"));
    fireEvent.click(screen.getByRole("button", { name: button }));
    const write = await request(path);
    rerender(sheet(B));
    await answer(await request(/candidates\/b\/stage/), stage("Interview"));

    await answer(write, stage("Rejected"));
    expect(screen.getByRole("button", { name: "Move on from Interview" })).toBeTruthy();
    expect(open).toEqual([]);
  });
});

describe("the transcript", () => {
  const modal = (linkId: string) => (
    <AssessmentTranscriptModal open onOpenChange={vi.fn()} linkId={linkId} candidateName={linkId} />
  );
  const transcript = (words: string) => ({
    status: "completed",
    total: 1,
    exchanges: [
      { ordinal: 1, question: "Q", answer: words, follow_up: false, asked_at: null, detail: null },
    ],
  });

  it("shows only the answers of the candidate it names", async () => {
    const { rerender } = render(modal("a"));
    const first = await request(/links\/a\?/);
    rerender(modal("b"));
    await answer(await request(/links\/b\?/), transcript("Words of B"));

    await answer(first, transcript("Words of A"));
    expect(screen.getByText("Words of B")).toBeTruthy();
    expect(screen.queryByText("Words of A")).toBeNull();
  });
});

describe("the email composer", () => {
  const person = (id: string) => [{ link_id: id, full_name: id }] as unknown as RankedCandidate[];
  const A = person("a");
  const B = person("b");
  const modal = (candidates: RankedCandidate[]) => (
    <EmailCompositionModal
      open
      onOpenChange={vi.fn()}
      candidates={candidates}
      jobTitle="Data Engineer"
      companyName="Acme"
    />
  );
  const drafts = (id: string, subject: string) => ({
    drafts: [{ link_id: id, candidate_name: id, subject, body: "Body" }],
    skipped: [],
  });

  it("never puts one batch's drafts in front of another batch", async () => {
    const { rerender } = render(modal(A));
    fireEvent.click(screen.getByRole("button", { name: "Prepare emails" }));
    const first = await request("/emails/draft");
    rerender(modal(B));

    // B can prepare its own at once, rather than waiting on A's.
    fireEvent.click(screen.getByRole("button", { name: "Prepare emails" }));
    await answer(await request("/emails/draft"), drafts("b", "For B"));
    await answer(first, drafts("a", "For A"));
    expect(screen.getByDisplayValue("For B")).toBeTruthy();
    expect(screen.queryByDisplayValue("For A")).toBeNull();
  });

  it("drops drafts of the email type that was changed meanwhile", async () => {
    render(modal(A));
    fireEvent.click(screen.getByRole("button", { name: "Prepare emails" }));
    const shortlisted = await request("/emails/draft");
    fireEvent.keyDown(screen.getByRole("combobox"), { key: "ArrowDown" });
    fireEvent.keyDown(await screen.findByRole("option", { name: "Not proceeding" }), { key: "Enter" });

    await answer(shortlisted, drafts("a", "You are shortlisted"));
    expect(screen.queryByDisplayValue("You are shortlisted")).toBeNull();
    expect(screen.getByRole("button", { name: "Prepare emails" })).toBeTruthy();
  });
});

/* ── Searched and filtered lists ──────────────────────────────── */

const contact = { name: null, email: null, phone: null };
const customers = (name: string) => ({
  total: 1,
  customers: [
    {
      id: name,
      lead_id: name,
      name,
      company_name: name,
      status: "active",
      primary_contact: contact,
      created_at: "2026-12-01T00:00:00Z",
      analytics: { jobs_posted: 0, jobs_closed: 0, jobs_ongoing: 0, candidates: 0 },
    },
  ],
});
const leads = (name: string) => ({
  total: 1,
  leads: [{ id: name, company_name: name, progress: [], agreement: null, created_at: "2026-12-01T00:00:00Z" }],
});
const SEARCHES: Array<[string, () => React.ReactElement, string, (name: string) => unknown]> = [
  ["provider customers", () => <ProviderCustomersPage />, "Search customers", customers],
  ["BD customers", () => <BDCustomersPage />, "Search customers", customers],
  ["BD leads", () => <ReachPage title="Reach" description="" />, "Search leads", leads],
];

describe.each(SEARCHES)("%s", (_, page, label, listed) => {
  async function searchWhileOpen() {
    render(page());
    const all = await request(/page=1/);
    fireEvent.change(screen.getByLabelText(label), { target: { value: "beta" } });
    const found = await request(/search=beta/);
    await answer(found, listed("Beta Ltd"));
    return all;
  }

  it("keeps the search result when the earlier list lands last", async () => {
    await answer(await searchWhileOpen(), listed("Alpha Ltd"));
    expect(screen.getAllByText("Beta Ltd").length).toBeGreaterThan(0);
    expect(screen.queryByText("Alpha Ltd")).toBeNull();
  });

  it("does not replace the search result with the earlier list's failure", async () => {
    await refuse(await searchWhileOpen());
    expect(screen.getAllByText("Beta Ltd").length).toBeGreaterThan(0);
    expect(screen.queryByText("Late refusal")).toBeNull();
  });
});

describe("a write that ends after the filter changed", () => {
  it("reloads the BD leads that are asked for now", async () => {
    render(<ReachPage title="Reach" description="" />);
    await answer(await request(/page=1/), leads("Alpha Ltd"));
    fireEvent.click(screen.getAllByRole("button", { name: /Archive/ })[0]);
    const dialog = await screen.findByRole("alertdialog");
    // Typed before the confirmation, applied by the debounce during the write.
    fireEvent.change(screen.getByLabelText("Search leads"), { target: { value: "beta" } });
    fireEvent.click(within(dialog).getByRole("button", { name: /Archive/ }));
    const archive = await request("/bd/leads/Alpha Ltd");
    await answer(await request(/search=beta/), leads("Beta Ltd"));

    await answer(archive, {});
    expect((await request(/\/bd\/leads\?/)).path).toContain("search=beta");
  });
});

describe("the provider customer detail", () => {
  it("shows the customer opened last", async () => {
    render(<ProviderCustomersPage />);
    const two = { total: 2, customers: [...customers("Alpha").customers, ...customers("Beta").customers] };
    await answer(await request(/page=1/), two);
    fireEvent.click(screen.getAllByRole("button", { name: /Alpha/ })[0]);
    const alpha = await request("/provider/customers/Alpha");
    fireEvent.click(screen.getAllByRole("button", { name: /Beta/, hidden: true })[0]);
    await answer(await request("/provider/customers/Beta"), { name: "Beta" });

    await answer(alpha, { name: "Alpha" });
    expect(screen.getByTestId("customer-detail").textContent).toBe("Beta");
  });
});

describe("the support queue", () => {
  const thread = (id: string) => ({
    id,
    subject: `Subject ${id}`,
    tenant_name: "Example Co",
    status: "open",
    last_message_at: "2026-12-19T10:00:00Z",
    assigned_to_name: null,
    messages: [],
  });
  const queue = (...ids: string[]) => ({ items: ids.map(thread), open_total: ids.length });

  it("lists the view that is selected, whichever answer is last", async () => {
    render(<SupportProviderQueue />);
    const waiting = await request("/provider/support/threads?status=open");
    fireEvent.click(screen.getByRole("button", { name: "Resolved" }));
    await answer(await request(/status=resolved/), queue("done"));

    await answer(waiting, queue("waiting"));
    expect(screen.getByText("Subject done")).toBeTruthy();
    expect(screen.queryByText("Subject waiting")).toBeNull();
  });

  it("leaves the next thread and its draft alone when a reply to the last one ends", async () => {
    render(<SupportProviderQueue />);
    await answer(await request(/status=open/), queue("a", "b"));
    fireEvent.click(screen.getByRole("button", { name: /Subject a/ }));
    await answer(await request("/provider/support/threads/a"), thread("a"));
    fireEvent.change(screen.getByLabelText("Reply to the customer"), { target: { value: "For A" } });
    fireEvent.click(screen.getByRole("button", { name: "Reply" }));
    const reply = await request("/provider/support/threads/a/messages");
    fireEvent.click(screen.getByRole("button", { name: /Subject b/ }));
    await answer(await request("/provider/support/threads/b"), thread("b"));
    const box = screen.getByLabelText("Reply to the customer") as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: "For B" } });

    await answer(reply, {});
    await answer(await request(/status=open/), queue("a", "b"));
    expect(box.value).toBe("For B");
    expect(open).toEqual([]);
  });
});

describe("the job board", () => {
  it("does not append more of the last search to the next one", async () => {
    render(<PortalJobsPage />);
    await answer(await request("/portal/jobs"), { jobs: [] });
    const search = screen.getByRole("searchbox", { name: /Search jobs/ });
    fireEvent.change(search, { target: { value: "data" } });
    await answer(await request("/portal/jobs?search=data"), {
      jobs: [{ id: "1", title: "Data Engineer" }],
      next_cursor: "c1",
    });
    fireEvent.click(screen.getByRole("button", { name: "Show more roles" }));
    const more = await request(/cursor=c1/);
    fireEvent.change(search, { target: { value: "design" } });
    await answer(await request("/portal/jobs?search=design"), {
      jobs: [{ id: "2", title: "Designer" }],
      next_cursor: null,
    });

    await answer(more, { jobs: [{ id: "3", title: "Data Analyst" }], next_cursor: "c2" });
    expect(screen.getByText("Designer")).toBeTruthy();
    expect(screen.queryByText("Data Analyst")).toBeNull();
    expect(screen.queryByRole("button", { name: "Show more roles" })).toBeNull();
  });
});
