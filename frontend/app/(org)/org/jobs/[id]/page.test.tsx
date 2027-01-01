// @vitest-environment jsdom
//
// The job page's setup, as the owner ruled it (build document section 9 and
// the job page design of 2026-12-28):
//
//     JD -> Skills -> Final Job Posting -> Publish and lock
//     Four flat section cards; one opens at a time; all closed on arrival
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
  setup: null as JobSetupStatus | null,
  setupHeld: false,
  skills: null as unknown as SkillsOut,
  skillsProps: [] as { reloadKey?: number }[],
  preview: null as unknown as PostingPreview,
  codes: [] as string[],
}));

vi.mock("@/lib/api", () => api);
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "job-1" }),
  useRouter: () => router,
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
  PageHeader: ({ title, actions }: { title: string; actions?: React.ReactNode }) => (
    <>
      <h1>{title}</h1>
      {actions}
    </>
  ),
}));
vi.mock("@/components/role-type-badge", () => ({ RoleTypeBadge: () => null }));
vi.mock("@/components/posting-window", () => ({
  PostingWindowBanner: ({
    onClose,
    onHold,
    onActivate,
  }: {
    onClose?: () => void;
    onHold?: () => void;
    onActivate?: () => void;
  }) => (
    <>
      {onClose ? <button type="button">Close stub</button> : null}
      {onHold ? (
        <button type="button" onClick={onHold}>
          Hold stub
        </button>
      ) : null}
      {onActivate ? (
        <button type="button" onClick={onActivate}>
          Activate stub
        </button>
      ) : null}
    </>
  ),
}));
vi.mock("@/components/assessment-retention-panel", () => ({
  AssessmentRetentionPanel: () => null,
}));
vi.mock("@/components/candidate-ranking-table", () => ({
  CandidateRankingTable: () => null,
}));
vi.mock("@/components/databank-upload", () => ({ DatabankUpload: () => null }));
vi.mock("@/components/intelligence/requisition-panel", () => ({ RequisitionPanel: () => null }));
vi.mock("@/components/assessment-transcript", () => ({
  AssessmentTranscriptModal: () => null,
}));
vi.mock("@/components/matching-reasoning", () => ({ MatchingReasoning: () => null }));
vi.mock("@/components/ai-activity", () => ({
  AiActivityIndicator: () => null,
  useAiActivity: () => activity,
}));
vi.mock("@/components/job-publish-card", () => ({
  JobPublishCard: ({ onSetup }: { onSetup?: (setup: JobSetupStatus | null) => void }) => {
    const held = fixtures.setupHeld;
    React.useEffect(() => {
      if (!held) onSetup?.(fixtures.setup);
    }, [onSetup, held]);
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
  fixtures.setupHeld = false;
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

/** Hidden content is invisible to getByRole, so a section is opened first. */
const openSection = (name: RegExp) =>
  fireEvent.click(screen.getByRole("button", { name }));
const CANDIDATES_LINK = "Check out Candidates that applied to this job here";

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
    openSection(/^Job description/);
    expect(await screen.findByRole("button", { name: /Edit description/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Close stub" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Hold stub" })).toBeNull();
    expect(screen.queryByRole("link", { name: CANDIDATES_LINK })).toBeNull();
    expect(screen.queryByRole("link", { name: "V-HINT Analysis" })).toBeNull();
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
    openSection(/^Job description/);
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
  it("has no tabs and no candidate table; one line links to the Candidates page", async () => {
    await renderPage();
    expect(screen.queryAllByRole("tab")).toEqual([]);
    expect(screen.getByRole("link", { name: CANDIDATES_LINK }).getAttribute("href")).toBe(
      "/org/candidates?job=job-1"
    );
    expect(screen.queryByRole("link", { name: "View candidates" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Candidates" })).toBeNull();
    for (const gone of [/Run AI matching/, /Send assessment invitations/, /Upload/]) {
      expect(screen.queryByRole("button", { name: gone })).toBeNull();
    }
  });

  it("keeps the V-HINT Analysis reachable from the header", async () => {
    await renderPage();
    expect(screen.getByRole("link", { name: "V-HINT Analysis" }).getAttribute("href")).toBe(
      "/org/jobs/job-1/vhint"
    );
  });

  it("shows the level, the pay, the workplace and the hiring team in seat order", async () => {
    await renderPage();
    openSection(/^Job details/);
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

    const hidden = { hidden: true };
    const jd = screen.getByRole("heading", { level: 3, name: "Job description", ...hidden });
    const skillsPanel = screen.getByRole("region", { name: "Skills stub", ...hidden });
    const preview = screen.getByRole("heading", { level: 3, name: "Final job posting", ...hidden });
    const publish = screen.getByRole("region", { name: "Publish stub" });

    expect(before(jd, skillsPanel)).toBe(true);
    expect(before(skillsPanel, preview)).toBe(true);
    expect(before(preview, publish)).toBe(true);
  });

  it("previews the server's posting and shows no frozen banner", async () => {
    await renderPage();
    openSection(/^Final job posting/);

    const posting = await screen.findByRole("article", { name: "Posting preview" });
    expect(within(posting).getByText("Acrm Corp · Platform")).toBeTruthy();
    expect(screen.queryByText("This job is frozen")).toBeNull();
    openSection(/^Job description/);
    expect(screen.getByRole("button", { name: /Edit description/ })).toBeTruthy();
  });

  it("re-reads the skills and the preview after a JD save (a draft may start)", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB, jd_markdown: "Build the warehouse." });
    await renderPage();
    await screen.findByRole("article", { name: "Posting preview", hidden: true });
    const readsBefore = previewReads();
    const skillsKeyBefore = fixtures.skillsProps.at(-1)?.reloadKey ?? 0;
    openSection(/^Job description/);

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
    await screen.findByRole("article", { name: "Posting preview", hidden: true });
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
    openSection(/^Job description/);
    fireEvent.click(await screen.findByRole("button", { name: /Edit description/ }));
    openSection(/^Job details/);
    fireEvent.click(screen.getByRole("button", { name: /Edit details/ }));
    fireEvent.change(editor("Job description document"), { target: { value: "Typed description" } });
    fireEvent.change(editor("Work life"), { target: { value: "Typed work life" } });
  };

  it("keeps unsaved details when the description is saved", async () => {
    api.apiPatch.mockResolvedValue({ ...JOB, jd_markdown: "Typed description" });
    await openBoth();
    openSection(/^Job description/);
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
  for (const moved of [
    "ppi-report-modal",
    "assessment-transcript",
    "matching-reasoning",
    "ai-activity",
    "ai-matching",
    "pipeline-status",
  ]) {
    expect(source).not.toContain(moved);
  }
});

describe("a frozen job", () => {
  const FROZEN_AT = "2026-09-28T10:15:00Z";
  // The server's own sentence (s4-api-shapes.md section 2), carrying its date.
  const SENTENCE =
    "This job was published and locked on 28 Dec 2026, so no further changes are allowed.";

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

  const held = () => {
    const box = screen.queryByText("This job is frozen")?.closest("[role='status']");
    return box ? box.className.split(" ").includes("invisible") : null;
  };
  const published = () => {
    const usual = api.apiGet.getMockImplementation() as (path: string) => Promise<unknown>;
    api.apiGet.mockImplementation(async (path: string) =>
      path === "/jobs/job-1" ? { ...JOB, ratified_at: FROZEN_AT } : usual(path)
    );
  };

  it("keeps the notice's space on a published job until the checklist has answered", async () => {
    published();
    fixtures.setupHeld = true;
    const { rerender } = render(<OrgJobDetailPage />);
    await screen.findByRole("region", { name: "Publish stub" });
    expect(held()).toBe(true);
    fixtures.setupHeld = false;
    rerender(<OrgJobDetailPage />);
    await waitFor(() => expect(held()).toBe(false));
    expect(screen.getByText(SENTENCE)).toBeTruthy();
  });

  it("gives the space back when the checklist could not be read", async () => {
    published();
    fixtures.setup = null;
    render(<OrgJobDetailPage />);
    await screen.findByRole("region", { name: "Publish stub" });
    await waitFor(() => expect(held()).toBeNull());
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

    openSection(/^Job description/);
    expect(screen.queryByRole("button", { name: /Edit description/ })).toBeNull();

    openSection(/^Job details/);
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

    openSection(/^Job details/);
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

    openSection(/^Job details/);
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

describe("the four section cards", () => {
  const card = (name: RegExp) => screen.getByRole("button", { name });
  const expanded = (name: RegExp) => card(name).getAttribute("aria-expanded");

  it("are all closed on arrival", async () => {
    await renderPage();
    for (const name of [/^Job description/, /^Job details/, /^Skills/, /^Final job posting/]) {
      expect(expanded(name)).toBe("false");
    }
    expect(screen.queryByRole("heading", { level: 3, name: "Job description" })).toBeNull();
  });

  it("open one at a time, and a second click closes it", async () => {
    await renderPage();
    openSection(/^Job description/);
    expect(expanded(/^Job description/)).toBe("true");
    expect(screen.getByRole("heading", { level: 3, name: "Job description" })).toBeTruthy();
    openSection(/^Skills/);
    expect(expanded(/^Skills/)).toBe("true");
    expect(expanded(/^Job description/)).toBe("false");
    expect(screen.getByRole("region", { name: "Skills stub" })).toBeTruthy();
    openSection(/^Skills/);
    expect(expanded(/^Skills/)).toBe("false");
    expect(screen.queryByRole("region", { name: "Skills stub" })).toBeNull();
  });

  it("keep an unsaved description through a collapse", async () => {
    await renderPage();
    openSection(/^Job description/);
    fireEvent.click(screen.getByRole("button", { name: /Edit description/ }));
    fireEvent.change(screen.getByLabelText("Job description document"), {
      target: { value: "Typed, not saved" },
    });
    expect(card(/^Job description/).textContent).toContain("Editing, not saved");
    openSection(/^Job description/);
    openSection(/^Job description/);
    expect((screen.getByLabelText("Job description document") as HTMLTextAreaElement).value).toBe(
      "Typed, not saved"
    );
  });

  it("open Skills from #job-skills", async () => {
    window.location.hash = "#job-skills";
    try {
      await renderPage();
      expect(expanded(/^Skills/)).toBe("true");
    } finally {
      window.location.hash = "";
    }
  });

  it("wait for the job, so its header does not push them down", async () => {
    const usual = api.apiGet.getMockImplementation() as (path: string) => Promise<unknown>;
    let arrive: () => void = () => undefined;
    const held = new Promise<void>((resolve) => (arrive = resolve));
    api.apiGet.mockImplementation(async (path: string) => {
      if (path === "/jobs/job-1") await held;
      return usual(path);
    });
    window.location.hash = "#job-skills";
    try {
      render(<OrgJobDetailPage />);
      expect(screen.getByRole("status", { name: "Loading the job" })).toBeTruthy();
      expect(screen.queryByRole("button", { name: /^Job description/ })).toBeNull();
      arrive();
      expect(await screen.findByRole("button", { name: /^Job description/ })).toBeTruthy();
      expect(expanded(/^Skills/)).toBe("true");
      expect(screen.queryByRole("status", { name: "Loading the job" })).toBeNull();
    } finally {
      window.location.hash = "";
    }
  });

  it("show a failed job load without a click", async () => {
    refuse("/jobs/job-1", 503);
    render(<OrgJobDetailPage />);
    expect(await screen.findByText("This job could not be loaded")).toBeTruthy();
  });
});

describe("the job's 30 days", () => {
  it("puts the job on hold through its own route", async () => {
    api.apiPost.mockResolvedValue({ ...JOB, validity_state: "on_hold" });
    await renderPage();
    fireEvent.click(screen.getByRole("button", { name: "Hold stub" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/put-on-hold"));
  });

  it("activates a job past its 30 days as a new job, in the owner's words", async () => {
    fixtures.codes = [...fixtures.codes, "create_job"];
    api.apiPost.mockResolvedValue({ ...JOB, id: "job-2" });
    await renderPage();
    fireEvent.click(screen.getByRole("button", { name: "Activate stub" }));
    expect(
      await screen.findByText(
        "30 days are over for this job, so it will be activated as a new job. Your existing candidates will be available, and new V-HINT reports will use credits."
      )
    ).toBeTruthy();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Activate as new job" }));
    await waitFor(() => expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/activate-as-new"));
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/org/jobs/job-2"));
  });
});
