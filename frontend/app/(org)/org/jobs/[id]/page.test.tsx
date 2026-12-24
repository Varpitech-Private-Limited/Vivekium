// @vitest-environment jsdom
//
// The job page's setup, as the owner ruled it (CONTRACT v10, 2026-09-28):
//
//     JD -> Skills -> Final Job Posting -> Publish
//     First genuine application -> FREEZE JD + Skills
//
// What the PAGE owns, and therefore what is pinned here: the order of the
// setup and the frozen state (a banner with the server's sentence and date,
// the JD and the title, band and grade read-only, and a details
// save that sends none of the frozen fields). The panels themselves are
// tested in their own files, so they are stubbed here down to the props the
// page hands them.

import { readFileSync } from "node:fs";
import { join } from "node:path";

import * as React from "react";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { JobSetupStatus } from "@/components/job-publish-card";
import type { SkillsOut } from "@/components/job-skills";
import type { PostingPreview } from "@/lib/types";

const permissions = vi.hoisted(() => ({
  can: () => true,
  loading: false,
  capabilities: [] as string[],
}));
const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPatch: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
}));
const fixtures = vi.hoisted(() => ({
  setup: null as unknown as JobSetupStatus,
  skills: null as unknown as SkillsOut,
  skillsProps: [] as { reloadKey?: number }[],
  preview: null as unknown as PostingPreview,
  codes: [] as string[],
}));

vi.mock("@/lib/api", () => api);
vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "job-1" }),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));
// A STABLE toast: the page's load callback depends on it, and a fresh
// function per render re-runs the load effect for ever.
const toaster = vi.hoisted(() => ({ toast: vi.fn() }));
const activity = vi.hoisted(() => ({ report: vi.fn(), fail: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toaster }));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => permissions,
}));
// The team and approvals have their own tests in components/access.
vi.mock("./job-people", () => ({ JobPeople: () => <section aria-label="Team stub" /> }));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/components/role-type-badge", () => ({ RoleTypeBadge: () => null }));
vi.mock("@/components/posting-window", () => ({
  PostingWindowBanner: ({ onClose, onRenew }: { onClose?: () => void; onRenew?: () => void }) => (
    <>
      {onClose ? <button type="button">Close stub</button> : null}
      {onRenew ? <button type="button">Renew stub</button> : null}
    </>
  ),
}));
vi.mock("@/components/assessment-retention-panel", () => ({
  AssessmentRetentionPanel: () => null,
}));
vi.mock("@/components/candidate-ranking-table", () => ({
  CandidateRankingTable: () => null,
}));
vi.mock("@/components/ai-matching", () => ({
  AiMatchingPanel: ({ canRun }: { canRun: boolean }) => (
    <section aria-label="AI Matching stub">{canRun ? "may run" : "reads only"}</section>
  ),
}));
vi.mock("@/components/databank-upload", () => ({ DatabankUpload: () => null }));
vi.mock("@/components/pipeline-status", () => ({ PipelineFunnel: () => null }));
vi.mock("@/components/email-composition-modal", () => ({
  EmailCompositionModal: () => null,
}));
vi.mock("@/components/intelligence/requisition-panel", () => ({ RequisitionPanel: () => null }));
vi.mock("@/components/ppi-report-modal", () => ({ PPIReportModal: () => null }));
vi.mock("@/components/assessment-transcript", () => ({
  AssessmentTranscriptModal: () => null,
}));
vi.mock("@/components/matching-reasoning", () => ({ MatchingReasoning: () => null }));
vi.mock("@/components/ai-activity", () => ({
  AiActivityIndicator: () => null,
  useAiActivity: () => activity,
}));
vi.mock("@/components/job-publish-card", () => ({
  JobPublishCard: ({ onSetup }: { onSetup?: (setup: JobSetupStatus) => void }) => {
    React.useEffect(() => {
      onSetup?.(fixtures.setup);
    }, [onSetup]);
    return <section aria-label="Publish stub" />;
  },
}));
vi.mock("@/components/job-skills", () => ({
  JobSkillsPanel: (props: { onLoaded?: (view: SkillsOut) => void; reloadKey?: number }) => {
    fixtures.skillsProps.push(props);
    const { onLoaded } = props;
    React.useEffect(() => {
      onLoaded?.(fixtures.skills);
    }, [onLoaded]);
    return <section aria-label="Skills stub" />;
  },
}));

