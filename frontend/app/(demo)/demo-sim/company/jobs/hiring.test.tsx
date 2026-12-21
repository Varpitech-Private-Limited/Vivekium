// @vitest-environment jsdom
// The hiring journey through its pages: publishing, and a candidate arriving
// by the application link.
import * as React from "react";
import { cleanup, configure, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { ToastProvider } from "@/components/ui/toast";
import { publishJob } from "@/lib/demo-sim/hiring";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";

const nav = vi.hoisted(() => ({ params: {} as Record<string, string>, query: "", push: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/demo-sim/company/jobs",
  useSearchParams: () => new URLSearchParams(nav.query),
  useParams: () => nav.params,
  useRouter: () => ({ push: nav.push }),
}));

import CandidateLayout from "../../candidate/layout";
import ApplyPage from "../../candidate/jobs/[id]/page";
import JobPage from "./[id]/page";
import CandidatesPage from "../candidates/page";
import SettingsPage from "./[id]/vhint/page";
import ReportPage from "./[id]/vhint/[applicationId]/page";
import NewJobPage from "./new/page";

configure({ asyncUtilTimeout: 8_000 });
vi.setConfig({ testTimeout: 30_000 });

const open = async (page: React.ReactNode, params: Record<string, string>, query = "") => {
  cleanup();
  nav.params = params;
  nav.query = query;
  render(<ToastProvider>{page}</ToastProvider>);
  await waitFor(() => expect(screen.queryByRole("status", { name: /^Loading/ })).toBeNull());
};
const FLEET = { id: "job-fleet" };
const button = (name: string | RegExp) => screen.getByRole("button", { name }) as HTMLButtonElement;

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  nav.push.mockReset();
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  update((draft) => void (draft.session.company = "p-hr"));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("publishes a job with its description and skills saved, and no step for leaders", async () => {
  update((draft) => void (draft.session.company = "p-manager"));
  await open(<JobPage />, FLEET);
  expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["Job description", "Team", "Candidates"]);
  // The preview a candidate would read has the JD's own skills and never the internal lists.
  const preview = screen.getByRole("heading", { name: "Final Job Posting" }).closest("section, [class*=rounded]") as HTMLElement;
  expect(preview.textContent).toContain("System design");
  expect(preview.textContent).not.toMatch(/Must-have|Nice-to-have|Behavioural|Calm under pressure/);
  expect(screen.queryByRole("button", { name: "Publish job" })).toBeNull();

  update((draft) => void (draft.session.company = "p-recruiter"));
  await open(<JobPage />, FLEET);
  fireEvent.click(button("Publish job"));
  fireEvent.click(await screen.findByRole("button", { name: "Create application link" }));
  expect(((await screen.findByLabelText("Application link")) as HTMLInputElement).value).toContain("/demo-sim/candidate/jobs/job-fleet");
});

it("a candidate cannot apply before the job is published, and is in the pipeline after applying by the link", async () => {
  const page = <CandidateLayout><ApplyPage /></CandidateLayout>;
  await open(page, FLEET);
  expect(screen.getByText("This job is not open")).toBeTruthy();
  expect(screen.queryByText(/keeps delivery fleets visible/)).toBeNull();
  expect(screen.queryByRole("button", { name: "Submit application" })).toBeNull();

  update((draft) => publishJob(draft, "job-fleet"));
  await open(page, FLEET);
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(button("Submit application"));
  await waitFor(() => expect(getState().applications[0].jobId).toBe("job-fleet"));

  update((draft) => void (draft.session.company = "p-recruiter"));
  await open(<JobPage />, FLEET, "tab=candidates");
  expect(screen.getByText("John Doe")).toBeTruthy();
  expect(getState().emails[0]).toMatchObject({ template: "candidate_applied", toName: "John Doe" });
  fireEvent.click(button("Invite John Doe to the assessment"));
  await waitFor(() => expect(getState().emails[0].template).toBe("candidate_action_needed"));
  fireEvent.click(await screen.findByRole("button", { name: "Message John Doe" }));
  fireEvent.change(await screen.findByLabelText(/Your message/), { target: { value: "Welcome, John." } });
  fireEvent.click(button("Send message"));
  expect(await screen.findByText("Welcome, John.", { selector: "li p" })).toBeTruthy();
});

it("shows people without the permission why they cannot act", async () => {
  update((draft) => void (draft.session.company = "p-interviewer"));
  await open(<JobPage />, FLEET);
  expect(screen.queryByRole("button", { name: "Publish job" })).toBeNull();
  expect(screen.getAllByTestId("read-only-notice").length).toBeGreaterThan(2);
});

it("keeps a Functional Head out of another department's job, candidates and analysis, by address too", async () => {
  update((draft) => void (draft.session.company = "p-functional"));
  const data = { id: "job-data", applicationId: "app-riya-data" };
  for (const page of [<JobPage key="job" />, <SettingsPage key="settings" />, <ReportPage key="report" />]) {
    await open(page, data);
    expect(screen.getByText("This job is not in this workspace")).toBeTruthy();
  }
  await open(<CandidatesPage />, {});
  expect(screen.getByText("Jane Roe")).toBeTruthy();
  expect(screen.queryByText("Riya Example")).toBeNull();
});

it("lets a Hiring Manager write to a candidate without moving them", async () => {
  update((draft) => void (draft.session.company = "p-manager"));
  await open(<JobPage />, { id: "job-backend" }, "tab=candidates");
  expect(button("Message Jane Roe")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Select Jane Roe for the job" })).toBeNull();
});

it("drafts a JD from a brief, lets it be edited, and saves the job as a draft", async () => {
  await open(<NewJobPage />, {});
  fireEvent.click(button("Save draft"));
  expect(screen.getByText("Enter a job title.")).toBeTruthy();
  for (const [label, value] of [[/Job title/, "Route Planner"], [/Department/, "Planning"], [/Location/, "Chennai"], [/^Skills/, "SQL, Clear writing"], [/^Brief/, "Own the morning plan"]] as const) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
  fireEvent.click(button("Generate with AI"));
  await screen.findByText(/Draft ready/);
  const description = screen.getByLabelText(/About this role/) as HTMLTextAreaElement;
  expect(description.value).toContain("Own the morning plan.");
  fireEvent.change(description, { target: { value: "Edited by hand." } });
  fireEvent.click(button("Save draft"));
  await waitFor(() => expect(nav.push).toHaveBeenCalled());
  expect(getState().jobs[0]).toMatchObject({ title: "Route Planner", status: "Draft", jd: { description: "Edited by hand.", skills: ["SQL", "Clear writing"] } });
});

it("records a decision on the analysis, asking for a reason when it differs", async () => {
  await open(<ReportPage />, { id: "job-backend", applicationId: "app-jane-backend" });
  for (const title of ["Overall analysis", "Job-based requirements", "Functional alignment", "Business match", "Performance outcomes", "Hiring manager's decision", "Join and Stay"]) {
    expect(screen.getByRole("heading", { level: 2, name: title })).toBeTruthy();
  }
  for (const title of ["Said by the candidate", "Confirmed by someone else", "Our interpretation", "Background verification", "Suggested next step"]) expect(screen.getByText(title)).toBeTruthy();
  fireEvent.click(button("Hold"));
  await screen.findByText(/Give a short reason/);
  await waitFor(() => expect(button("Hold").disabled).toBe(false));
  fireEvent.change(screen.getByLabelText(/^Reason/), { target: { value: "Waiting for a second view" } });
  fireEvent.click(button("Hold"));
  await screen.findByText("Recorded: Hold. Waiting for a second view");
});
