// @vitest-environment jsdom
//
// The public /apply/{job} page's job read. What is pinned:
//
// * no staff route is ever tried: the public read, then the candidate's own
//   route, and nothing else (the organisation's /jobs/{id} used to be a third
//   fallback, a different audience's API behind a candidate page);
// * a role neither route serves reads as not available;
// * a read that FAILED reads as a failure with a retry, never as a closed role.

import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useParams: () => ({ job_uuid: "job-1" }),
  useRouter: () => router,
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/apply/job-1",
}));
const session = vi.hoisted(() => ({
  user: null as { role: string } | null,
  loading: false,
  refresh: vi.fn(),
  setSession: vi.fn(),
}));
vi.mock("@/lib/auth-context", () => ({ useAuth: () => ({ ...session }) }));
// The sign-in widget is not under test here, and the Firebase SDK refuses to
// initialise without a real API key.
vi.mock("@/components/apply-auth", () => ({
  ApplyAuth: ({ onAuthed }: { onAuthed: () => void }) => (
    <button type="button" onClick={onAuthed}>
      Sign in stub
    </button>
  ),
}));
vi.mock("@/lib/firebase", () => ({ firebaseAuth: {} }));
const http = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});

import { API_BASE, ApiError } from "@/lib/api";
import PublicApplyPage from "./page";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  session.user = null;
  session.loading = false;
});

const paths = () => http.apiGet.mock.calls.map(([path]) => String(path));

describe("reading the job", () => {
  it("tries the public route, then the candidate route, and never a staff route", async () => {
    http.apiGet.mockRejectedValue(new ApiError(404, { detail: "Not found" }));
    render(<PublicApplyPage />);
    expect(await screen.findByText("This job is not available")).toBeTruthy();
    expect(paths()).toEqual(["/jobs/public/job-1", "/portal/jobs/job-1"]);
    expect(paths().some((path) => path.startsWith("/jobs/job-1"))).toBe(false);
  });

  it("reports a failed read as a failure with a retry, not as a closed role", async () => {
    http.apiGet
      .mockRejectedValueOnce(new ApiError(503, { detail: "Service unavailable" }))
      .mockRejectedValueOnce(new ApiError(401, { detail: "Not authenticated" }));
    render(<PublicApplyPage />);
    expect(await screen.findByText("We could not load this role")).toBeTruthy();
    expect(screen.queryByText("This job is not available")).toBeNull();

    http.apiGet.mockResolvedValueOnce({ id: "job-1", title: "Data Engineer", jd_json: {} });
    fireEvent.click(screen.getByRole("button", { name: /try again/i }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { level: 1, name: "Data Engineer" })).toBeTruthy(),
    );
  });
});

// Owner ruling 2026-11-02: the three skill tiers are the recruiting team's
// criteria and never appear on the public posting, whatever a payload carries.
describe("the posting's internal skill tiers", () => {
  const JOB = {
    id: "job-1",
    title: "Data Engineer",
    jd_json: { description: "Build the warehouse." },
    about_company: "We build payroll software.",
  };

  it("renders no tier section even when a payload carries the tiers", async () => {
    http.apiGet.mockResolvedValueOnce({
      ...JOB,
      jd_json: { description: "Build the warehouse.", skills: ["Data modelling"] },
      skill_buckets: [
        { bucket: "must_have", label: "Must-have skills", names: ["Python", "SQL"] },
        { bucket: "nice_to_have", label: "Nice-to-have skills", names: ["Terraform"] },
        {
          bucket: "behavioural",
          label: "Behavioural competencies",
          names: ["Owns incidents to closure"],
        },
      ],
    });
    render(<PublicApplyPage />);

    await screen.findByText("Build the warehouse.");
    for (const heading of [
      "Must-have skills",
      "Nice-to-have skills",
      "Behavioural competencies",
      "Behavioural skills",
    ]) {
      expect(screen.queryByText(heading)).toBeNull();
    }
    expect(screen.queryByText("Python")).toBeNull();
    expect(screen.queryByText("Owns incidents to closure")).toBeNull();
    // The general Skills section and the company narrative are unchanged.
    expect(screen.getByText("Skills")).toBeTruthy();
    expect(screen.getByText("Data modelling")).toBeTruthy();
    expect(screen.getByText("About the company")).toBeTruthy();
    expect(screen.getByText("We build payroll software.")).toBeTruthy();
  });

  it("renders the canonical JD document, the way the recruiter's preview does", async () => {
    http.apiGet.mockResolvedValueOnce({
      ...JOB,
      jd_markdown: "Own the event pipeline end to end.",
    });
    render(<PublicApplyPage />);

    expect(await screen.findByText("Own the event pipeline end to end.")).toBeTruthy();
    // The per-section blocks are the fallback for a pre-document job only.
    expect(screen.queryByText("Build the warehouse.")).toBeNull();
  });

});