import OrgJobDetailPage from "./page";

const JOB = {
  id: "job-1",
  title: "Backend Engineer",
  department: "Platform",
  requirement_period: "Immediate",
  grade: "Managerial",
  pay_min_inr: 1800000,
  pay_max_inr: 2400000,
  work_mode: "Hybrid",
  work_location: "Pune",
  hiring_team: [
    { role: "hr_head", name: "Kavita Rao", email: "kavita@example.com" },
    { role: "recruiter", name: "Arjun Mehta", email: "arjun@example.com" },
  ],
  status: "published",
  experience_min_years: 3,
  experience_max_years: 6,
  jd_markdown: "# Backend Engineer\n\nBuild the ingestion services.",
  jd: { description: "Build the ingestion services.", reporting_to: "CTO" },
  about_company: "We build payroll software.",
  work_life: null,
  benefits: null,
  overridden_sections: [],
};

function setup(overrides: Partial<JobSetupStatus> = {}): JobSetupStatus {
  return {
    job_id: "job-1",
    jd_ready: true,
    skills_draft_status: "drafted",
    skills_saved: true,
    skills_locked: false,
    grade_locked: false,
    published: true,
    ready_for_candidates: true,
    publish_blocked_reason: null,
    ...overrides,
  };
}

function skills(overrides: Partial<SkillsOut> = {}): SkillsOut {
  return {
    job_id: "job-1",
    draft_status: "drafted",
    draft_error: null,
    saved: true,
    locked: false,
    max_per_bucket: 5,
    human_authored_names: [],
    blocking_reason: null,
    buckets: {
      must_have: [{ id: "s1", name: "Python", source: "jd" }],
      nice_to_have: [{ id: "s2", name: "Terraform", source: "team" }],
      behavioural: [
        { id: "s3", name: "Owns incidents to closure", source: "jd" },
      ],
    },
    can_edit: { must_have: true, nice_to_have: true, behavioural: true },
    can_save: true,
    ...overrides,
  };
}

afterEach(cleanup);
beforeEach(() => {
  api.apiGet.mockReset();
  api.apiPatch.mockReset();
  api.apiPost.mockReset();
  api.apiGet.mockImplementation(async (path: string) => {
    if (path === "/jobs/job-1") return { ...JOB };
    if (path === "/jobs/job-1/access") {
      return { permissions: fixtures.codes, job_role: "recruiter", reach: "assigned" };
    }
    if (path === "/companies/me/profile") return { company_name: "Acrm Corp" };
    if (path === "/api/v2/assessments/jobs/job-1/posting-preview") return fixtures.preview;
    throw new Error(`unexpected read ${path}`);
  });
  fixtures.setup = setup();
  fixtures.skills = skills();
  fixtures.preview = preview();
  fixtures.skillsProps = [];
  fixtures.codes = [
    "edit_job_description", "publish_job", "close_job", "view_candidate_ratings", "view_candidate_reports",
  ];
});

function preview(overrides: Partial<PostingPreview> = {}): PostingPreview {
  return {
    job_id: "job-1",
    title: "Backend Engineer",
    department: "Platform",
    job_level: "Managerial",
    pay_min_inr: 1800000,
    pay_max_inr: 2400000,
    work_mode: "Hybrid",
    work_location: "Pune",
    experience_band: "3 to 6 years",
    jd_markdown: "Build the ingestion services.",
    company_name: "Acrm Corp",
    about_company: "We build payroll software.",
    work_life: null,
    benefits: null,
    skills_saved: true,
    published: true,
    public_application_url: null,
    publish_blocked_reason: null,
    frozen: false,
    frozen_at: null,
    frozen_reason: null,
    ...overrides,
  };
}

const previewReads = () =>
  api.apiGet.mock.calls.filter(([path]) => String(path).endsWith("/posting-preview")).length;

