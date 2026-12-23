// @vitest-environment jsdom

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  AssessmentProgress,
} from "@/components/assessment-progress";
import { ProctoringProvider } from "@/components/proctoring/proctoring-context";
import { ApiError } from "@/lib/api";
import type { ProctoringBridge } from "@/lib/assessment/contracts";
import AssessmentPage from "./page";

const { apiGet, apiPost, apiDelete } = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn(), apiDelete: vi.fn() }));

vi.mock("next/navigation", () => ({
  useParams: () => ({ link_id: "link-1" }),
}));
vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

/**
 * The shell, stubbed to its ONE structural promise: it renders the assessment
 * inside a `ProctoringProvider` and never beside it.
 *
 * Stubbed because the real shell opens a camera, a microphone and two
 * inference workers before it will mount anything, none of which exists in
 * jsdom. Its own screens and gates are covered directly in
 * `components/proctoring/proctoring-shell.test.tsx`; what is left for a
 * page-level test is the wiring, which is exactly what the page is.
 */
vi.mock("@/components/proctoring/proctoring-shell", () => ({
  ProctoringShell: ({ linkId, children }: { linkId: string; children: React.ReactNode }) => (
    <div data-testid="proctoring-shell" data-link-id={linkId}>
      <ProctoringProvider value={STUB_BRIDGE}>{children}</ProctoringProvider>
    </div>
  ),
}));

vi.mock("@/components/assessment/paper-player", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/components/assessment/paper-player")>()),
  PaperPlayer: ({ linkId }: { linkId: string }) => <p data-testid="paper-player">Paper for {linkId}</p>,
}));

