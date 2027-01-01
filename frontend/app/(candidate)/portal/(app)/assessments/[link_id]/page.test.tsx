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

const { apiGet, apiPost, apiPut, apiDelete } = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
}));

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
 * Stubbed because the real shell runs its rules, system check and fullscreen
 * before it will mount anything, none of which jsdom can do. Its own screens and gates are covered directly in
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

vi.mock("@/components/assessment/assessment-conversation", () => ({
  AssessmentConversation: ({ linkId }: { linkId: string }) => (
    <p data-testid="assessment-conversation">Conversation for {linkId}</p>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiGet, apiPost, apiPut, apiDelete };
});

const CONSENT = "/api/v2/assessments/conversations/links/link-1/consent";
const JOIN_STAY = "/api/v2/assessments/conversations/links/link-1/join-stay";
const READINESS = "/api/v2/assessments/conversations/links/link-1/readiness";
const PROJECTS = "/portal/me/projects";
const KEEP = "/portal/me/retention-periods";

function keep(period: string | null) {
  return {
    question:
      "If you do not become an employee of this company, how long may it keep your V-HINT report, interview answers and background verification?",
    note: "The period starts on the day the job closes.",
    options: [
      { value: "none", label: "Do not keep" },
      { value: "3_months", label: "3 months" },
      { value: "6_months", label: "6 months" },
    ],
    applications: [{ link_id: "link-1", job_title: "Engineer", company_name: "Northwind", period, decided_at: null }],
  };
}

const readiness = (state: string, message: string | null = null) => ({ state, message });

const CHROME =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
const ANDROID =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";

/** What each address answers; an address left out is a mistake in the test. */
function answers(given: Record<string, unknown>) {
  const known: Record<string, unknown> = {
    [CONSENT]: consentState(true),
    [JOIN_STAY]: { intro: "Intro line.", questions: [], answers: {}, finished: true, due: false },
    [READINESS]: readiness("ready"),
    [KEEP]: keep("3_months"),
    ...given,
  };
  apiGet.mockImplementation(async (path: string) => {
    if (!(path in known)) throw new Error(`unexpected GET ${path}`);
    if (known[path] instanceof Error) throw known[path];
    return known[path];
  });
}

const AGREE = "I agree and consent to Vivekium's Terms of Service and Privacy Policy, and to the collection and AI analysis of my answers.";
const VOICE = "I agree that my browser may change my voice into text.";

function consentState(consented: boolean) {
  return {
    consented,
    consent: {
      text: "Consent text from the server.",
      statements: [],
      checkbox_label: AGREE,
      voice_checkbox_label: VOICE,
      voice_version: 3,
      consent_version: "2026-12-21.2",
      privacy_policy_version: "v1",
      terms_version: "v1",
    },
  };
}

const STUB_BRIDGE: ProctoringBridge = {
  status: "active",
  sessionId: "ps-1",
  endedMessage: null,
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
  vi.spyOn(navigator, "userAgent", "get").mockReturnValue(CHROME);
  window.localStorage.clear();
  apiGet.mockReset();
  apiPost.mockReset();
  apiPut.mockReset();
  apiDelete.mockReset();
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("candidate assessment progress", () => {
  it("states the exact answered count and draws no bar", () => {
    render(<AssessmentProgress answered={7} total={45} />);

    expect(screen.getByText("Assessment Progress")).toBeTruthy();
    expect(screen.getByText("7 / 45 Questions Answered")).toBeTruthy();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

});

describe("the assessment page", () => {
  it("mounts the interview INSIDE the proctoring shell, never beside it", async () => {
    // Proctoring is mandatory. A page that rendered the chat outside the
    // shell would be an unmonitored interview, and it would look identical
    // on screen, so containment is what is asserted.
    answers({});
    render(<AssessmentPage />);
    const shell = await screen.findByTestId("proctoring-shell");
    expect(shell.contains(await screen.findByTestId("assessment-conversation"))).toBe(true);
    expect(shell.getAttribute("data-link-id")).toBe("link-1");
  });

  it("goes back into an interview in progress", async () => {
    answers({ [READINESS]: readiness("in_progress") });
    render(<AssessmentPage />);
    expect(await screen.findByTestId("assessment-conversation")).toBeTruthy();
  });

  it.each([
    ["preparing", "interview-preparing", "Your questions are being prepared for this job."],
    ["waiting_projects", "interview-waiting_projects", "Your questions draw on the projects you added, so we read them first."],
    ["waiting_company", "interview-waiting_company", "The company has one more step to finish before your interview can start."],
  ])("waits, in a plain sentence, while the interview is %s, and opens no monitoring", async (state, testId, line) => {
    answers({ [READINESS]: readiness(state), [PROJECTS]: { projects: [] } });
    render(<AssessmentPage />);
    await screen.findByTestId(testId);
    expect(screen.getByText(line)).toBeTruthy();
    expect(screen.getByText("This page carries on by itself")).toBeTruthy();
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
  });

  it("asks again every five seconds while preparing, and opens the interview once ready", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    answers({ [READINESS]: readiness("preparing") });
    render(<AssessmentPage />);
    await screen.findByTestId("interview-preparing");
    answers({ [READINESS]: readiness("ready") });
    await vi.advanceTimersByTimeAsync(5000);
    await screen.findByTestId("assessment-conversation");
    vi.useRealTimers();
  });

  it("says plainly when the interview could not be prepared", async () => {
    answers({ [READINESS]: readiness("failed", "We could not prepare your interview.") });
    render(<AssessmentPage />);
    await screen.findByText("We could not prepare your interview.");
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
  });

  it("shows a finished interview as a card, with no monitoring", async () => {
    answers({ [READINESS]: readiness("finished") });
    render(<AssessmentPage />);
    await screen.findByTestId("interview-finished");
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
  });

  describe("the browser check", () => {
    it("refuses a phone before the terms, in plain words, and gives the link to take along", async () => {
      const writeText = vi.fn(async () => undefined);
      Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
      vi.spyOn(navigator, "userAgent", "get").mockReturnValue(ANDROID);
      answers({ [CONSENT]: consentState(false) });
      render(<AssessmentPage />);
      await screen.findByTestId("unsupported-browser");
      expect(
        screen.getByText(
          "This interview works only in Google Chrome on a desktop or laptop computer, or in Safari on a Mac. Open this link there to continue."
        )
      ).toBeTruthy();
      expect(screen.getByRole("heading", { name: "Take this assessment in Google Chrome" })).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: "Copy link" }));
      await screen.findByText("Link copied");
      expect(writeText).toHaveBeenCalledWith(window.location.href);
      writeText.mockRejectedValueOnce(new DOMException("", "NotAllowedError"));
      vi.spyOn(console, "warn").mockImplementation(() => undefined);
      fireEvent.click(screen.getByRole("button", { name: "Copy link" }));
      await screen.findByText("The link could not be copied. Select it and copy it yourself.");
      expect(screen.getByText(window.location.href)).toBeTruthy();
      expect(apiGet).not.toHaveBeenCalled();
    });

    it("shows the server's sentence when the server refuses the browser", async () => {
      answers({ [CONSENT]: consentState(false) });
      apiPost.mockRejectedValue(
        new ApiError(422, { detail: { code: "unsupported_browser" } }, "Use Google Chrome, or Safari on a Mac.")
      );
      render(<AssessmentPage />);
      await screen.findByText("Consent text from the server.");
      fireEvent.click(screen.getByRole("checkbox", { name: AGREE }));
      fireEvent.click(screen.getByRole("button", { name: "Continue" }));
      await screen.findByTestId("unsupported-browser");
      expect(screen.getByText("Use Google Chrome, or Safari on a Mac.")).toBeTruthy();
    });
  });

  describe("a project that could not be read", () => {
    const failed = { id: "p1", name: "Queue consumer", status: "failed_extraction", status_detail: "The repository did not answer.", can_retry: true };
    const open = async (over = {}) => {
      answers({
        [READINESS]: readiness("waiting_projects", "Settle the project first."),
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
      answers({ [READINESS]: readiness("waiting_projects"), "/portal/me/projects": { projects: [{ ...failed, status: "processing" }] } });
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
      answers({ [READINESS]: readiness("waiting_projects"), "/portal/me/projects": new ApiError(500, null, "Down") });
      render(<AssessmentPage />);
      await screen.findByText(/Your projects could not be loaded/);
      expect(screen.getByRole("link", { name: "Open My Profile" }).getAttribute("href")).toBe("/portal/profile#projects");
    });
  });

  it("asks for consent, never for a mode, before anything is monitored", async () => {
    answers({ [CONSENT]: consentState(false) });
    render(<AssessmentPage />);
    await screen.findByText("Consent text from the server.");
    // Which browser, and what Safari needs, before anything is agreed to.
    expect(screen.getByTestId("browser-panel").textContent).toMatch(/Google Chrome.*Safari.*Siri or Dictation/);
    expect(screen.queryByRole("button", { name: "Copy link" })).toBeNull();
    // One tick is the whole consent, beside the separate voice tick (owner,
    // 2026-12-30), and it is the only thing read so far.
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
    expect(apiGet.mock.calls.map(([path]) => path)).toEqual([CONSENT]);
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
  });

  it("asks the due Join and Stay questions before the interview, after consent", async () => {
    answers({ [JOIN_STAY]: { intro: "Intro line.", questions: [], answers: {}, finished: false, due: true } });
    apiPost.mockResolvedValue({});
    render(<AssessmentPage />);
    await screen.findByText("Intro line.");
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Finish and continue" }));
    await screen.findByTestId("proctoring-shell");
  });

  it("does not block the interview when the questions cannot be loaded", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    answers({ [JOIN_STAY]: new Error("down") });
    render(<AssessmentPage />);
    await screen.findByTestId("proctoring-shell");
    expect(warn).toHaveBeenCalled();
    warn.mockRestore();
  });

  it("asks how long the company may keep the records, nothing chosen, before the interview", async () => {
    answers({ [KEEP]: keep(null) });
    apiPut.mockResolvedValue(keep("none"));
    render(<AssessmentPage />);
    await screen.findByText(/how long may it keep your V-HINT report/);
    expect(screen.getByText("The period starts on the day the job closes.")).toBeTruthy();
    expect(screen.queryByTestId("proctoring-shell")).toBeNull();
    const next = screen.getByRole("button", { name: "Continue" }) as HTMLButtonElement;
    expect(next.disabled).toBe(true);
    fireEvent.click(screen.getByLabelText("Do not keep"));
    fireEvent.click(next);
    await screen.findByTestId("proctoring-shell");
    expect(apiPut).toHaveBeenCalledWith("/portal/me/retention-periods/link-1", { period: "none" });
  });

  it("does not block the interview when the keep question cannot be loaded", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    answers({ [KEEP]: new Error("down") });
    render(<AssessmentPage />);
    await screen.findByTestId("proctoring-shell");
    expect(warn).toHaveBeenCalled();
    warn.mockRestore();
  });

  async function agree() {
    apiPost.mockResolvedValue(consentState(true));
    render(<AssessmentPage />);
    await screen.findByText("Consent text from the server.");
    fireEvent.click(screen.getByRole("checkbox", { name: AGREE }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
  }

  it("loads the words again and asks again when they changed on the server", async () => {
    answers({ [CONSENT]: consentState(false) });
    render(<AssessmentPage />);
    await screen.findByText("Consent text from the server.");
    const changed = consentState(false);
    Object.assign(changed.consent, { text: "The new words.", consent_version: "2027-01-01.1" });
    answers({ [CONSENT]: changed, [PROJECTS]: { projects: [{}] } });
    apiPost.mockRejectedValueOnce(
      new ApiError(409, { detail: { code: "consent_changed" } }, "These terms have changed. Please reload this page.")
    );
    fireEvent.click(screen.getByRole("checkbox", { name: AGREE }));
    fireEvent.click(screen.getByRole("checkbox", { name: VOICE }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByText("The new words.");
    expect(screen.queryByText("Consent text from the server.")).toBeNull();
    expect(screen.getByRole("alert").textContent).toBe(
      "These terms have changed. Please read them again and tick the box."
    );
    for (const box of screen.getAllByRole("checkbox")) expect((box as HTMLInputElement).checked).toBe(false);
    expect((screen.getByRole("button", { name: "Continue" }) as HTMLButtonElement).disabled).toBe(true);

    apiPost.mockResolvedValue(consentState(true));
    fireEvent.click(screen.getByRole("checkbox", { name: AGREE }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await screen.findByTestId("proctoring-shell");
    expect(apiPost).toHaveBeenLastCalledWith(CONSENT, {
      agreed: true, voice_agreed: false, consent_version: "2027-01-01.1", voice_version: 3,
    });
  });

  it("says so when the changed words cannot be loaded", async () => {
    answers({ [CONSENT]: consentState(false) });
    render(<AssessmentPage />);
    await screen.findByText("Consent text from the server.");
    apiPost.mockRejectedValueOnce(new ApiError(409, { detail: { code: "consent_changed" } }));
    apiGet.mockRejectedValueOnce(new ApiError(0, null));
    fireEvent.click(screen.getByRole("checkbox", { name: AGREE }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await screen.findByText("The terms have changed and could not be loaded. Please reload this page.");
  });

  it("offers the project choice once after the consent, before readiness is asked for", async () => {
    answers({ [CONSENT]: consentState(false), [PROJECTS]: { projects: [] } });
    await agree();
    await screen.findByRole("heading", { name: "Strengthen Your Application with Project Details" });
    expect(apiPost).toHaveBeenCalledWith(CONSENT, {
      agreed: true, voice_agreed: false, consent_version: "2026-12-21.2", voice_version: 3,
    });
    expect(apiGet.mock.calls.map(([path]) => path)).not.toContain(READINESS);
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
