// @vitest-environment jsdom
//
// The terms and consent screen: the full terms in a small scrollable box, one
// checkbox on the server's sentence that unlocks only once the box is read to
// its end (by mouse, keyboard or because it fits), and no way to withdraw.
// Declining records nothing: it is a way back to the applications.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  AssessmentConsentScreen,
  CONSENT_ACTION,
  CONSENT_DECLINE,
  CONSENT_LOCKED,
  CONSENT_NEXT,
  CONSENT_TITLE,
  CONSENT_UNLOCKED,
  TERMS_REGION_LABEL,
} from "./assessment-consent-screen";
import type { AssessmentConsentTerms } from "@/lib/types";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a>,
}));

const LABEL =
  "I agree and consent to Vivekium's Terms of Service and Privacy Policy, and to the collection and AI analysis of my answers.";
const TERMS_TEXT =
  "1. Vivekium AI will interview you in text, under the Terms of Service.\n8. To withdraw consent, contact Vivekium support at the address in the Privacy Policy.";

function terms(overrides: Partial<AssessmentConsentTerms> = {}): AssessmentConsentTerms {
  return {
    text: TERMS_TEXT,
    statements: ["The hiring team for this job may view and download your report and transcript."],
    checkbox_label: LABEL,
    consent_version: "2026-12-25.1",
    privacy_policy_version: "v2",
    terms_version: "v2",
    ...overrides,
  };
}

/** Gives every element a scrollable box of the given size. jsdom lays out
 *  nothing, so the sizes are what the test says they are. */
function layout(scrollHeight: number, clientHeight: number) {
  vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(scrollHeight);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(clientHeight);
}

function mount(props: Partial<React.ComponentProps<typeof AssessmentConsentScreen>> = {}) {
  render(<AssessmentConsentScreen terms={terms()} busy={false} error={null} onAccept={vi.fn()} {...props} />);
}

const checkbox = () => screen.getByRole("checkbox") as HTMLInputElement;
const acceptButton = () => screen.getByRole("button", { name: CONSENT_ACTION }) as HTMLButtonElement;
const region = () => screen.getByRole("region", { name: TERMS_REGION_LABEL });

function scrollTo(top: number) {
  act(() => {
    region().scrollTop = top;
    fireEvent.scroll(region());
  });
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("assessment consent screen", () => {
  it("shows the full terms in a focusable region and the checkbox on the server's sentence", () => {
    layout(800, 200);
    mount();
    expect(screen.getByText(CONSENT_TITLE)).toBeTruthy();
    expect(region().getAttribute("tabindex")).toBe("0");
    expect(region().textContent).toContain("Vivekium AI will interview you in text");
    expect(region().textContent).toContain(terms().statements[0]);
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    expect(checkbox().closest("label")?.textContent).toBe(LABEL);
    expect(screen.getByText(CONSENT_NEXT)).toBeTruthy();
  });

  it("locks the checkbox until the terms are scrolled to the end, and says why", () => {
    layout(800, 200);
    mount();
    expect(checkbox().disabled).toBe(true);
    const why = document.getElementById(checkbox().getAttribute("aria-describedby")!)!;
    expect(why.textContent).toBe(CONSENT_LOCKED);
    scrollTo(300);
    expect(checkbox().disabled).toBe(true);
    scrollTo(600);
    expect(checkbox().disabled).toBe(false);
    const live = screen.getByText(CONSENT_UNLOCKED);
    expect(live.getAttribute("aria-live")).toBe("polite");
  });

  it("unlocks when a keyboard user scrolls the focused region to the end", () => {
    layout(800, 200);
    mount();
    region().focus();
    expect(document.activeElement).toBe(region());
    // The browser scrolls a focused region on End or Page Down and fires scroll.
    fireEvent.keyDown(region(), { key: "End" });
    scrollTo(600);
    expect(checkbox().disabled).toBe(false);
  });

  it("unlocks at once when the terms fit without scrolling", () => {
    layout(150, 200);
    mount();
    expect(checkbox().disabled).toBe(false);
  });

  it("waits for the tick before Continue", () => {
    layout(150, 200);
    const onAccept = vi.fn();
    mount({ onAccept });
    expect(acceptButton().disabled).toBe(true);
    fireEvent.click(checkbox());
    expect(acceptButton().disabled).toBe(false);
    fireEvent.click(acceptButton());
    expect(onAccept).toHaveBeenCalledTimes(1);
  });

  it.each(["Terms of Service", "Privacy Policy"])("opens the %s from the terms without touching the tick", (name) => {
    layout(150, 200);
    mount();
    fireEvent.click(screen.getAllByRole("button", { name })[0]);
    expect(screen.getByRole("dialog", { name })).toBeTruthy();
    expect((screen.getByRole("checkbox", { hidden: true }) as HTMLInputElement).checked).toBe(false);
  });

  it("offers no way to withdraw", () => {
    layout(150, 200);
    mount();
    expect(screen.queryByRole("button", { name: /withdraw/i })).toBeNull();
  });

  it("declines by going back to the applications, recording nothing", () => {
    layout(150, 200);
    const onAccept = vi.fn();
    mount({ onAccept });
    const decline = screen.getByRole("link", { name: CONSENT_DECLINE });
    expect(decline.getAttribute("href")).toBe("/portal/applications");
    fireEvent.click(decline);
    expect(onAccept).not.toHaveBeenCalled();
  });
});
