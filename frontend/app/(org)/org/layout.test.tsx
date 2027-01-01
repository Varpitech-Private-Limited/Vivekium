// @vitest-environment jsdom
//
// The low balance alert above every company page, and the Billing page under
// it: one read of the balance between them, and a purchase clears the alert.

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const nav = vi.hoisted(() => ({ path: "/org/jobs" }));
vi.mock("next/navigation", () => ({
  usePathname: () => nav.path,
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
const permissions = vi.hoisted(() => ({ can: () => true, loading: false, capabilities: [] }));
vi.mock("@/lib/use-permissions", () => ({ usePermissions: () => permissions }));
const account = vi.hoisted(() => ({ user: null }));
vi.mock("@/lib/auth-context", () => ({ useAuth: () => account }));
const toaster = vi.hoisted(() => ({ toast: vi.fn() }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toaster }));
vi.mock("@/components/app-shell", () => ({
  AppShell: ({ children }: { children: ReactNode }) => <>{children}</>,
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("@/components/billing/billing-details-form", () => ({ BillingDetailsForm: () => null }));
vi.mock("@/components/billing/credit-statement", () => ({ CreditStatement: () => null }));

import OrgLayout from "./layout";
import BillingPage from "./billing/page";

const overview = (reports: number) => ({
  credits: {
    balance_subunits: reports * 60, balance_credits: String(reports), subunits_per_credit: 60,
    usage_this_month_subunits: {}, rollover_credits: "0", granted_subunits: 0, consumed_subunits: 0,
    unlimited: false, in_deficit: false, deficit_message: null,
    exhausted: reports === 0, low_balance: reports <= 20, warning_level: reports === 0 ? 2 : 0,
    alert_message: reports === 0 ? "You have no reports left." : null,
  },
  razorpay_key_id: null, recent_ledger: [], transactions: [],
});
const PLAN = {
  id: "starter", name: "Starter", credits: 48, price_inr: 24000, gst_inr: 4320, total_inr: 28320,
  one_time: false, popular: false, validity_months: 3, available: true,
};

let balance: number;
const overviewReads = () => http.apiGet.mock.calls.filter(([path]) => path === "/billing/overview").length;

beforeEach(() => {
  balance = 0;
  nav.path = "/org/jobs";
  window.sessionStorage.clear();
  http.apiGet.mockImplementation(async (path: string) => {
    if (path === "/billing/overview") return overview(balance);
    if (path === "/billing/plans") return { plans: [PLAN], gst_rate_percent: 18 };
    if (path === "/billing/monthly/current") return { plan_slug: null, pending_plan_slug: null, status: null, current_end: null };
    return [];
  });
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("the low balance alert", () => {
  it("reads the balance for itself on every other page", async () => {
    render(<OrgLayout><p>Jobs</p></OrgLayout>);
    expect(await screen.findByText("Credits used up")).toBeTruthy();
    expect(overviewReads()).toBe(1);
  });

  it("shares the Billing page's read, and clears when that page's purchase lands", async () => {
    nav.path = "/org/billing";
    const view = render(<OrgLayout><BillingPage /></OrgLayout>);
    expect(await screen.findByText("Credits used up")).toBeTruthy();
    expect(overviewReads()).toBe(1);
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge" }));

    http.apiPost.mockImplementation(async () => {
      balance = 48;
      return { settled: true, credits: 48 };
    });
    fireEvent.click(await screen.findByRole("button", { name: "Buy Starter" }));
    await waitFor(() => expect(screen.queryByText("You have no reports left.")).toBeNull());
    expect(screen.queryByText("Credits used up")).toBeNull();

    // Moving on asks nothing: the answer is already here.
    const reads = overviewReads();
    nav.path = "/org/jobs";
    view.rerender(<OrgLayout><p>Jobs</p></OrgLayout>);
    await act(async () => {});
    expect(overviewReads()).toBe(reads);
  });

  it("asks for itself after leaving a Billing page that never got an answer", async () => {
    nav.path = "/org/billing";
    const usual = http.apiGet.getMockImplementation() as (path: string) => Promise<unknown>;
    http.apiGet.mockImplementation(async (path: string) => {
      if (path === "/billing/overview") throw new Error("Service unavailable");
      return usual(path);
    });
    const view = render(<OrgLayout><BillingPage /></OrgLayout>);
    await screen.findByText("Could not load billing");
    http.apiGet.mockImplementation(usual);
    nav.path = "/org/jobs";
    view.rerender(<OrgLayout><p>Jobs</p></OrgLayout>);
    expect(await screen.findByText("Credits used up")).toBeTruthy();
  });
});
