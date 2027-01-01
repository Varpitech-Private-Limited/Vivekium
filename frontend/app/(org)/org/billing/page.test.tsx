// @vitest-environment jsdom
//
// The billing page a company reaches from Buy Now: `?plan=` puts that plan
// first, a confirmed payment opens the company page, and nothing but the
// server's own plans and refusals decides what can be bought.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const nav = vi.hoisted(() => ({ replace: vi.fn(), params: new URLSearchParams() }));
const router = vi.hoisted(() => ({ replace: (path: string) => nav.replace(path) }));
vi.mock("next/navigation", () => ({ useRouter: () => router, useSearchParams: () => nav.params }));
const held = vi.hoisted(() => ({ capabilities: ["view_billing", "manage_billing"] }));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: (capability: string) => held.capabilities.includes(capability) }),
}));
vi.mock("@/lib/auth-context", () => ({ useAuth: () => ({ user: null }) }));
const toaster = vi.hoisted(() => ({ toast: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toaster }));
const checkout = vi.hoisted(() => ({ openOrderCheckout: vi.fn() }));
vi.mock("@/lib/razorpay", () => checkout);
vi.mock("@/components/app-shell", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
vi.mock("@/components/billing/billing-details-form", () => ({ BillingDetailsForm: () => null }));
vi.mock("@/components/billing/credit-statement", () => ({ CreditStatement: () => null }));

import { ApiError } from "@/lib/api";
import BillingPage from "./page";

const OVERVIEW = {
  credits: {
    balance_subunits: 600, balance_credits: "10", available_credits: "10", reserved_credits: "0", subunits_per_credit: 60,
    usage_this_month_subunits: {}, rollover_credits: "0", granted_subunits: 0, consumed_subunits: 0,
    unlimited: false, in_deficit: false, deficit_message: null, warning_level: 0, alert_message: null,
  },
  razorpay_key_id: null, recent_ledger: [], transactions: [],
};
const plan = (id: string, name: string, more = {}) => ({
  id, name, credits: 48, price_inr: 24000, gst_inr: 4320, total_inr: 28320,
  one_time: false, popular: false, validity_months: 3, available: true, ...more,
});
let trialUsed = false;
const PAYMENT = {
  id: "t1", razorpay_payment_id: "pay_1", amount_inr: 28320, status: "success",
  transaction_type: "credit_pack", created_at: "2026-12-01T10:00:00+00:00",
};
const plans = () => [
  plan("trial", "Trial", { one_time: true, available: !trialUsed }), plan("starter", "Starter"), plan("growth", "Growth"),
];

const PROOF = { razorpay_order_id: "order_1", razorpay_payment_id: "pay_1", razorpay_signature: "sig" };
const buttons = () => screen.getAllByRole("button", { name: /^(Buy |Already bought)/ }).map((button) => button.textContent);

beforeEach(() => {
  http.apiGet.mockImplementation(async (path: string) => {
    if (path === "/billing/overview") return OVERVIEW;
    if (path === "/billing/plans") return { plans: plans(), gst_rate_percent: 18 };
    if (path === "/billing/monthly/current") return { plan_slug: null, pending_plan_slug: null, status: null, current_end: null };
    return [];
  });
  http.apiPost.mockImplementation(async (path: string) => {
    if (path === "/billing/purchase") return { razorpay_order_id: "order_1", razorpay_key_id: "rzp_test", total_inr: 28320, credits: 48 };
    if (path === "/billing/purchase/verify") return OVERVIEW;
    throw new Error(`unexpected POST ${path}`);
  });
  checkout.openOrderCheckout.mockImplementation(async (options) => {
    options.onSuccess(PROOF);
    return true;
  });
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  nav.params = new URLSearchParams();
  held.capabilities = ["view_billing", "manage_billing"];
  trialUsed = false;
});

describe("what assistive tech reads", () => {
  it("has a payments table the keyboard can scroll, and no term outside a list", async () => {
    http.apiGet.mockImplementation(async (path: string) =>
      path === "/billing/overview" ? { ...OVERVIEW, transactions: [PAYMENT] } : path === "/billing/plans" ? { plans: plans(), gst_rate_percent: 18 } : [],
    );
    const { container } = render(<BillingPage />);
    expect((await screen.findByRole("region", { name: "Payments" })).tabIndex).toBe(0);
    const terms = [...container.querySelectorAll("dt")];
    expect(terms.length).toBeGreaterThan(5);
    expect(terms.filter((term) => !term.closest("dl"))).toEqual([]);
  });
});

describe("the payment page after Buy Now", () => {
  it("puts the chosen plan first and buys nothing until the button is pressed", async () => {
    nav.params = new URLSearchParams("plan=growth");
    render(<BillingPage />);
    expect(await screen.findByRole("heading", { name: "Pay for the Growth plan" })).toBeTruthy();
    expect(buttons()).toEqual(["Buy Growth", "Buy Trial", "Buy Starter"]);
    expect(http.apiPost).not.toHaveBeenCalled();
  });

  it("opens the company page once the server has confirmed the payment", async () => {
    nav.params = new URLSearchParams("plan=growth");
    render(<BillingPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Buy Growth" }));
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/org"));
    expect(http.apiPost.mock.calls).toEqual([
      ["/billing/purchase", { plan_id: "growth" }],
      ["/billing/purchase/verify", PROOF],
    ]);
    expect(toaster.toast).toHaveBeenCalledWith(expect.objectContaining({ title: "Credits added" }));
  });

  it("stays here when the payment could not be confirmed, or was closed", async () => {
    nav.params = new URLSearchParams("plan=growth");
    http.apiPost.mockImplementation(async (path: string) => {
      if (path === "/billing/purchase") return { razorpay_order_id: "order_1", razorpay_key_id: "rzp_test", total_inr: 28320, credits: 48 };
      throw new ApiError(400, { detail: "Payment could not be verified" });
    });
    render(<BillingPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Buy Growth" }));
    await waitFor(() =>
      expect(toaster.toast).toHaveBeenCalledWith(expect.objectContaining({ title: "We could not confirm that payment" })),
    );
    checkout.openOrderCheckout.mockImplementation(async (options) => {
      options.onDismiss();
      return true;
    });
    fireEvent.click(await screen.findByRole("button", { name: "Buy Growth" }));
    await waitFor(() => expect(checkout.openOrderCheckout).toHaveBeenCalledTimes(2));
    expect(nav.replace).not.toHaveBeenCalled();
  });

  it("tells a company that has used its Trial so, with the other plans to buy", async () => {
    trialUsed = true;
    nav.params = new URLSearchParams("plan=trial");
    render(<BillingPage />);
    expect(
      await screen.findByText(
        "Your company has already used its Trial. It is available once for each company. Please choose another plan.",
      ),
    ).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Buy plans" })).toBeTruthy();
    expect(buttons()).toEqual(["Buy Starter", "Buy Growth"]);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows the plan to somebody who may not buy, and says who can", async () => {
    held.capabilities = ["view_billing"];
    nav.params = new URLSearchParams("plan=growth");
    render(<BillingPage />);
    expect(((await screen.findByRole("button", { name: "Buy Growth" })) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText("Ask your Company Admin to buy a plan.")).toBeTruthy();
  });

  it("is the ordinary page for a plan nobody sells, and stays on it after a payment", async () => {
    nav.params = new URLSearchParams("plan=platinum");
    render(<BillingPage />);
    expect(await screen.findByRole("heading", { name: "Buy plans" })).toBeTruthy();
    expect(buttons()).toEqual(["Buy Trial", "Buy Starter", "Buy Growth"]);
    expect(screen.queryByText("Other plans")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Buy Starter" }));
    await waitFor(() => expect(toaster.toast).toHaveBeenCalledWith(expect.objectContaining({ title: "Credits added" })));
    expect(nav.replace).not.toHaveBeenCalled();
  });
});