/** True when `a` comes before `b` in the document. */
function before(a: Element, b: Element): boolean {
  return Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
}

async function renderPage() {
  render(<OrgJobDetailPage />);
  await screen.findByRole("heading", { level: 1, name: "Backend Engineer" });
  await screen.findByRole("region", { name: "Publish stub" });
}

/** Somebody else's answer for one read; every other read keeps its own. */
function refuse(refused: string, status: number) {
  const usual = api.apiGet.getMockImplementation() as (path: string) => Promise<unknown>;
  api.apiGet.mockImplementation(async (path: string) => {
    if (path === refused) throw Object.assign(new Error("Not found"), { status });
    return usual(path);
  });
}

describe("what this person may do on this job", () => {
  it("offers only the controls the job's own answer allows, whatever the account holds", async () => {
    fixtures.codes = ["edit_job_description"];
    await renderPage();
    expect(await screen.findByRole("button", { name: /Edit description/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Close stub" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Renew stub" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Candidates" })).toBeNull();
  });

  it("shows what AI Matching needs to everybody on the job, and the run by permission", async () => {
    await renderPage();
    expect((await screen.findByRole("region", { name: "AI Matching stub" })).textContent).toBe("reads only");
    cleanup();
    fixtures.codes = [...fixtures.codes, "trigger_matching"];
    await renderPage();
    expect((await screen.findByRole("region", { name: "AI Matching stub" })).textContent).toBe("may run");
  });

  it.each(["/jobs/job-1", "/jobs/job-1/access"])(
    "shows one clean not found when %s does not exist for them",
    async (path) => {
      refuse(path, 404);
      render(<OrgJobDetailPage />);
      expect(await screen.findByRole("heading", { level: 1, name: "Job not found" })).toBeTruthy();
      expect(screen.getByRole("link", { name: "Go to Jobs" }).getAttribute("href")).toBe("/org/jobs");
      expect(screen.queryByRole("region", { name: "Team stub" })).toBeNull();
      expect(screen.queryByText("Backend Engineer")).toBeNull();
    }
  );

  it("says when the check itself failed, and asks again", async () => {
    refuse("/jobs/job-1/access", 503);
    await renderPage();
    const alert = await screen.findByText(/could not be checked/);
    expect(screen.queryByRole("button", { name: /Edit description/ })).toBeNull();
    api.apiGet.mockImplementation(async (path: string) =>
      path === "/jobs/job-1/access"
        ? { permissions: ["edit_job_description"], job_role: null, reach: "company" }
        : fixtures.preview
    );
    fireEvent.click(within(alert.parentElement as HTMLElement).getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("button", { name: /Edit description/ })).toBeTruthy();
  });
});

describe("the job's sections", () => {
  it("has no tabs and no candidate table; it summarises and links to the Candidates page", async () => {
    await renderPage();
    expect(screen.queryAllByRole("tab")).toEqual([]);
    const summary = screen.getByRole("region", { name: "Candidates" });
    expect(
      within(summary).getByRole("link", { name: "View candidates" }).getAttribute("href")
    ).toBe("/org/candidates?job=job-1");
    for (const gone of [/Run AI matching/, /Send assessment invitations/, /Upload/]) {
      expect(screen.queryByRole("button", { name: gone })).toBeNull();
    }
  });

  it("shows the level, the pay, the workplace and the hiring team in seat order", async () => {
    await renderPage();
    const info = screen.getByLabelText("Job information");
    expect(within(info).getByText("Managerial")).toBeTruthy();
    expect(within(info).getByText("₹18,00,000 to ₹24,00,000 a year")).toBeTruthy();
    expect(within(info).getByText("Hybrid, Pune")).toBeTruthy();
    const team = screen.getByRole("region", { name: "Hiring team" });
    const rows = within(team).getAllByRole("row").slice(1).map((row) => row.textContent);
    expect(rows).toEqual([
      "RecruiterArjun Mehtaarjun@example.com",
      "Hiring ManagerNot namedNot named",
      "HR HeadKavita Raokavita@example.com",
      "Functional HeadNot namedNot named",
    ]);
  });
});

describe("the setup chain (unfrozen)", () => {
  it("runs JD, Skills, Final Job Posting, Publish", async () => {
    await renderPage();

    const jd = screen.getByRole("heading", { level: 3, name: "Job description" });
    const skillsPanel = screen.getByRole("region", { name: "Skills stub" });
    const preview = screen.getByRole("heading", { level: 3, name: "Final job posting" });
    const publish = screen.getByRole("region", { name: "Publish stub" });

    expect(before(jd, skillsPanel)).toBe(true);
    expect(before(skillsPanel, preview)).toBe(true);
    expect(before(preview, publish)).toBe(true);
  });

  it("previews the server's posting and shows no frozen banner", async () => {
    await renderPage();

    const posting = await screen.findByRole("article", { name: "Posting preview" });
    expect(within(posting).getByText("Acrm Corp · Platform")).toBeTruthy();
    expect(screen.queryByText("This job is frozen")).toBeNull();
    expect(screen.getByRole("button", { name: /Edit description/ })).toBeTruthy();
  });

  it("re-reads the skills and the preview after a JD save (a draft may start)", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB, jd_markdown: "Build the warehouse." });
    await renderPage();
    await screen.findByRole("article", { name: "Posting preview" });
    const readsBefore = previewReads();
    const skillsKeyBefore = fixtures.skillsProps.at(-1)?.reloadKey ?? 0;

    fireEvent.click(screen.getByRole("button", { name: /Edit description/ }));
    fireEvent.click(screen.getByRole("button", { name: "Save description" }));

    await waitFor(() =>
      expect(fixtures.skillsProps.at(-1)?.reloadKey).toBe(skillsKeyBefore + 1)
    );
    await waitFor(() => expect(previewReads()).toBeGreaterThan(readsBefore));
  });
});

