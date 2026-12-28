// @vitest-environment jsdom
//
// The credit corner and the job credit hint (final build document, section 11).

import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => api);
const billing = vi.hoisted(() => ({ allowed: true }));
vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => ({ can: () => billing.allowed }) }));

import { CreditChip } from "./credit-chip";
import { JobCreditHint } from "./job-credit-hint";

afterEach(() => {
  cleanup();
  api.apiGet.mockReset();
  billing.allowed = true;
});

describe("credit chip", () => {
  it("reads 84 credits | 62 days left | Buy plans", async () => {
    api.apiGet.mockResolvedValue({
      balance_credits: "84",
      days_left: 62,
      expiries: [{ expires_at: "2027-02-28T00:00:00Z", credits: "84" }],
      reports_waiting_for_credits: 0,
      unlimited: false,
    });
    render(<CreditChip />);
    const chip = await screen.findByTestId("credit-chip");
    expect(chip.textContent).toBe("84 credits|62 days left|Buy plans");
    expect(api.apiGet).toHaveBeenCalledWith("/billing/credit-chip");
    expect(screen.getByRole("link", { name: "Buy plans" }).getAttribute("href")).toBe("/org/billing#billing-plans");
  });

  it("asks nothing of someone who may not read billing", () => {
    billing.allowed = false;
    render(<CreditChip />);
    expect(api.apiGet).not.toHaveBeenCalled();
    expect(screen.queryByTestId("credit-chip")).toBeNull();
  });

  it("shows nothing when the read fails", async () => {
    api.apiGet.mockRejectedValue(new Error("503"));
    render(<CreditChip />);
    await waitFor(() => expect(api.apiGet).toHaveBeenCalled());
    expect(screen.queryByTestId("credit-chip")).toBeNull();
  });
});

describe("job credit hint", () => {
  it("names the credits for one report at the level and the reports the balance allows", async () => {
    api.apiGet.mockResolvedValue({
      level: "Managerial",
      credits_per_report: 2,
      balance_credits: "84",
      reports_allowed: 42,
      unlimited: false,
      levels: [],
    });
    render(<JobCreditHint level="Managerial" />);
    const hint = await screen.findByTestId("job-credit-hint");
    expect(hint.textContent).toContain("One V-HINT report at Managerial level uses 2 credits.");
    expect(hint.textContent).toContain("Your balance of 84 credits allows 42 reports at this level.");
    expect(api.apiGet).toHaveBeenCalledWith("/billing/credit-hint?level=Managerial");
  });

  it("asks nothing before a level is chosen", () => {
    render(<JobCreditHint level="" />);
    expect(api.apiGet).not.toHaveBeenCalled();
  });

  it("asks nothing of someone who may not read billing", () => {
    billing.allowed = false;
    render(<JobCreditHint level="Managerial" />);
    expect(api.apiGet).not.toHaveBeenCalled();
  });
});
