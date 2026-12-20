// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => api);
import { InvestmentSection } from "./investment-section";

afterEach(() => { cleanup(); vi.clearAllMocks(); });

const plan = (id: string, name: string, reports: number, price_inr: number, one_time = false, popular = false) => ({
  id, name, reports, price_inr, gst_inr: 0, total_inr: 0, one_time, popular, validity_months: one_time ? null : 3, validity_days: one_time ? 30 : null,
});

const published = {
  plans: [
    plan("trial", "Trial", 20, 9999, true),
    plan("starter", "Starter", 48, 24000),
    plan("growth", "Growth", 110, 52800, false, true),
    plan("scale", "Scale", 260, 119600),
    plan("pro", "Pro", 550, 242000),
  ],
  gst_rate_percent: 18,
};

describe("the landing price list", () => {
  it("shows the billing API's plans and Buy Now carries the plan id", async () => {
    const [trial, ...rest] = published.plans;
    api.apiGet.mockResolvedValueOnce({ ...published, plans: [{ ...trial, price_inr: 8888 }, ...rest] });
    render(<InvestmentSection />);
    await waitFor(() => expect(screen.getByText("₹8,888")).toBeTruthy());
    expect(api.apiGet).toHaveBeenCalledWith("/billing/public/plans");
    const text = document.body.textContent ?? "";
    for (const figure of ["₹1,19,600", "₹24,000", "₹52,800", "₹2,42,000", "550 reports"]) {
      expect(text).toContain(figure);
    }
    expect(screen.getAllByText("Popular")).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Start Trial" }).getAttribute("href")).toBe("/company/register?plan=trial");
    const buy = screen.getAllByRole("link", { name: "Buy Now" }).map((link) => link.getAttribute("href"));
    expect(buy).toEqual(["starter", "growth", "scale", "pro"].map((id) => `/company/register?plan=${id}`));
  });

  it("shows the five plans at once, and keeps them when the API cannot be read", async () => {
    api.apiGet.mockRejectedValueOnce(new Error("offline"));
    render(<InvestmentSection />);
    const plans = () =>
      within(screen.getByRole("list", { name: "Plans" })).getAllByRole("listitem").map((li) => [
        li.querySelector("h3")?.textContent,
        within(li).getByText(/^for \d+ reports$/).textContent,
        within(li).getByText(/^₹/).textContent,
      ]);
    const expected = [
      ["Trial", "for 20 reports", "₹9,999"],
      ["Starter", "for 48 reports", "₹24,000"],
      ["Growth", "for 110 reports", "₹52,800"],
      ["Scale", "for 260 reports", "₹1,19,600"],
      ["Pro", "for 550 reports", "₹2,42,000"],
    ];
    expect(plans()).toEqual(expected);
    await act(async () => {});
    expect(plans()).toEqual(expected);
    expect(screen.queryByRole("alert")).toBeNull();
    const text = document.body.textContent ?? "";
    expect(text).toContain("Prices are per report, excluding GST.");
    expect(text).toContain("Each plan includes a fixed number of reports. Reports you have not used roll over for three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once for each new customer.");
  });
});