describe("the preview's reads", () => {
  it("asks for the posting once on arrival, and again only when the skills move", async () => {
    await renderPage();
    await screen.findByRole("article", { name: "Posting preview" });
    expect(previewReads()).toBe(1);

    const { onLoaded } = fixtures.skillsProps.at(-1) as { onLoaded: (view: SkillsOut) => void };
    act(() => onLoaded(skills())); // The same answer read again moves nothing.
    expect(previewReads()).toBe(1);
    act(() => onLoaded(skills({ saved: false })));
    await waitFor(() => expect(previewReads()).toBe(2));
  });
});

describe("two open editors", () => {
  const editor = (name: string | RegExp) => screen.getByLabelText(name) as HTMLTextAreaElement;
  const openBoth = async () => {
    await renderPage();
    fireEvent.click(await screen.findByRole("button", { name: /Edit description/ }));
    fireEvent.click(screen.getByRole("button", { name: /Edit details/ }));
    fireEvent.change(editor("Job description document"), { target: { value: "Typed description" } });
    fireEvent.change(editor("Work life"), { target: { value: "Typed work life" } });
  };

  it("keeps unsaved details when the description is saved", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB, jd_markdown: "Typed description" });
    await openBoth();
    fireEvent.click(screen.getByRole("button", { name: "Save description" }));
    await waitFor(() => expect(screen.queryByLabelText("Job description document")).toBeNull());
    expect(editor("Work life").value).toBe("Typed work life");
    // The one just saved opens on what the server holds.
    fireEvent.click(screen.getByRole("button", { name: /Edit description/ }));
    expect(editor("Job description document").value).toBe("Typed description");
  });

  it("keeps an unsaved description when the details are saved", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB, work_life: "Typed work life" });
    await openBoth();
    fireEvent.click(screen.getByRole("button", { name: "Save details" }));
    await waitFor(() => expect(screen.queryByLabelText("Work life")).toBeNull());
    expect(editor("Job description document").value).toBe("Typed description");
  });
});

it("does not load the candidate panels that moved to the Candidates page", () => {
  const source = readFileSync(join(__dirname, "page.tsx"), "utf8");
  for (const moved of ["ppi-report-modal", "assessment-transcript", "matching-reasoning", "ai-activity"]) {
    expect(source).not.toContain(moved);
  }
});

