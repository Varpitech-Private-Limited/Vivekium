// @vitest-environment jsdom
//
// Create Job (ReadyPick release, Phase 1): it saves a DRAFT and opens the job
// page, and it never publishes. A JD the server returned from its template
// carries a notice saying so until the recruiter edits it.

import { readFileSync } from "node:fs";

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ api: vi.fn(), apiGet: vi.fn(), apiPost: vi.fn() }));
const { apiGet, apiPost } = api;
const push = vi.hoisted(() => vi.fn());
const toast = vi.hoisted(() => vi.fn());

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: React.ReactNode }) => <h1>{title}</h1>,
}));
vi.mock("@/components/role-type-badge", () => ({ RoleTypeBadge: () => null }));
// Radix Select has no jsdom story; a native select exercises the same
// onValueChange contract the page depends on.
vi.mock("@/components/ui/select", () => ({
  Select: ({
    value,
    onValueChange,
    children,
  }: {
    value: string;
    onValueChange: (value: string) => void;
    children: React.ReactNode;
  }) => (
    <select
      aria-label="choice"
      value={value}
      onChange={(event) => onValueChange(event.target.value)}
    >
      <option value="">Choose</option>
      {children}
    </select>
  ),
  SelectTrigger: () => null,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SelectItem: ({ value, children }: { value: string; children: React.ReactNode }) => (
    <option value={value}>{children}</option>
  ),
}));

import CreateJobPage from "./page";

const NOTICE =
  "This is a template, not an AI draft. The AI writer was unavailable. Edit it before saving.";

afterEach(cleanup);
beforeEach(() => {
  apiGet.mockReset();
  apiPost.mockReset();
  push.mockReset();
  toast.mockReset();
  apiGet.mockImplementation((path: string) => {
    if (path === "/jobs/reporting-to-options") {
      return Promise.resolve({ options: ["CTO"], other_value: "Others" });
    }
    if (path === "/companies/departments") {
      return Promise.resolve([
        { id: "dept-eng", name: "Engineering", is_active: true },
      ]);
    }
    return Promise.resolve({ jobs: [], total_unresolved: 0 });
  });
});

async function fillPosition() {
  fireEvent.change(screen.getByLabelText(/^Job title/), {
    target: { value: "Backend Engineer" },
  });
  // The department is PICKED from the company's list (the leadership
  // release): the first select is the department. The level is a radio,
  // each with its definition beside it.
  await screen.findByRole("option", { name: "Engineering" });
  fireEvent.change(screen.getAllByLabelText("choice")[0], {
    target: { value: "dept-eng" },
  });
  fireEvent.click(screen.getByRole("radio", { name: /^Managerial/ }));
  fireEvent.change(screen.getByLabelText("Min"), { target: { value: "3" } });
  fireEvent.change(screen.getByLabelText("Max"), { target: { value: "6" } });
  fireEvent.change(screen.getByLabelText(/^Requirement period/), {
    target: { value: "Q1 2027" },
  });
  await screen.findByRole("option", { name: "CTO" });
  fireEvent.change(screen.getAllByLabelText("choice")[1], { target: { value: "CTO" } });
  fireEvent.change(screen.getByLabelText(/^Annual pay from/), { target: { value: "1800000" } });
  fireEvent.change(screen.getByLabelText(/^Annual pay to/), { target: { value: "2400000" } });
  fireEvent.change(screen.getAllByLabelText("choice")[2], { target: { value: "Hybrid" } });
  fireEvent.change(screen.getByLabelText(/^Job location/), { target: { value: "Pune" } });
  for (const [label, name] of [
    ["Recruiter", "Arjun Mehta"],
    ["Hiring Manager", "Leela Nair"],
    ["HR Head", "Kavita Rao"],
    ["Functional Head", "Kavya Rao"],
  ]) {
    fireEvent.change(screen.getByLabelText(`${label} name`), { target: { value: name } });
    fireEvent.change(screen.getByLabelText(`${label} email`), {
      target: { value: `${name.split(" ")[0].toLowerCase()}@example.com` },
    });
  }
}

async function generate(generatedByAi: boolean) {
  apiPost.mockResolvedValueOnce({
    jd_markdown: "## Role\nOwn the payments platform.",
    generated_by_ai: generatedByAi,
  });
  fireEvent.click(screen.getByRole("button", { name: /Generate with AI/ }));
  await waitFor(() =>
    expect(apiPost).toHaveBeenCalledWith("/jobs/generate-jd", expect.anything())
  );
}

