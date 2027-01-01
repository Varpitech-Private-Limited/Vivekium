// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { PRICING_PLANS } from "@/components/site/v/pricing";

import { PlanFinder } from "./plan-finder";

afterEach(cleanup);

const EMPTY = "Please enter the number of hires for at least one level, and then press ENTER.";
const result = () => screen.getByRole("status").textContent;
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const enter = () => fireEvent.click(screen.getByRole("button", { name: "ENTER" }));

describe("the plan finder shows a result only after ENTER", () => {
  it("shows one plan with its button, and clears it when a number changes", () => {
    render(<PlanFinder plans={PRICING_PLANS} trialAvailable />);
    type("Managerial hires", "10");
    expect(result()).not.toContain("Recommended");
    enter();
    expect(result()).toBe(
      "Recommended plan for youGrowth\u20b952,800 \u00b7 110 creditsBuy NowGST is additional, as applicable. The choice is always yours.",
    );
    expect(screen.getByRole("link", { name: "Buy Now" }).getAttribute("href")).toBe("/company/login?plan=growth");
    type("Managerial candidates for each hire", "6");
    expect(result()).not.toContain("Recommended");
  });

  it("the Enter key submits the same form, and above 550 says more can be bought", () => {
    render(<PlanFinder plans={PRICING_PLANS} trialAvailable />);
    type("CXO hires", "10");
    type("CXO candidates for each hire", "15");
    // A browser turns Enter in a field into this submit; jsdom does not.
    fireEvent.submit(screen.getByLabelText("CXO hires").closest("form")!);
    expect(result()).toContain("Pro\u20b92,42,000 \u00b7 550 creditsYou can buy more credits when you need them.");
  });

  it("says so when nothing was entered", () => {
    render(<PlanFinder plans={PRICING_PLANS} trialAvailable />);
    enter();
    expect(result()).toBe(EMPTY);
  });

  it("uses the billing page's own button when given one", () => {
    render(<PlanFinder plans={PRICING_PLANS} trialAvailable renderBuy={(plan) => <button type="button">Pay {plan.id}</button>} />);
    type("Entry Level hires", "1");
    enter();
    expect(screen.getByRole("button", { name: "Pay trial" })).toBeTruthy();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
