// @vitest-environment jsdom
//
// The start screen (Final Build Document section 5): the server's text in its
// blocks, the checkbox on the server's sentence, the separate voice tick
// (owner, 2026-12-30) never ticked in advance, and no way to withdraw.
// Declining records nothing: it is a way back to the applications.

import * as React from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  AssessmentConsentScreen,
  CONSENT_ACTION,
  CONSENT_DECLINE,
  CONSENT_TITLE,
  blocks,
} from "./assessment-consent-screen";
import type { AssessmentConsentTerms } from "@/lib/types";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a>,
}));

const LABEL = "I agree, and the answers will be my own.";
const VOICE =
  "I agree that, if I speak, my voice will be changed into text and then deleted automatically. The text will be used as my answer for this job.";
const TEXT =
  "Please take your time and answer with real examples: what happened, what you did, why, and the result.\n" +
  "Please keep 90 minutes free. Many conversations can end earlier.\n" +
  "\n" +
  "You may speak or type.\n" +
  "Please answer in your own words, on one device, and stay on this screen. We note if you leave the screen or paste text.";

function terms(overrides: Partial<AssessmentConsentTerms> = {}): AssessmentConsentTerms {
  return {
    text: TEXT,
    statements: [],
    checkbox_label: LABEL,
    voice_checkbox_label: VOICE,
    consent_version: "2026-12-30",
    privacy_policy_version: "2026-12-28",
    terms_version: "2026-12-28.2",
    ...overrides,
  };
}

function mount(props: Partial<React.ComponentProps<typeof AssessmentConsentScreen>> = {}) {
  render(<AssessmentConsentScreen terms={terms()} busy={false} error={null} onAccept={vi.fn()} {...props} />);
}

const checkbox = () => screen.getByRole("checkbox", { name: LABEL }) as HTMLInputElement;
const voiceBox = () => screen.getByRole("checkbox", { name: VOICE }) as HTMLInputElement;
const acceptButton = () => screen.getByRole("button", { name: CONSENT_ACTION }) as HTMLButtonElement;

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("start screen", () => {
  it("splits the server's text into its blocks", () => {
    expect(blocks(TEXT)).toHaveLength(2);
    expect(blocks(TEXT)[1][0]).toBe("You may speak or type.");
  });

  it("shows the server's words and a checkbox on each of the server's sentences", () => {
    mount();
    expect(screen.getByText(CONSENT_TITLE)).toBeTruthy();
    const box = screen.getByTestId("consent-terms");
    expect(box.textContent).toContain("Please keep 90 minutes free.");
    expect(box.textContent).toContain("We note if you leave the screen or paste text.");
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
    expect(screen.getByText(LABEL)).toBeTruthy();
    expect(screen.getByText(VOICE)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/video|camera|60 minutes|another voice/i);
  });

  it("starts only once the box is ticked", () => {
    const onAccept = vi.fn();
    mount({ onAccept });
    expect(acceptButton().disabled).toBe(true);
    fireEvent.click(checkbox());
    expect(acceptButton().disabled).toBe(false);
    fireEvent.click(acceptButton());
    expect(onAccept).toHaveBeenCalledExactlyOnceWith(false);
  });

  it("asks the voice consent unticked, and a candidate who does not tick it still continues", () => {
    const onAccept = vi.fn();
    mount({ onAccept });
    expect(voiceBox().checked).toBe(false);
    fireEvent.click(voiceBox());
    // The voice tick alone never starts the assessment.
    expect(acceptButton().disabled).toBe(true);
    fireEvent.click(checkbox());
    fireEvent.click(acceptButton());
    expect(onAccept).toHaveBeenCalledExactlyOnceWith(true);
  });

  it("declines to the applications, with no way to withdraw", () => {
    mount();
    expect(screen.getByRole("link", { name: CONSENT_DECLINE }).getAttribute("href")).toBe("/portal/applications");
    expect(document.body.textContent).not.toMatch(/withdraw/i);
  });

  it("shows the error the server sent", () => {
    mount({ error: "Please tick the box." });
    expect(screen.getByRole("alert").textContent).toBe("Please tick the box.");
  });
});
