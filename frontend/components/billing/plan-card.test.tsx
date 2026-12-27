// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PlanCard } from "./plan-card";
import type { PlanQuote } from "@/lib/types";

afterEach(cleanup);

const trial: PlanQuote = {
  id: "trial", name: "Trial", credits: 20, price_inr: 9999, gst_inr: 1800, total_inr: 11799,
  one_time: true, popular: false, validity_months: null, validity_days: 30, available: true,
};
const starter: PlanQuote = {
  ...trial, id: "starter", name: "Starter", one_time: false, validity_months: 3, validity_days: null,
};

describe("a plan on the billing page", () => {
  it("calls the Trial a First Time Purchase and says it lasts 30 days", () => {
    render(<PlanCard plan={trial} disabled={false} onBuy={() => {}} />);
    expect(screen.getByText("First Time Purchase")).toBeTruthy();
    expect(screen.getByText("Valid for 30 days, then expire.")).toBeTruthy();
    expect(screen.queryByText(/One-time/i)).toBeNull();
  });

  it("buys an available plan", () => {
    const onBuy = vi.fn();
    render(<PlanCard plan={starter} disabled={false} onBuy={onBuy} />);
    expect(screen.queryByText("First Time Purchase")).toBeNull();
    expect(screen.getByText("Unused credits carry forward for 3 months, then expire.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Buy Starter" }));
    expect(onBuy).toHaveBeenCalledWith(starter);
  });

  it("shows a used Trial as unavailable, with the reason, even to someone who can buy", () => {
    const onBuy = vi.fn();
    render(<PlanCard plan={{ ...trial, available: false }} disabled={false} onBuy={onBuy} />);
    const button = screen.getByRole("button", { name: "Already bought" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    fireEvent.click(button);
    expect(onBuy).not.toHaveBeenCalled();
    expect(screen.getByText("This company has used its First Time Purchase. Choose another plan.")).toBeTruthy();
  });
});
