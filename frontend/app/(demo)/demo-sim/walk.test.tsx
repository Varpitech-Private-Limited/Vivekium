// @vitest-environment jsdom
// Opens every demo page the way a visitor would, with the network watched.
import * as React from "react";
import { act, cleanup, configure, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/components/ui/toast";
import { moveStage } from "@/lib/demo-sim/actions";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { adjustReports } from "@/lib/demo-sim/workspace";
import { JOHN } from "@/lib/demo-sim/seed";

const nav = vi.hoisted(() => ({ path: "/demo-sim", params: {} as Record<string, string>, push: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => nav.path.split("?")[0],
  useSearchParams: () => new URLSearchParams(nav.path.split("?")[1]),
  useParams: () => nav.params,
  useRouter: () => ({ push: nav.push, replace: nav.push }),
}));

import { DemoBanner } from "./_components/demo-banner";
import BDLayout from "./bd/layout";
import CandidateLayout from "./candidate/layout";
import CompanyLayout from "./company/layout";
import ProviderLayout from "./provider/layout";

// Every page waits like a request would, so a busy machine needs more than the
// one second and five seconds these default to.
configure({ asyncUtilTimeout: 8_000 });
vi.setConfig({ testTimeout: 30_000 });

const fetchSpy = vi.fn();
type Page = { default: React.ComponentType };
const pages = import.meta.glob<Page>("./**/page.tsx");
const LAYOUTS: Record<string, React.ComponentType<{ children: React.ReactNode }>> = {
  bd: BDLayout,
  candidate: CandidateLayout,
  company: CompanyLayout,
  provider: ProviderLayout,
};

async function open(file: string, params: Record<string, string> = {}, query = "") {
  const route = file.replace(/^\.\/|\/?page\.tsx$/g, "");
  nav.params = params;
  nav.path = `/demo-sim/${route.replace(/\[(\w+)\]/g, (_, key) => params[key])}`.replace(/\/$/, "") + query;
  const { default: Page } = await pages[file]();
  const Layout = LAYOUTS[route.split("/")[0]] ?? React.Fragment;
  render(
    <ToastProvider>
      <DemoBanner />
      <Layout><Page /></Layout>
    </ToastProvider>,
  );
  await waitFor(() => expect(screen.queryByRole("status", { name: /^Loading/ })).toBeNull());
}

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  fetchSpy.mockReset();
  nav.push.mockReset();
  vi.stubGlobal("fetch", fetchSpy);
  vi.stubGlobal("XMLHttpRequest", fetchSpy);
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
});
afterEach(() => {
  cleanup();
  expect(fetchSpy).not.toHaveBeenCalled();
  vi.unstubAllGlobals();
});

const IDS: Record<string, string> = { "./candidate/jobs/[id]/page.tsx": "job-sales", "./candidate/assessment/[id]/page.tsx": "app-john-backend" };
const HIRING = { id: "job-backend", applicationId: "app-jane-backend" };
const PARAMS: Record<string, Record<string, string>> = {
  "./company/jobs/[id]/page.tsx": HIRING,
  "./company/jobs/[id]/vhint/page.tsx": HIRING,
  "./company/jobs/[id]/vhint/[applicationId]/page.tsx": HIRING,
  "./verify-employment/[token]/page.tsx": { token: "check-jane-2" },
};
const files = Object.keys(pages).filter((file) => !file.includes("[...missing]"));

