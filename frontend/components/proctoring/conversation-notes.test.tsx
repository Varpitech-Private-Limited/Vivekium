// @vitest-environment jsdom
//
// Every notes screen a candidate or the hiring team reads says "Conversation
// notes" and never a verdict, a warning, a camera, or the old names (owner,
// 2026-12-28: name it Conversation notes; build document section 8's words).

import * as React from "react";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { fetchConversationNotes } = vi.hoisted(() => ({ fetchConversationNotes: vi.fn() }));
vi.mock("@/lib/proctoring/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/proctoring/api")>("@/lib/proctoring/api")),
  fetchConversationNotes,
}));

import { ApiError } from "@/lib/api";

import { ConsentScreen } from "./consent-screen";
import { ConversationNotesSheet, NOTES_NOT_READY, NOTES_TITLE } from "./conversation-notes-sheet";
import { LeftInterviewScreen } from "./left-interview-screen";
import { MonitoringIndicator } from "./monitoring-indicator";

const BANNED = /integrity|proctor|warning|warned|camera|suspicious|cheat|failed|violation|score|reject|hire|proceed/i;

const NOTES = {
  candidate: "Priya Raman",
  assessment: "Tatva Assessment for Platform Engineer",
  date_line: "28 December 2026, 15:30 to 16:12",
  outcome: "Conversation completed.",
  summary: "Left the conversation screen twice, for forty-seven seconds in total.",
  findings: {
    screen_browser: ["Left the conversation screen twice, for forty-seven seconds in total."],
    audio: ["Another voice was heard once."],
    answer_patterns: ["Nothing was noted."],
  },
  activity_log: [{ time: "15:32", what_happened: "Left the conversation window", how_long: "eight seconds", what_the_system_did: "Noted" }],
  closing: "Identity: to be checked by the employer at the first meeting. These notes are facts only. They never change a grade and never end the conversation.",
  monitoring_was_incomplete: false,
  generated_at: "2026-12-28T10:45:00Z",
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const visible = () => document.body.textContent ?? "";

describe("the notes the hiring team opens", () => {
  it("is titled Conversation notes and shows the facts in the server's words", async () => {
    fetchConversationNotes.mockResolvedValue(NOTES);
    render(<ConversationNotesSheet linkId="l-1" name="Priya Raman" open onOpenChange={() => undefined} />);
    expect(await screen.findByText("Another voice was heard once.")).toBeTruthy();
    expect(screen.getByText(NOTES_TITLE).textContent).toBe("Conversation notes");
    expect(fetchConversationNotes).toHaveBeenCalledWith("l-1");
    expect(visible()).toContain("Identity: to be checked by the employer at the first meeting.");
    expect(visible()).not.toMatch(BANNED);
  });

  it("says the notes are not ready rather than showing nothing", async () => {
    fetchConversationNotes.mockRejectedValue(new ApiError(404, null, "not ready"));
    render(<ConversationNotesSheet linkId="l-1" name="Priya Raman" open onOpenChange={() => undefined} />);
    expect(await screen.findByText(NOTES_NOT_READY)).toBeTruthy();
    expect(visible()).not.toMatch(BANNED);
  });
});

describe("the candidate's screens", () => {
  it("never say integrity, proctoring, warning or camera", () => {
    render(
      <>
        <ConsentScreen
          rules={["We note if you leave the screen, paste text, or if another voice is heard.", "Please answer on one device."]}
          error={null}
          onAgree={() => undefined}
          onRetry={() => undefined}
        />
        <MonitoringIndicator />
        <LeftInterviewScreen open onReturn={() => undefined} />
      </>
    );
    expect(visible()).toContain("Conversation notes on");
    expect(visible()).toContain("Please answer on one device.");
    expect(visible()).not.toMatch(BANNED);
  });
});
