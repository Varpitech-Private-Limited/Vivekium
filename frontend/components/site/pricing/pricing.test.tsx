// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => api);
import { buyNowHref } from "@/lib/billing-plans";

import { PUBLISHED_PLANS } from "./plan-cards";
import { PricingPage } from "./pricing-page";

afterEach(() => { cleanup(); vi.clearAllMocks(); });

/** The brief's plans, word for word (owner brief 2026-12-24, Pricing page). */
const BRIEF = [
  ["Trial", "₹9,999", "for 20 reports", "Valid for 30 days, once for each company", "Start Trial"],
  ["Starter", "₹24,000", "for 48 reports", "Unused reports roll over for three months", "Buy Now"],
  ["Growth", "₹52,800", "for 110 reports", "Unused reports roll over for three months", "Buy Now"],
  ["Scale", "₹1,19,600", "for 260 reports", "Unused reports roll over for three months", "Buy Now"],
  ["Pro", "₹2,42,000", "for 550 reports", "Unused reports roll over for three months", "Buy Now"],
];

const TEXT = [
  "Plans and Pricing",
  "Choose a plan by the number of candidates you expect to assess. Every plan has every feature.",
  "Prices exclude GST.",
  "How reports are used",
  "One report",
  "One candidate’s V-HINT Analysis for one job.",
  "An unfinished assessment uses no report",
  "This includes one that is never opened, is left midway, or ends early because the camera or microphone stopped.",
  "When your reports are used",
  "Renew for another month or move to a larger plan at any time.",
  "No seats and no limits",
  "On jobs, recruiters or candidates.",
];

const cards = () =>
  within(screen.getByRole("list", { name: "Plans" }))
    .getAllByRole("listitem")
    .map((li) => [
      li.querySelector("h3")?.textContent,
      within(li).getByText(/^₹/).textContent,
      within(li).getByText(/^for \d+ reports$/).textContent,
      within(li).getByText(/^(Valid|Unused)/).textContent,
      within(li).getByRole("link").textContent,
    ]);

const plan = (row: (typeof PUBLISHED_PLANS)[number]) => ({
  ...row, gst_inr: 0, total_inr: 0, validity_months: row.one_time ? null : 3, validity_days: row.one_time ? 30 : null,
});

describe("Plans and Pricing", () => {
  it("shows every line of the brief, with the five plans at once and when the API cannot be read", async () => {
    api.apiGet.mockRejectedValueOnce(new Error("offline"));
    render(<PricingPage />);
    expect(cards()).toEqual(BRIEF);
    await act(async () => {});
    expect(cards()).toEqual(BRIEF);
    for (const line of TEXT) expect(screen.getByText(line)).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Plans and Pricing");
    expect(screen.getByRole("link", { name: "Book Demo" }).getAttribute("href")).toBe("/demo");
  });

  it("labels Growth Recommended, and never says Popular", () => {
    api.apiGet.mockRejectedValueOnce(new Error("offline"));
    render(<PricingPage />);
    const recommended = screen.getAllByText("Recommended");
    expect(recommended).toHaveLength(1);
    expect(recommended[0].closest("li")?.querySelector("h3")?.textContent).toBe("Growth");
    expect(document.body.textContent).not.toMatch(/popular/i);
  });

  it("sends each button to registration with its own plan, as before", () => {
    api.apiGet.mockRejectedValueOnce(new Error("offline"));
    render(<PricingPage />);
    expect(screen.getByRole("link", { name: "Start Trial" }).getAttribute("href")).toBe("/company/register?plan=trial");
    expect(screen.getAllByRole("link", { name: "Buy Now" }).map((a) => a.getAttribute("href"))).toEqual(
      ["starter", "growth", "scale", "pro"].map((id) => `/company/register?plan=${id}`),
    );
    expect(PUBLISHED_PLANS.map((p) => buyNowHref(p))).toEqual(
      ["trial", "starter", "growth", "scale", "pro"].map((id) => `/company/register?plan=${id}`),
    );
  });

  it("shows the billing API's prices when it answers, since checkout charges those", async () => {
    const [trial, ...rest] = PUBLISHED_PLANS.map(plan);
    api.apiGet.mockResolvedValueOnce({ plans: [{ ...trial, price_inr: 8888 }, ...rest], gst_rate_percent: 18 });
    render(<PricingPage />);
    await waitFor(() => expect(screen.getByText("₹8,888")).toBeTruthy());
    expect(api.apiGet).toHaveBeenCalledWith("/billing/public/plans");
  });
});