// Owner walkthrough 2026-12-21: compensation and location on every JD, no
// "At a glance" box, the company's logo (else its initials) in the header,
// and the hiring team never on the page.
describe("the public JD's header and facts", () => {
  const JOB = {
    id: "job-1",
    title: "AI Engineer",
    company_name: "Straft Studio",
    department: "AI",
    jd_markdown: "Build the retrieval layer.",
    jd_json: { reporting_to: "Team Lead" },
    grade: "Junior",
    pay_min_inr: 600000,
    pay_max_inr: 900000,
    work_mode: "Hybrid",
    work_location: "Chennai",
    experience_min_years: 1,
    experience_max_years: 3,
    // A payload that leaked the team must still not render it.
    hiring_team: [{ role: "recruiter", name: "Arjun Mehta", email: "arjun@example.com" }],
  };

  it("shows one facts row with the level, the pay, the location and the band", async () => {
    http.apiGet.mockResolvedValueOnce(JOB);
    render(<PublicApplyPage />);
    const facts = await screen.findByLabelText("Job facts");
    expect(within(facts).getAllByRole("term").map((t) => t.textContent)).toEqual([
      "Level", "Compensation", "Location", "Experience",
    ]);
    expect(facts.textContent).toContain("Junior");
    expect(facts.textContent).toContain("₹6,00,000 to ₹9,00,000 a year");
    expect(facts.textContent).toContain("Hybrid, Chennai");
    expect(facts.textContent).toContain("1 to 3 years");
    expect(screen.queryByText(/At a glance/i)).toBeNull();
    expect(screen.queryByText("Arjun Mehta")).toBeNull();
    expect(document.body.textContent).not.toContain("arjun@example.com");
  });

  it("shows the logo when the company has one, else its initials", async () => {
    http.apiGet.mockResolvedValueOnce(JOB);
    render(<PublicApplyPage />);
    await screen.findByLabelText("Job facts");
    expect(screen.getByText("SS")).toBeTruthy();
    expect(screen.queryByRole("img", { name: "Straft Studio logo" })).toBeNull();
    cleanup();

    http.apiGet.mockResolvedValueOnce({ ...JOB, company_logo_url: "/companies/logos/t?v=abab" });
    render(<PublicApplyPage />);
    const logo = await screen.findByRole("img", { name: "Straft Studio logo" });
    // The server sends a path relative to the API base, not to the page.
    expect(logo.getAttribute("src")).toBe(`${API_BASE}/companies/logos/t?v=abab`);
    expect(screen.queryByText("SS")).toBeNull();
  });
});

