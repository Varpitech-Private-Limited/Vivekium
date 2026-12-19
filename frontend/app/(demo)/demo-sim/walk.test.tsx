// @vitest-environment jsdom
// Opens every demo page the way a visitor would, with the network watched.
import * as React from "react";
import { act, cleanup, configure, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/components/ui/toast";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { JOHN } from "@/lib/demo-sim/seed";

const nav = vi.hoisted(() => ({ path: "/demo-sim", params: {} as Record<string, string>, push: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => nav.path.split("?")[0],
  useSearchParams: () => new URLSearchParams(nav.path.split("?")[1]),
  useParams: () => nav.params,
  useRouter: () => ({ push: nav.push }),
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
const HIRING_PARAMS: Record<string, Record<string, string>> = {
  "./company/jobs/[id]/page.tsx": HIRING,
  "./company/jobs/[id]/vhint/page.tsx": HIRING,
  "./company/jobs/[id]/vhint/[applicationId]/page.tsx": HIRING,
  "./leader/[token]/page.tsx": { token: "job-fleet-rahul" },
  "./verify-employment/[token]/page.tsx": { token: "check-jane-2" },
};
const files = Object.keys(pages).filter((file) => !file.includes("[...missing]"));

describe("every demo page", () => {
  it.each(files)("%s has one title, the sample banner, labelled controls and no network call", async (file) => {
    await open(file, HIRING_PARAMS[file] ? HIRING_PARAMS[file] : IDS[file] ? { id: IDS[file] } : {});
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

  it("asks for every consent before the first question, then finishes in words", async () => {
    await open("./candidate/assessment/[id]/page.tsx", { id: "app-john-backend" });
    const agree = screen.getByRole("button", { name: "I agree to each of these" }) as HTMLButtonElement;
    expect(agree.disabled).toBe(true);
    expect(screen.queryByLabelText("Your answer")).toBeNull();
    for (const box of screen.getAllByRole("checkbox")) fireEvent.click(box);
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
