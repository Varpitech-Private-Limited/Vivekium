// @vitest-environment jsdom
//
// The one consent screen: a single tick on the server's sentence, with the
// Terms of Service and the Privacy Policy opening over the page (owner, 2026-12-21). No
// per-item list, no optional download tick, no mode. Declining records
// nothing: it is a way back to the applications.

import * as React from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  AssessmentConsentScreen,
  CONSENT_ACTION,
  CONSENT_COVERS,
  CONSENT_DECLINE,
  CONSENT_NEXT,
  CONSENT_TITLE,
} from "./assessment-consent-screen";
import type { AssessmentConsentTerms } from "@/lib/types";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

const AGREEMENT = "I agree to Vivekium's Terms of Service and Privacy Policy.";

function terms(overrides: Partial<AssessmentConsentTerms> = {}): AssessmentConsentTerms {
  return {
    text: AGREEMENT,
    statements: ["The session is recorded.", "Downloads are for this job only."],
    consent_version: "2026-12-21.2",
    privacy_policy_version: "v1",
    terms_version: "v1",
    ...overrides,
  };
}

function mount(props: Partial<React.ComponentProps<typeof AssessmentConsentScreen>> = {}) {
  render(<AssessmentConsentScreen terms={terms()} busy={false} error={null} onAccept={vi.fn()} {...props} />);
}

const acceptButton = () => screen.getByRole("button", { name: CONSENT_ACTION }) as HTMLButtonElement;

afterEach(cleanup);

describe("assessment consent screen", () => {
  it("is one checkbox on the server's sentence, with both documents a click away", () => {
    mount();
    expect(screen.getByText(CONSENT_TITLE)).toBeTruthy();
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    expect(screen.getByRole("checkbox").closest("label")?.textContent).toBe(AGREEMENT);
    // Everything the same tick covers is on the screen before the button, and read with the box.
    const covers = document.getElementById(screen.getByRole("checkbox").getAttribute("aria-describedby")!)!;
    expect(covers.textContent).toContain(CONSENT_COVERS);
    expect([...covers.querySelectorAll("li")].map((li) => li.textContent)).toEqual(terms().statements);
    expect(covers.closest("article")!.className).toContain("min-[600px]:max-h-none");
    expect(screen.getByText(CONSENT_NEXT)).toBeTruthy();
    expect(screen.queryByText(/optional/i)).toBeNull();
  });

  it.each(["Terms of Service", "Privacy Policy"])("opens the %s without touching the tick", (name) => {
    mount();
    fireEvent.click(screen.getByRole("button", { name }));
    expect(screen.getByRole("dialog", { name })).toBeTruthy();
    expect((screen.getByRole("checkbox", { hidden: true }) as HTMLInputElement).checked).toBe(false);
  });

  it("waits for the tick, and un-ticking withdraws it again", () => {
    const onAccept = vi.fn();
    mount({ onAccept });
    expect(acceptButton().disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox"));
    expect(acceptButton().disabled).toBe(false);
    fireEvent.click(screen.getByRole("checkbox"));
    expect(acceptButton().disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(acceptButton());
    expect(onAccept).toHaveBeenCalledTimes(1);
  });

  it("declines by going back to the applications, recording nothing", () => {
    const onAccept = vi.fn();
    mount({ onAccept });
    const decline = screen.getByRole("link", { name: CONSENT_DECLINE });
    expect(decline.getAttribute("href")).toBe("/portal/applications");
    fireEvent.click(decline);
    expect(onAccept).not.toHaveBeenCalled();
  });
});