describe("every demo page", () => {
  it.each(files)("%s has one title, the sample banner, labelled controls and no network call", async (file) => {
    await open(file, PARAMS[file] ?? (IDS[file] ? { id: IDS[file] } : {}));
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByText("Sample data, nothing here is real")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reset demo data" })).toBeTruthy();
    for (const role of ["button", "link", "textbox", "combobox", "switch", "checkbox"] as const) {
      expect(screen.queryAllByRole(role, { name: "" }), role).toEqual([]);
    }
    for (const link of screen.queryAllByRole("link")) {
      expect(link.getAttribute("href")).toMatch(/^(\/demo-sim|#|\/demo\/)/);
    }
  });
});

describe("the journey", () => {
  it("enters a portal as the chosen persona from the hub", async () => {
    await open("./page.tsx");
    fireEvent.click(screen.getByRole("button", { name: /HR Head/ }));
    expect(getState().session.company).toBe("p-hr");
    expect(nav.push).toHaveBeenCalledWith("/demo-sim/company");
  });

  it("takes a leader to Leadership Intelligence first", async () => {
    await open("./page.tsx");
    fireEvent.click(screen.getByRole("button", { name: /Functional Head/ }));
    expect(nav.push).toHaveBeenCalledWith("/demo-sim/company/leadership");
  });

  it("replaces any uploaded file with John Doe's resume and applies", async () => {
    update((draft) => void (draft.candidates[0].profile.resume = null));
    await open("./candidate/jobs/[id]/page.tsx", { id: "job-sales" });
    fireEvent.change(screen.getByLabelText("Choose your resume"), { target: { files: [new File(["anything"], "holiday.pdf")] } });
    await screen.findByText("john-doe-resume.pdf");
    fireEvent.click(screen.getByRole("button", { name: "Submit application" }));
    expect(screen.getByText(/Tick the box to share/)).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Submit application" }));
    await waitFor(() => expect(getState().applications[0]).toMatchObject({ jobId: "job-sales", candidateId: JOHN, stage: "Applied" }));
  });

  it("asks for the one agreement before the first question, then finishes in words", async () => {
    await open("./candidate/assessment/[id]/page.tsx", { id: "app-john-backend" });
    const agree = screen.getByRole("button", { name: "Continue" }) as HTMLButtonElement;
    expect(agree.disabled).toBe(true);
    expect(screen.queryByLabelText("Your answer")).toBeNull();
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(agree);
    fireEvent.click(await screen.findByRole("button", { name: "Skip these" }));
    for (let i = 0; i < 8; i += 1) {
      const box = await screen.findByLabelText("Your answer");
      fireEvent.change(box, { target: { value: "I built it with two colleagues and we tested every step before release" } });
      fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
      await waitFor(() => expect(screen.queryByRole("button", { name: "Sending" })).toBeNull());
      if (screen.queryByText("Your assessment is complete")) break;
    }
    expect(screen.getByText("Your assessment is complete")).toBeTruthy();
    expect(getState().applications.find((a) => a.id === "app-john-backend")?.stage).toBe("Decision");
  });

  it("moves an application with the demo controls", async () => {
    await open("./candidate/applications/page.tsx");
    const card = screen.getByRole("link", { name: "Data Analyst" }).closest("li") as HTMLElement;
    fireEvent.click(within(card).getByRole("button", { name: "Advance status" }));
    await waitFor(() => expect(getState().applications.find((a) => a.id === "app-john-data")?.stage).toBe("In process"));
  });

  it("ticks only the stages reached when an application is withdrawn", async () => {
    update((draft) => moveStage(draft, "app-john-data", "Closed", "Withdrawn"));
    await open("./candidate/applications/page.tsx");
    const card = screen.getByRole("link", { name: "Data Analyst" }).closest("li") as HTMLElement;
    const steps = within(within(card).getByRole("list", { name: "Application stages" })).getAllByRole("listitem");
    expect(steps.map((step) => step.textContent)).toEqual(["Applied done", "In process not reached", "Action needed not reached", "Decision not reached", "Withdrawn now"]);
  });

  it("gives the candidate side the same refusal when the company has no reports", async () => {
    update((draft) => adjustReports(draft, "co-northwind", -52, "Test", "Priya Sample"));
    await open("./candidate/applications/page.tsx");
    const card = screen.getByRole("link", { name: "Frontend Engineer" }).closest("li") as HTMLElement;
    fireEvent.click(within(card).getByRole("button", { name: "Advance status" }));
    expect((await screen.findAllByText(/Northwind Example Pvt Ltd has no reports left/)).length).toBeGreaterThan(0);
    expect(getState().applications.find((a) => a.id === "app-john-frontend")?.stage).toBe("In process");
  });

  it("signs out, and says so to a candidate who comes back", async () => {
    await open("./candidate/page.tsx");
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Sign out" })));
    expect(screen.getByText("You are signed out")).toBeTruthy();
  });

  it("adds a lead and shows the outreach in the outbox", async () => {
    await open("./bd/page.tsx");
    fireEvent.click(screen.getAllByRole("button", { name: "Write to Marigold Example Textiles" })[0]);
    fireEvent.click(await screen.findByRole("button", { name: "Send" }));
    await waitFor(() => expect(getState().emails[0].template).toBe("outreach"));
    cleanup();
    await open("./bd/outbox/page.tsx");
    expect(screen.getByRole("button", { name: /Hiring at Marigold/ })).toBeTruthy();
  });
});

describe("the company and provider pages", () => {
  const as = (id: string) => update((draft) => void (draft.session.company = id));

  it("shows each role the team controls it has, or the reason it has none", async () => {
    await open("./company/hiring-team/page.tsx");
    expect(screen.getByRole("button", { name: "Deactivate Arjun Sample" })).toBeTruthy();
    cleanup();
    as("p-hr");
    await open("./company/hiring-team/page.tsx");
    expect(screen.getByRole("button", { name: "Deactivate Arjun Sample" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /(Asha|Vikram|Meera|Gita|Dev|Rahul) Sample|Transfer/ })).toBeNull();
    cleanup();
    as("p-recruiter");
    await open("./company/hiring-team/page.tsx");
    expect(screen.getByText(/Only the Company Owner, a Company Admin and the HR Head can invite people/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Edit|Deactivate|Permissions|Transfer|Add department|Rename|Remove/ })).toBeNull();
    cleanup();
    as("p-interviewer");
    await open("./company/hiring-team/page.tsx");
    expect(screen.getByText("Hiring Team is not part of your access")).toBeTruthy();
  });

  it("invites a person from the form", async () => {
    await open("./company/hiring-team/page.tsx");
    fireEvent.click(screen.getByRole("button", { name: "Add team member" }));
    fireEvent.click(await screen.findByRole("button", { name: "Send invitation" }));
    expect(screen.getByText("Enter a name.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: "Zoya Sample" } });
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "zoya.sample@northwind.example" } });
    fireEvent.change(screen.getByLabelText(/^Phone/), { target: { value: "+91 90000 00000" } });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));
    await waitFor(() => expect(getState().staff.at(-1)).toMatchObject({ name: "Zoya Sample", status: "invited" }));
  });

  it("adds a person under the company's own role name", async () => {
    await open("./company/hiring-team/page.tsx");
    fireEvent.click(screen.getByRole("button", { name: "Add team member" }));
    await screen.findByLabelText(/^Role(?! limits)/);
    // The form control behind the list: opening the list in a dialog never settles in jsdom.
    const role = document.querySelector("form select") as HTMLSelectElement;
    expect([...role.options].map((option) => option.textContent).slice(-10)).toEqual(["Founder", "Chairman", "CEO", "MD", "CHRO", "CXO", "Functional Head", "CFO", "CTO", "Custom role"]);
    fireEvent.change(role, { target: { value: "custom" } });
    expect(await screen.findByLabelText(/^Works like/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));
    expect(screen.getByText("Enter a role name.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/^Role name/), { target: { value: "Talent Partner" } });
    fireEvent.change(screen.getByLabelText(/^Name/), { target: { value: "Zoya Sample" } });
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "zoya.sample@northwind.example" } });
    fireEvent.change(screen.getByLabelText(/^Phone/), { target: { value: "+91 90000 00000" } });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));
    await waitFor(() => expect(getState().staff.at(-1)).toMatchObject({ role: "recruiter", roleTitle: "Talent Partner" }));
  });

  it("adds a department, and refuses to remove one somebody heads", async () => {
    await open("./company/hiring-team/page.tsx");
    fireEvent.change(screen.getByLabelText("New department name"), { target: { value: "Legal" } });
    fireEvent.click(screen.getByRole("button", { name: "Add department" }));
    await screen.findByRole("button", { name: "Remove Legal" });
    fireEvent.click(screen.getByRole("button", { name: "Remove Engineering" }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Remove" }));
    expect((await screen.findAllByText(/Rahul Sample heads Engineering/)).length).toBeGreaterThan(0);
    expect(getState().workspaces[0].departments).toContain("Engineering");
  });

  it("gives every leader the same three fields, drafted but not saved until they say so", async () => {
    for (const [id, labels] of [
      ["p-staff-md", ["Company goals", "Company requirements", "The ideal person"]],
      ["p-functional", ["Department goals", "Department requirements", "The ideal person"]],
    ] as const) {
      as(id);
      await open("./company/leadership/page.tsx");
      expect(screen.getAllByRole("link").map((link) => link.textContent)).toContain("Leadership Intelligence");
      const boxes = screen.getAllByRole("textbox") as HTMLTextAreaElement[];
      expect(boxes.map((box) => (box.labels?.[0].textContent ?? "").replace(/\W+$/, ""))).toEqual(labels);
      const before = getState().leadership;
      fireEvent.click(screen.getByRole("button", { name: "Generate draft with AI" }));
      await screen.findByText("AI draft, not saved");
      expect(boxes.every((box) => box.value.trim())).toBe(true);
      expect(getState().leadership).toEqual(before);
      fireEvent.click(screen.getByRole("button", { name: "Save" }));
      await waitFor(() => expect(getState().leadership.find((item) => item.authorId === id)).toMatchObject({ usedDraft: true, goals: boxes[0].value }));
      cleanup();
    }
  });

  it("shows the owner every leader, and who has saved nothing", async () => {
    await open("./company/leadership/page.tsx");
    expect(screen.queryByRole("textbox")).toBeNull();
    const leaders = within(screen.getByRole("region", { name: "Company leaders" }));
    expect(leaders.getByText("Gita Sample, CEO")).toBeTruthy();
    expect(leaders.getByText("Nothing saved yet.")).toBeTruthy();
    expect(within(screen.getByRole("region", { name: "Department heads" })).getByText("Rahul Sample, Functional Head, Engineering")).toBeTruthy();
  });

  it("never shows a candidate the internal skill lists", async () => {
    update((draft) => {
      draft.hiring.setups["job-backend"].skills = { must: ["Secret must"], nice: ["Secret nice"], behavioural: ["Secret habit"] };
      moveStage(draft, "app-john-platform", "Closed", "Not proceeding");
      const { assessment } = draft.applications.find((item) => item.id === "app-john-platform")!;
      assessment.reportDownload = true;
    });
    for (const file of files.filter((name) => name.startsWith("./candidate/"))) {
      await open(file, { id: file.includes("assessment") ? "app-john-backend" : "job-backend" });
      expect(document.body.textContent, file).not.toMatch(/must.have|nice.to.have|behaviou?ral|Secret/i);
      cleanup();
    }
  });

  it("joins from the invitation email and appears active on the Hiring Team page", async () => {
    await open("./company/join/page.tsx", {}, "?invite=e-12");
    fireEvent.click(screen.getByRole("button", { name: "Accept and join" }));
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/demo-sim/company"));
    expect(getState().session.company).toBe("staff-nila");
    cleanup();
    as("p-owner");
    await open("./company/hiring-team/page.tsx");
    expect(screen.queryByRole("button", { name: "Demo: accept the invitation as Nila Sample" })).toBeNull();
  });

  it("turns a deactivated person away at the door", async () => {
    update((draft) => void (draft.staff[3].status = "disabled"));
    as("p-recruiter");
    await open("./company/billing/page.tsx");
    expect(screen.getByText("Arjun Sample can no longer sign in")).toBeTruthy();
  });

  it("simulates a purchase, and shows it to the Provider", async () => {
    await open("./company/billing/page.tsx");
    expect((screen.getByRole("button", { name: "Already bought" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Buy Growth" }));
    expect(screen.getByText(/Nothing is charged and no payment details/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Simulate purchase" }));
    await waitFor(() => expect(getState().workspaces[0].purchases[0].name).toBe("Growth"));
    cleanup();
    await open("./provider/billing/page.tsx");
    expect(screen.getAllByRole("button", { name: "View invoice DEMO-0005" }).length).toBeGreaterThan(0);
  });

  it("writes reports that lapsed since the last visit to the statement", async () => {
    update((draft) => void (draft.workspaces[0].lots[0].expiresAt = "2020-01-01T00:00:00.000Z"));
    await open("./company/billing/page.tsx");
    expect(getState().workspaces[0].ledger.filter((row) => row.event === "expired")).toMatchObject([{ delta: -4 }]);
    expect(getState().workspaces[0].lots[0].left).toBe(0);
  });

  it("opens a customer and adjusts their reports", async () => {
    await open("./provider/page.tsx");
    fireEvent.click(screen.getAllByRole("button", { name: "Open Bluefinch Sample Health Ltd" })[0]);
    fireEvent.change(await screen.findByLabelText(/^Change/), { target: { value: "5" } });
    fireEvent.change(screen.getByLabelText(/^Reason/), { target: { value: "Goodwill" } });
    fireEvent.click(screen.getByRole("button", { name: "Adjust reports" }));
    await screen.findByText(/Available: 5\./);
  });

  it("opens a measure by its link, and says why another has no number", async () => {
    await open("./company/intelligence/page.tsx", {}, "?metric=cost_per_hire");
    const panel = within(await screen.findByRole("dialog", { name: "Cost per hire" }));
    expect(await panel.findByText(/HR has not entered what the recruitment team costs/, { selector: "p" })).toBeTruthy();
  });

  it("keeps an expense a visitor records", async () => {
    await open("./company/intelligence/expenses/page.tsx");
    fireEvent.click(await screen.findByRole("button", { name: /^Void INR 1,20,000/ }));
    fireEvent.change(screen.getByLabelText(/^Reason/), { target: { value: "Entered twice" } });
    fireEvent.click(screen.getByRole("button", { name: "Void expense" }));
    await waitFor(() => expect(getState().intelligence.expenses[0].void_reason).toBe("Entered twice"));
  });
});