describe("a frozen job", () => {
  const FROZEN_AT = "2026-09-28T10:15:00Z";
  // The server's own sentence (s4-api-shapes.md section 2), carrying its date.
  const SENTENCE =
    "The job description and skills are frozen because a candidate has applied. Frozen since 28 Sep 2026.";

  beforeEach(() => {
    fixtures.setup = setup({
      skills_locked: true,
      grade_locked: true,
      frozen: true,
      frozen_at: FROZEN_AT,
      frozen_reason: SENTENCE,
    });
    fixtures.skills = skills({ locked: true });
  });

  it("shows the server's sentence, with its date, in a banner", async () => {
    await renderPage();

    const banner = (await screen.findByText("This job is frozen")).closest(
      "[role='status']"
    ) as HTMLElement;
    expect(within(banner).getByText(SENTENCE)).toBeTruthy();
  });

  it("says the date from frozen_at when the server sends no sentence", async () => {
    fixtures.setup = setup({
      skills_locked: true,
      grade_locked: true,
      frozen: true,
      frozen_at: FROZEN_AT,
    });
    await renderPage();

    const expectedDate = new Date(FROZEN_AT).toLocaleDateString(undefined, {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
    expect(await screen.findByText("This job is frozen")).toBeTruthy();
    expect(screen.getByText(`Frozen on ${expectedDate}.`)).toBeTruthy();
    // The retired assessment-start sentences are never hard-coded again.
    expect(screen.queryByText(/started the assessment/)).toBeNull();
  });

  it("reads a frozen job from skills_locked on a server without the frozen flag", async () => {
    fixtures.setup = setup({ skills_locked: true, grade_locked: true });
    await renderPage();
    expect(await screen.findByText("This job is frozen")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Edit description/ })).toBeNull();
  });

  it("offers no JD edit, and keeps the title, band and grade read-only", async () => {
    await renderPage();
    await screen.findByText("This job is frozen");

    expect(screen.queryByRole("button", { name: /Edit description/ })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Edit details/ }));
    expect((screen.getByLabelText(/^Title/) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByLabelText(/Experience from/) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByLabelText(/Experience to/) as HTMLInputElement).disabled).toBe(true);
    expect((document.getElementById("job-grade") as HTMLButtonElement).disabled).toBe(true);
    // Each frozen field says why in the server's own sentence.
    expect(screen.getAllByText(SENTENCE).length).toBeGreaterThanOrEqual(4);
    // The company sections are not frozen.
    expect((screen.getByLabelText(/About company/) as HTMLTextAreaElement).disabled).toBe(false);
    expect((screen.getByLabelText(/Department/) as HTMLInputElement).disabled).toBe(false);
  });

  it("saves the details without sending a single frozen field", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB, about_company: "We build payroll and HR software." });
    await renderPage();
    await screen.findByText("This job is frozen");

    fireEvent.click(screen.getByRole("button", { name: /Edit details/ }));
    fireEvent.change(screen.getByLabelText(/About company/), {
      target: { value: "We build payroll and HR software." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save details" }));

    await waitFor(() => expect(api.apiPatch).toHaveBeenCalledTimes(1));
    const [path, body] = api.apiPatch.mock.calls[0];
    expect(path).toBe("/jobs/job-1");
    expect(body).toEqual(
      expect.objectContaining({ about_company: "We build payroll and HR software." })
    );
    for (const frozenField of [
      "title",
      "experience_min_years",
      "experience_max_years",
      "grade",
    ]) {
      expect(body).not.toHaveProperty(frozenField);
    }
  });
});

describe("the unfrozen details save", () => {
  it("still sends the title and the band", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB });
    await renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Edit details/ }));
    expect((screen.getByLabelText(/^Title/) as HTMLInputElement).disabled).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Save details" }));

    await waitFor(() => expect(api.apiPatch).toHaveBeenCalledTimes(1));
    expect(api.apiPatch.mock.calls[0][1]).toEqual(
      expect.objectContaining({
        title: "Backend Engineer",
        experience_min_years: 3,
        experience_max_years: 6,
      })
    );
  });
});