describe("Create Job", () => {
  it("says a template is a template, until the recruiter edits it", async () => {
    render(<CreateJobPage />);
    await fillPosition();
    await generate(false);

    expect(await screen.findByText(NOTICE)).toBeTruthy();
    expect(toast).toHaveBeenCalledWith(
      expect.objectContaining({ title: "Template draft ready" })
    );
    expect(toast).not.toHaveBeenCalledWith(
      expect.objectContaining({ title: "Draft ready" })
    );

    // The editor opens on the fresh draft; saving the recruiter's edit makes
    // the words theirs and the notice goes.
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(screen.queryByText(NOTICE)).toBeNull());
  });

  it("says nothing of a template when the AI wrote the draft", async () => {
    render(<CreateJobPage />);
    await fillPosition();
    await generate(true);

    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith(expect.objectContaining({ title: "Draft ready" }))
    );
    expect(screen.queryByText(NOTICE)).toBeNull();
  });

  it("does not blame the AI writer when the reports are used up", async () => {
    render(<CreateJobPage />);
    await fillPosition();
    const detail = "Your reports are used up, so new jobs cannot be created.";
    apiPost.mockRejectedValueOnce(Object.assign(new Error(detail), { status: 402 }));
    fireEvent.click(screen.getByRole("button", { name: /Generate with AI/ }));
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith(
        expect.objectContaining({ title: "No draft was written", description: detail })
      )
    );
  });

  it("refuses to save while a field marked required is empty", async () => {
    Element.prototype.scrollIntoView = vi.fn();
    render(<CreateJobPage />);
    await fillPosition();
    await generate(true);
    fireEvent.click(await screen.findByRole("button", { name: "Save" }));
    apiPost.mockClear();

    for (const [field, label, sentence] of [
      [/^Requirement period/, "Q1 2027", "Say how long this requirement stays open."],
      [/^Job title/, "Backend Engineer", "Give the job a title."],
    ] as const) {
      fireEvent.change(screen.getByLabelText(field), { target: { value: " " } });
      fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
      expect(await screen.findByText(sentence)).toBeTruthy();
      fireEvent.change(screen.getByLabelText(field), { target: { value: label } });
    }
    fireEvent.change(screen.getAllByLabelText("choice")[1], { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByText("Say who this person reports to.")).toBeTruthy();
    expect(apiPost).not.toHaveBeenCalled();
  });

  it("saves a draft, never asks to publish, and opens the job page", async () => {
    render(<CreateJobPage />);
    await fillPosition();
    await generate(true);
    fireEvent.click(await screen.findByRole("button", { name: "Save" }));

    apiPost.mockResolvedValueOnce({ id: "job-9" });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));

    await waitFor(() => expect(apiPost).toHaveBeenCalledWith("/jobs", expect.anything()));
    const body = apiPost.mock.calls.find(([path]) => path === "/jobs")?.[1];
    expect(body).not.toHaveProperty("publish");
    expect(body).not.toHaveProperty("level");
    expect(body).toMatchObject({
      title: "Backend Engineer",
      department_id: "dept-eng",
      grade: "Managerial",
      pay_min_inr: 1800000,
      pay_max_inr: 2400000,
      work_mode: "Hybrid",
      work_location: "Pune",
      experience_min_years: 3,
      experience_max_years: 6,
      jd_markdown: "## Role\nOwn the payments platform.",
    });
    await waitFor(() => expect(push).toHaveBeenCalledWith("/org/jobs/job-9"));
    // Nothing on this page publishes: no publish route was ever called.
    expect(apiPost.mock.calls.some(([path]) => String(path).includes("/publish"))).toBe(
      false
    );
    expect(screen.queryByRole("button", { name: /Publish/ })).toBeNull();
    expect(body.hiring_team.map((m: { role: string }) => m.role)).toEqual([
      "recruiter", "hiring_manager", "hr_head", "functional_head",
    ]);
  });

  it("sends the requisition, with the defaults and only what applies", async () => {
    Element.prototype.scrollIntoView = vi.fn();
    render(<CreateJobPage />);
    await fillPosition();
    await generate(true);
    fireEvent.click(await screen.findByRole("button", { name: "Save" }));
    apiPost.mockClear();
    const choose = (name: string) => fireEvent.change(screen.getByRole("option", { name }).closest("select")!, { target: { value: (screen.getByRole("option", { name }) as HTMLOptionElement).value } });

    expect(screen.queryByLabelText(/^Who or what it replaces/)).toBeNull();
    choose("Replacement");
    fireEvent.change(screen.getByLabelText(/^Number of positions/), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByText("Enter 1 or more.")).toBeTruthy();
    expect(screen.getByText("Who or what it replaces is needed.")).toBeTruthy();
    await waitFor(() => expect(document.activeElement?.id).toBe("requisition-positions"));
    expect(apiPost).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/^Number of positions/), { target: { value: "3" } });
    choose("New position");
    apiPost.mockResolvedValueOnce({ id: "job-9" });
    const save = screen.getByRole("button", { name: "Save draft" });
    fireEvent.click(save);
    fireEvent.click(save);
    await waitFor(() => expect(push).toHaveBeenCalledWith("/org/jobs/job-9"));
    expect(apiPost).toHaveBeenCalledTimes(1);
    expect(apiPost.mock.calls[0][1].requisition).toMatchObject({
      positions: 3, priority: "Medium", demand_type: "new", replacement_reference: null,
      agency_involved: false, agency_fee_terms: null, planned_channels: [], bgv_cost: null,
    });
  });

  it("never waits for the Company Profile", () => {
    render(<CreateJobPage />);
    expect(screen.queryByText(/Company Profile/)).toBeNull();
    expect(apiGet).not.toHaveBeenCalledWith("/companies/me/profile");
  });

  it("lets a level card shrink to a phone, which a fieldset does not by itself", () => {
    expect(readFileSync("app/globals.css", "utf8")).toMatch(/\n {2}fieldset \{\s*min-width: 0;/);
  });

  it("offers exactly the five job levels, in order, each with its definition", () => {
    render(<CreateJobPage />);
    const radios = screen.getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((r) => r.value)).toEqual([
      "Entry Level", "Junior", "Managerial", "Leadership", "CXO",
    ]);
    expect(
      screen.getByText("Manages a team, or is responsible for a sub-function or specialised area"),
    ).toBeTruthy();
    // No examples and no years beside a level.
    const legend = screen.getByText("Job level").closest("fieldset")!;
    expect(legend.textContent).not.toMatch(/years|e\.g\.|for example/i);
  });

  it("suggests a level from the duties and reporting line, and the client may keep another", async () => {
    render(<CreateJobPage />);
    await fillPosition();
    fireEvent.change(screen.getByLabelText(/^Main duties/), {
      target: { value: "Lead a team of five engineers." },
    });
    fireEvent.click(screen.getByRole("radio", { name: /^Junior/ }));
    api.api.mockResolvedValueOnce({ suggested_level: "Managerial" });
    fireEvent.click(screen.getByRole("button", { name: /Suggest a level/ }));
    expect(await screen.findByText("Suggested: Managerial. You can choose another level.")).toBeTruthy();
    expect(api.api).toHaveBeenCalledWith(
      "/api/v2/vhint/level-suggestion",
      expect.objectContaining({ method: "POST" }),
    );
    expect(screen.getByText(/Assessed at Junior level/)).toBeTruthy();
    expect((screen.getByRole("radio", { name: /^Junior/ }) as HTMLInputElement).checked).toBe(true);
  });

  it("sends the public duties to the draft and never a private brief", async () => {
    render(<CreateJobPage />);
    await fillPosition();
    fireEvent.change(screen.getByLabelText(/^Main duties/), {
      target: { value: "Own the payments ledger." },
    });
    await generate(true);
    const body = apiPost.mock.calls.find(([path]) => path === "/jobs/generate-jd")?.[1];
    expect(body.duties).toBe("Own the payments ledger.");
    expect(body).not.toHaveProperty("key_requirements");
    expect(screen.queryByLabelText(/Brief for the AI draft/)).toBeNull();
  });

  it("refuses to save without the pay range or the whole hiring team", async () => {
    Element.prototype.scrollIntoView = vi.fn();
    render(<CreateJobPage />);
    await fillPosition();
    await generate(true);
    fireEvent.click(await screen.findByRole("button", { name: "Save" }));
    apiPost.mockClear();
    fireEvent.change(screen.getByLabelText(/^Annual pay to/), { target: { value: "100" } });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByText("The lowest pay cannot be more than the highest.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/^Annual pay to/), { target: { value: "2400000" } });
    fireEvent.change(screen.getByLabelText("HR Head email"), { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByText("Name all four people and give each an email.")).toBeTruthy();
    expect(apiPost).not.toHaveBeenCalled();
  });

  it("carries no helper lines that restate a label", () => {
    render(<CreateJobPage />);
    for (const gone of [
      /Draft with AI/,
      /The AI writes the description/,
      /Comma-separated/,
      /Decides the assessment/,
      /Company Workspace/,
    ]) {
      expect(screen.queryByText(gone)).toBeNull();
    }
  });
});
