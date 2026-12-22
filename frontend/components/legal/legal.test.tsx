// @vitest-environment jsdom
//
// The legal card: one text for the public page and the card, opened over the
// page, closed by Escape with focus returned, and no answer where none is due.

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import PrivacyPage from "@/app/(public)/privacy/page";
import TermsPage from "@/app/(public)/terms/page";
import { ConsentScreen, CONSENT_ACTION, CONSENT_RETRY } from "@/components/proctoring/consent-screen";
import { PRIVACY_POLICY, TERMS_OF_SERVICE } from "@/lib/legal/documents";
import { LegalDocumentLink } from "./legal-document-link";

afterEach(cleanup);

const DOCUMENTS = [
  [TERMS_OF_SERVICE, TermsPage],
  [PRIVACY_POLICY, PrivacyPage],
] as const;

function open(name: string) {
  const trigger = screen.getByRole("button", { name });
  trigger.focus();
  fireEvent.click(trigger);
  return { trigger, dialog: screen.getByRole("dialog", { name }) };
}

const sections = (root: ParentNode) => [...root.querySelectorAll("section")].map((s) => s.textContent);

describe("a legal document", () => {
  it.each(DOCUMENTS)("$name reads the same in the card as on its public page", (document, Page) => {
    const { container, unmount } = render(<Page />);
    const published = sections(container);
    const intro = [...container.querySelectorAll("h1, h1 ~ p")].slice(0, 5).map((node) => node.textContent);
    unmount();
    expect(published).toHaveLength(document.sections.length);

    render(<LegalDocumentLink document={document} />);
    const { dialog } = open(document.name);
    expect(sections(dialog)).toEqual(published);
    for (const line of intro.filter((text) => !text!.startsWith("Legal ·"))) {
      expect(within(dialog).getByText(line!)).toBeTruthy();
    }
  });

  it.each(DOCUMENTS)("$name numbers its sections in order and links each one from the contents", (document, Page) => {
    const titles = document.sections.map(([title]) => title);
    expect(titles.map((title) => Number.parseInt(title, 10))).toEqual(titles.map((_, index) => index + 1));

    const { container } = render(<Page />);
    const links = within(screen.getByRole("navigation", { name: "Contents" })).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual(titles);
    for (const link of links) {
      const target = container.querySelector(link.getAttribute("href")!);
      expect(target?.querySelector("h2")?.textContent).toBe(link.textContent);
    }
  });

  it("refers to sections that say what the reference promises", () => {
    const body = (document: typeof TERMS_OF_SERVICE) => JSON.stringify(document.sections);
    expect(body(TERMS_OF_SERVICE).match(/section \d+ of the \w+ \w+/gi)?.map((text) => text.toLowerCase())).toEqual(
      Array(3).fill("section 7 of the privacy policy"),
    );
    expect(PRIVACY_POLICY.sections[6][0]).toBe("7. Retention");
    expect(body(PRIVACY_POLICY)).toContain("Section 12 gives the Grievance Officer's details");
    expect(PRIVACY_POLICY.sections[11][0]).toBe("12. Grievance Officer and contact");
  });

  it("is read only: a close and the full page, no footer and no answer", () => {
    render(<LegalDocumentLink document={PRIVACY_POLICY} />);
    const { dialog } = open("Privacy Policy");
    expect(dialog.querySelector("footer")).toBeNull();
    expect(within(dialog).getAllByRole("button").map((b) => b.textContent)).toEqual(["Close"]);
    expect(within(dialog).getByRole("link", { name: /Open the full page/ }).getAttribute("href")).toBe("/privacy");
    expect(within(dialog).getByRole("region", { name: "Privacy Policy" }).tabIndex).toBe(0);
  });

  it("closes on Escape and on Close, and gives focus back to the link", async () => {
    render(<LegalDocumentLink document={TERMS_OF_SERVICE} />);
    let { trigger, dialog } = open("Terms of Service");
    expect(dialog.contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(dialog, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(trigger));

    ({ trigger, dialog } = open("Terms of Service"));
    fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(document.activeElement).toBe(trigger));
  });

  it("never links out of the demo", () => {
    render(<LegalDocumentLink document={TERMS_OF_SERVICE} fullPage={false} />);
    const { dialog } = open("Terms of Service");
    expect(within(dialog).queryByRole("link", { name: /full page/ })).toBeNull();
  });
});

describe("the monitoring rules in the card", () => {
  const props = { onAgree: vi.fn(), onRetry: vi.fn() };

  it("offers the agreement only with the rules, and never while loading or failed", () => {
    const { container, rerender } = render(<ConsentScreen rules={null} error={null} {...props} />);
    expect(container.querySelector("footer")).toBeNull();
    rerender(<ConsentScreen rules={null} error="Not loaded." {...props} />);
    expect(container.querySelector("footer")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: CONSENT_RETRY }));
    expect(props.onRetry).toHaveBeenCalledTimes(1);
    rerender(<ConsentScreen rules={["Stay in view."]} error={null} {...props} />);
    fireEvent.click(screen.getByRole("button", { name: CONSENT_ACTION }));
    expect(props.onAgree).toHaveBeenCalledTimes(1);
  });
});