vi.mock("@/components/assessment/assessment-conversation", () => ({
  AssessmentConversation: ({ linkId }: { linkId: string }) => (
    <p data-testid="assessment-conversation">Conversation for {linkId}</p>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiGet, apiPost, apiDelete };
});

const CONSENT = "/api/v2/assessments/conversations/links/link-1/consent";
const JOIN_STAY = "/api/v2/assessments/conversations/links/link-1/join-stay";
const PAPER = "/api/v2/assessments/papers/link-1";
const PROJECTS = "/portal/me/projects";

const paper = (state: string, more = {}) => ({
  state,
  message: null,
  job_title: "Backend Engineer",
  level: "Junior",
  minutes: 60,
  server_now: "2026-12-23T10:00:00Z",
  deadline_at: null,
  remaining_seconds: null,
  paused: false,
  sections: [{ key: "conceptual", label: "Conceptual", count: 30 }],
  items: [],
  question: null,
  marked_count: 0,
  submitted_count: 0,
  submit_reason: null,
  ...more,
});

/** What each address answers; an address left out is a mistake in the test. */
function answers(given: Record<string, unknown>) {
  const known: Record<string, unknown> = {
    [CONSENT]: consentState(true),
    [JOIN_STAY]: { intro: "Intro line.", questions: [], answers: {}, finished: true, due: false },
    [PAPER]: paper("ready"),
    ...given,
  };
  apiGet.mockImplementation(async (path: string) => {
    if (!(path in known)) throw new Error(`unexpected GET ${path}`);
    if (known[path] instanceof Error) throw known[path];
    return known[path];
  });
}

function consentState(consented: boolean) {
  return {
    consented,
    consent: {
      text: "Consent text from the server.",
      statements: [],
      consent_version: "2026-12-21.2",
      privacy_policy_version: "v1",
      terms_version: "v1",
    },
  };
}

const STUB_BRIDGE: ProctoringBridge = {
  status: "active",
  sessionId: "ps-1",
  warningsUsed: 0,
  maxWarnings: 3,
  endedMessage: null,
  onWarning: vi.fn(),
  fieldHooksFor: () => ({
    onFieldFocus: vi.fn(),
    onFieldBlur: vi.fn(),
    onKeyDown: vi.fn(),
    onBlockedAction: vi.fn(),
    onOptionClick: vi.fn(),
    onScroll: vi.fn(),
  }),
  collectAnswerBehaviour: () => null,
  onConversationEnded: vi.fn(),
};

beforeEach(() => {
  window.localStorage.clear();
  apiGet.mockReset();
  apiPost.mockReset();
  apiDelete.mockReset();
});
afterEach(cleanup);

describe("candidate assessment progress", () => {
  it("states the exact answered count and draws no bar", () => {
    render(<AssessmentProgress answered={7} total={45} />);

    expect(screen.getByText("Assessment Progress")).toBeTruthy();
    expect(screen.getByText("7 / 45 Questions Answered")).toBeTruthy();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

});

describe("the assessment page", () => {
  it("mounts the paper INSIDE the proctoring shell, never beside it", async () => {
    // Proctoring is mandatory. A page that rendered the paper outside the
    // shell would be an unmonitored assessment, and it would look identical
    // on screen, so containment is what is asserted.
    answers({});
    render(<AssessmentPage />);
    const shell = await screen.findByTestId("proctoring-shell");
    expect(shell.contains(await screen.findByTestId("paper-player"))).toBe(true);
    expect(shell.getAttribute("data-link-id")).toBe("link-1");
    expect(screen.queryByTestId("assessment-conversation")).toBeNull();
  });

  it("finishes a conversation begun before the paper on its own screen", async () => {
    answers({ [PAPER]: new ApiError(409, { detail: { code: "earlier_assessment", message: "Finish the assessment you began." } }, "Finish the assessment you began.") });
    render(<AssessmentPage />);
    const conversation = await screen.findByTestId("assessment-conversation");
    expect(screen.getByTestId("proctoring-shell").contains(conversation)).toBe(true);
    expect(screen.queryByTestId("paper-player")).toBeNull();
  });

  it.each([
    ["preparing", "paper-preparing"],
    ["waiting_projects", "paper-waiting_projects"],
    ["finished", "paper-finished"],
  ])("asks for no camera while the paper is %s", async (state, testId) => {
    answers({ [PAPER]: paper(state, { submit_reason: state === "finished" ? "candidate" : null }) });
    render(<AssessmentPage />);
    await screen.findByTestId(testId);
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
  });

  describe("a project that could not be read", () => {
    const failed = { id: "p1", name: "Queue consumer", status: "failed_extraction", status_detail: "The repository did not answer.", can_retry: true };
    const open = async (over = {}) => {
      answers({
        [PAPER]: paper("waiting_projects", { message: "Settle the project first." }),
        "/portal/me/projects": { projects: [{ ...failed, ...over }, { ...failed, id: "p2", name: "Read one", status: "processed" }] },
      });
      render(<AssessmentPage />);
      await screen.findByRole("heading", { name: "A project needs your attention" });
    };

    it("says why, and sends Retry for that project", async () => {
      await open();
      expect(screen.getByText("Settle the project first.")).toBeTruthy();
      expect(screen.getByText("The repository did not answer.")).toBeTruthy();
      expect(screen.queryByText("Read one")).toBeNull();
      // Nothing carries on by itself until the candidate decides.
      expect(screen.queryByText("This page carries on by itself")).toBeNull();
      answers({ [PAPER]: paper("waiting_projects"), "/portal/me/projects": { projects: [{ ...failed, status: "processing" }] } });
      fireEvent.click(screen.getByRole("button", { name: "Retry Queue consumer" }));
      await screen.findByRole("heading", { name: "Reading your projects" });
      expect(screen.queryByText("Settle the project first.")).toBeNull();
      expect(apiPost.mock.calls.map(([path]) => path)).toContain("/portal/me/projects/p1/reprocess");
    });

    it("removes it after a confirmation, also when it cannot be read again", async () => {
      await open({ can_retry: false });
      expect(screen.queryByRole("button", { name: /^Retry/ })).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: "Remove Queue consumer" }));
      expect(apiDelete).not.toHaveBeenCalled();
      fireEvent.click(await screen.findByRole("button", { name: "Remove" }));
      await waitFor(() => expect(apiDelete).toHaveBeenCalledWith("/portal/me/projects/p1"));
    });

    it("keeps a way out when the projects do not load", async () => {
      answers({ [PAPER]: paper("waiting_projects"), "/portal/me/projects": new ApiError(500, null, "Down") });
      render(<AssessmentPage />);
      await screen.findByText(/Your projects could not be loaded/);
      expect(screen.getByRole("link", { name: "Open My Profile" }).getAttribute("href")).toBe("/portal/profile#projects");
    });
  });

  it("offers Try again when the paper could not be made", async () => {
    answers({ [PAPER]: paper("failed", { message: "We could not prepare your questions." }) });
    apiPost.mockResolvedValue(paper("preparing"));
    render(<AssessmentPage />);
    await screen.findByText("We could not prepare your questions.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByTestId("paper-preparing");
    expect(apiPost.mock.calls[0][0]).toBe(`${PAPER}/start`);
  });

  it("asks for consent, never for a mode, before anything is monitored", async () => {
    answers({ [CONSENT]: consentState(false) });
    render(<AssessmentPage />);
    await screen.findByText("Consent text from the server.");
    // One tick is the whole consent, and it is the only thing read so far.
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    expect(apiGet.mock.calls.map(([path]) => path)).toEqual([CONSENT]);
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
  });

  it("asks the due Join and Stay questions before the paper, after consent", async () => {
    answers({ [JOIN_STAY]: { intro: "Intro line.", questions: [], answers: {}, finished: false, due: true } });
    apiPost.mockResolvedValue({});
    render(<AssessmentPage />);
    await screen.findByText("Intro line.");
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Finish and continue" }));
    await screen.findByTestId("proctoring-shell");
  });

  it("does not block the assessment when the questions cannot be loaded", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    answers({ [JOIN_STAY]: new Error("down") });
    render(<AssessmentPage />);
    await screen.findByTestId("proctoring-shell");
    expect(warn).toHaveBeenCalled();
    warn.mockRestore();
  });

  async function agree() {
    apiPost.mockResolvedValue(consentState(true));
    render(<AssessmentPage />);
    await screen.findByText("Consent text from the server.");
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
  }

  it("offers the project choice once after the consent, before the paper is asked for", async () => {
    answers({ [CONSENT]: consentState(false), [PROJECTS]: { projects: [] } });
    await agree();
    await screen.findByRole("heading", { name: "Strengthen Your Application with Project Details" });
    expect(apiPost).toHaveBeenCalledWith(CONSENT, { agreed: true });
    // Reading the paper starts writing its questions, so it must not happen yet.
    expect(apiGet.mock.calls.map(([path]) => path)).not.toContain(PAPER);
    expect(screen.getByRole("link", { name: "Add Projects" }).getAttribute("href")).toBe("/portal/profile#projects");
    expect(screen.getByText(/Download it as a ZIP file/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Continue Without Projects" }));
    await screen.findByTestId("proctoring-shell");
    cleanup();
    answers({ [PROJECTS]: { projects: [] } });
    render(<AssessmentPage />);
    await screen.findByTestId("proctoring-shell");
    expect(screen.queryByText("Continue Without Projects")).toBeNull();
  });

  it("does not ask a candidate who has a project", async () => {
    answers({ [CONSENT]: consentState(false), [PROJECTS]: { projects: [{}] } });
    await agree();
    await screen.findByTestId("proctoring-shell");
  });
});