describe("a signed-in candidate", () => {
  const JOB = { id: "job-1", title: "Data Engineer", jd_json: {} };

  it("reads the job once and asks nothing the session provider already asked", async () => {
    let jobArrives: (job: unknown) => void = () => {};
    http.apiGet.mockImplementation(() => new Promise((resolve) => (jobArrives = resolve)));
    session.loading = true;
    const view = render(<PublicApplyPage />);
    // The provider's /auth/me is answered while the job is still on its way.
    session.loading = false;
    session.user = { role: "candidate" };
    view.rerender(<PublicApplyPage />);
    await act(async () => jobArrives(JOB));
    await screen.findByRole("heading", { level: 1, name: "Data Engineer" });
    expect(paths()).toEqual(["/jobs/public/job-1"]);

    fireEvent.click(screen.getByRole("button", { name: /apply for this role/i }));
    await waitFor(() => expect(router.push).toHaveBeenCalledTimes(1));
    expect(String(router.push.mock.calls[0][0])).toContain("job-1");
  });

  it("confirms a sign-in made here with one question, then goes to the portal", async () => {
    http.apiGet.mockResolvedValue(JOB);
    session.setSession.mockImplementation((user) => (session.user = user));
    const view = render(<PublicApplyPage />);
    await screen.findByRole("heading", { level: 1, name: "Data Engineer" });
    fireEvent.click(screen.getByRole("button", { name: /apply for this role/i }));
    expect(router.push).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Sign in stub" }));
    session.user = { role: "candidate" };
    view.rerender(<PublicApplyPage />);
    await waitFor(() => expect(router.push).toHaveBeenCalledTimes(1));
    expect(session.refresh).toHaveBeenCalledTimes(1);
    expect(paths()).toEqual(["/jobs/public/job-1"]);
  });

  it("asks a company account for a candidate one", async () => {
    http.apiGet.mockResolvedValue(JOB);
    session.user = { role: "recruiter" };
    render(<PublicApplyPage />);
    await screen.findByRole("heading", { level: 1, name: "Data Engineer" });
    fireEvent.click(screen.getByRole("button", { name: /apply for this role/i }));
    expect(screen.getByText(/signed in with a non-candidate account/)).toBeTruthy();
    expect(router.push).not.toHaveBeenCalled();
  });
});

describe("while the sign-in check is still running", () => {
  const JOB = { id: "job-1", title: "Data Engineer", jd_json: { description: "Build the warehouse." } };
  const open = async () => {
    http.apiGet.mockResolvedValue(JOB);
    session.loading = true;
    const view = render(<PublicApplyPage />);
    await screen.findByText("Build the warehouse.");
    fireEvent.click(screen.getByRole("button", { name: /apply for this role/i }));
    return view;
  };

  it("shows the job, and no form, then the form to a visitor", async () => {
    const view = await open();
    expect(screen.getByRole("status", { name: "Checking your sign-in" })).toBeTruthy();
    expect(screen.queryByText("Sign in to apply")).toBeNull();
    session.loading = false;
    view.rerender(<PublicApplyPage />);
    expect(screen.getByText("Sign in to apply")).toBeTruthy();
  });

  it("never shows the signed-out form to a signed-in candidate", async () => {
    const view = await open();
    expect(screen.queryByText("Sign in to apply")).toBeNull();
    session.loading = false;
    session.user = { role: "candidate" };
    view.rerender(<PublicApplyPage />);
    expect(screen.queryByText("Sign in to apply")).toBeNull();
    await waitFor(() => expect(router.push).toHaveBeenCalledTimes(1));
  });
});

// Owner 2026-12-21: a signed-out visitor never sees the application form here.
describe("the Apply tab for a signed-out visitor", () => {
  it("asks them to sign in and renders no application form", async () => {
    http.apiGet.mockResolvedValueOnce({ id: "job-1", title: "Data Engineer", jd_json: {} });
    render(<PublicApplyPage />);
    await screen.findByRole("heading", { level: 1, name: "Data Engineer" });
    fireEvent.click(screen.getByRole("button", { name: /apply for this role/i }));
    expect(screen.getByText("Sign in to apply")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /submit application/i })).toBeNull();
    expect(screen.queryByText(/current ctc/i)).toBeNull();
    expect(screen.queryByText(/document readiness/i)).toBeNull();
  });
});
