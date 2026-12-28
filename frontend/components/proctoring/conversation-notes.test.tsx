// @vitest-environment jsdom
//
// Every notes screen a candidate reads says "Conversation
// notes" and never a verdict, a warning, a camera, or the old names (owner,
// 2026-12-28: name it Conversation notes; build document section 8's words).

import * as React from "react";
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ConsentScreen } from "./consent-screen";
import { LeftInterviewScreen } from "./left-interview-screen";
import { MonitoringIndicator } from "./monitoring-indicator";

const BANNED = /integrity|proctor|warning|warned|camera|suspicious|cheat|failed|violation|score|reject|hire|proceed/i;

afterEach(() => {
  cleanup();
});

const visible = () => document.body.textContent ?? "";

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
