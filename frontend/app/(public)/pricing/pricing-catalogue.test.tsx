// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => api);
import { PricingCatalogue } from "./pricing-catalogue";

afterEach(() => { cleanup(); vi.clearAllMocks(); });

const plan = (id: string, name: string, reports: number, price_inr: number, one_time = false, popular = false) => ({
  id, name, reports, price_inr, gst_inr: 0, total_inr: 0, one_time, popular, validity_months: 3,
});

const catalogue = {
  plans: [
    plan("trial", "Trial", 20, 9999, true),
    plan("starter", "Starter", 48, 24000),
    plan("growth", "Growth", 110, 52800, false, true),
    plan("scale", "Scale", 260, 119600),
    plan("pro", "Pro", 550, 242000),
  ],
  gst_rate_percent: 18,
};

describe("C-11 pricing", () => {
  it("renders the server's plans, and Buy Now carries the plan id", async () => {
    api.apiGet.mockResolvedValueOnce(catalogue);
    render(<PricingCatalogue />);
    await waitFor(() => expect(screen.getByText("Starter")).toBeTruthy());
    expect(api.apiGet).toHaveBeenCalledWith("/billing/public/plans");
    const text = document.body.textContent ?? "";
    for (const p of catalogue.plans) {
      expect(text).toContain(new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(p.price_inr));
      expect(text).toContain(`${new Intl.NumberFormat("en-IN").format(p.reports)} reports`);
    }
    expect(screen.getAllByText(/Unused reports roll over for 3 months/i)).toHaveLength(4);
    expect(text).toContain("V-HINT Analysis and its BGV section");
    expect(text).not.toContain("/ month");
    expect(screen.getByRole("link", { name: /Start Trial/ }).getAttribute("href")).toBe("/company/register?plan=trial");
    expect(screen.getAllByRole("link", { name: /Buy Now/ }).map((a) => a.getAttribute("href"))).toEqual(
      ["starter", "growth", "scale", "pro"].map((id) => `/company/register?plan=${id}`),
    );
  });

  it("shows no price when the catalogue is unavailable", async () => {
    api.apiGet.mockRejectedValueOnce(new Error("offline"));
    render(<PricingCatalogue />);
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
    expect(document.body.textContent).not.toMatch(/₹|Rs\./);
  });
});
