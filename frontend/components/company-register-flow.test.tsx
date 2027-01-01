// @vitest-environment jsdom
//
// Register your company (owner spec 2026-09-29, sections 2.2 and 5). Pinned:
// the page resumes at the step the SERVER reports; the details step offers no
// Google and does not ask for a security check; the first
// purchase goes through the onboarding routes (never a billing or
// subscription route) and success is only claimed after the server verifies
// the payment; the password step opens the workspace, and an address that
// already has a sign-in finishes with its existing password.

import { StrictMode } from "react";

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
const firebaseSdk = vi.hoisted(() => ({ signInWithEmailAndPassword: vi.fn() }));
vi.mock("firebase/auth", () => firebaseSdk);
vi.mock("@/lib/firebase", () => ({ firebaseAuth: { name: "test-auth" } }));
const navigation = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: navigation.replace }) }));
const auth = vi.hoisted(() => ({ setSession: vi.fn() }));
vi.mock("@/lib/auth-context", () => ({ useAuth: () => ({ setSession: auth.setSession }) }));
const checkout = vi.hoisted(() => ({ openOrderCheckout: vi.fn() }));
vi.mock("@/lib/razorpay", () => checkout);

import { ApiError } from "@/lib/api";
import { CompanyRegisterFlow } from "./company-register-flow";

const PLANS = { gst_rate_percent: 18, plans: [
  { id: "trial", name: "Trial", credits: 20, price_inr: 9999, gst_inr: 1800, total_inr: 11799,
    one_time: true, popular: false, validity_months: 1 },
  { id: "starter", name: "Starter", credits: 48, price_inr: 24000, gst_inr: 4320, total_inr: 28320,
    one_time: false, popular: false, validity_months: 3 },
] };

let stage: Record<string, unknown> = { stage: "details" };

function serve(overrides: Record<string, (body: unknown) => unknown> = {}) {
  http.apiGet.mockImplementation(async (path: string) => {
    if (path === "/company-onboarding/state") return stage;
    if (path === "/billing/public/plans") return PLANS;
    throw new Error(`unexpected GET ${path}`);
  });
  http.apiPost.mockImplementation(async (path: string, body: unknown) => {
    if (overrides[path]) return overrides[path](body);
    if (path === "/company-onboarding/register") return { message: "sent" };
    if (path === "/company-onboarding/code/verify") {
      return { stage: "choose_pack", email: "founder@circa.com", company_name: "Circa Corp" };
    }
    if (path === "/company-onboarding/purchase") {
      return { razorpay_order_id: "order_1", razorpay_key_id: "rzp_test", total_inr: 28320 };
    }
    if (path === "/company-onboarding/purchase/verify") {
      return { stage: "set_password", email: "founder@circa.com", company_name: "Circa Corp" };
    }
    if (path === "/company-onboarding/activate") {
      return { user: { id: "u1", role: "client" }, capabilities: ["manage_billing"] };
    }
    throw new Error(`unexpected POST ${path}`);
  });
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  window.history.replaceState({}, "", "/");
  stage = { stage: "details" };
});

function posted(): string[] {
  return http.apiPost.mock.calls.map((call) => call[0] as string);
}

describe("register your company", () => {
  it("says the team comes after your first payment, and marks every field required", async () => {
    serve();
    render(<CompanyRegisterFlow />);
    expect(
      await screen.findByText(/can invite your team after your first payment\./)
    ).toBeTruthy();
    expect(screen.queryByText(/first monthly payment/)).toBeNull();
    expect(screen.getByText("Fields marked * are required.")).toBeTruthy();
    for (const name of ["First name", "Last name", "Company email", "Mobile number", "Company name", "Industry"]) {
      const field = screen.getByLabelText(name);
      expect(field.getAttribute("aria-required"), name).toBe("true");
      expect(document.querySelector(`label[for="${field.id}"]`)?.className, name).toContain("after:content-['*']");
    }
  });

  it("sends the details with no security check and offers no Google", async () => {
    serve();
    render(<CompanyRegisterFlow />);
    expect(screen.queryByRole("button", { name: /google/i })).toBeNull();
    expect(screen.queryByLabelText("Security check")).toBeNull();

    fireEvent.change(await screen.findByLabelText("First name"), { target: { value: "Saravan" } });
    fireEvent.change(screen.getByLabelText("Last name"), { target: { value: "Kumar" } });
    fireEvent.change(screen.getByLabelText("Company email"), { target: { value: "founder@circa.com" } });
    fireEvent.change(screen.getByLabelText("Mobile number"), { target: { value: "98765 43210" } });
    fireEvent.change(screen.getByLabelText("Company name"), { target: { value: "Circa Corp" } });
    fireEvent.change(screen.getByLabelText("Industry"), { target: { value: "Technology" } });
    fireEvent.click(screen.getByRole("button", { name: "Send security code" }));

    await screen.findByLabelText("Security code");
    expect(http.apiPost).toHaveBeenCalledWith("/company-onboarding/register", {
      first_name: "Saravan",
      last_name: "Kumar",
      email: "founder@circa.com",
      phone: "98765 43210",
      company_name: "Circa Corp",
      industry: "Technology",
      industry_other: null,
    });
  });

  it("resumes at the step the server reports and verifies the code", async () => {
    stage = { stage: "verify_email", email: "founder@circa.com" };
    serve();
    render(<CompanyRegisterFlow />);
    fireEvent.change(await screen.findByLabelText("Security code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Verify email" }));
    await screen.findByText("Choose your plan");
    expect(http.apiPost).toHaveBeenCalledWith("/company-onboarding/code/verify", {
      email: "founder@circa.com",
      code: "123456",
    });
  });

  it("buys the plan Buy Now carried, through the onboarding routes", async () => {
    window.history.replaceState({}, "", "/company/register?plan=starter");
    stage = { stage: "choose_pack", email: "founder@circa.com", company_name: "Circa Corp" };
    serve();
    const proof = { razorpay_order_id: "order_1", razorpay_payment_id: "pay_1", razorpay_signature: "sig" };
    checkout.openOrderCheckout.mockImplementation(async (options) => {
      options.onSuccess(proof);
      return true;
    });
    render(<CompanyRegisterFlow />);
    const buttons = await screen.findAllByRole("button", { name: /^Buy / });
    expect(buttons[0].textContent).toBe("Buy Starter");
    fireEvent.click(buttons[0]);
    await screen.findByText("Set your password");
    expect(http.apiPost).toHaveBeenCalledWith("/company-onboarding/purchase", { plan_id: "starter" });
    expect(http.apiPost).toHaveBeenCalledWith("/company-onboarding/purchase/verify", proof);
    expect(posted().filter((path) => path.startsWith("/billing"))).toEqual([]);
  });

  it("carries the plan through every step, to sign-in and across a reload", async () => {
    window.history.replaceState({}, "", "/company/register?plan=starter");
    serve();
    const first = render(<CompanyRegisterFlow />);
    await screen.findByLabelText("First name");
    expect(screen.getByRole("link", { name: "Client login" }).getAttribute("href")).toBe("/company/login?plan=starter");
    expect(screen.getByRole("link", { name: "Back to Home" }).getAttribute("href")).toBe("https://vivekium.com/");
    first.unmount();

    stage = { stage: "verify_email", email: "founder@circa.com" };
    render(<CompanyRegisterFlow />);
    fireEvent.change(await screen.findByLabelText("Security code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Verify email" }));
    expect(await screen.findByRole("heading", { name: "Pay for the Starter plan" })).toBeTruthy();
    cleanup();

    stage = { stage: "done" };
    render(<CompanyRegisterFlow />);
    expect((await screen.findByRole("link", { name: "Go to company login" })).getAttribute("href")).toBe(
      "/company/login?plan=starter",
    );
  });

  it("offers every plan when the address names one that is not published", async () => {
    window.history.replaceState({}, "", "/company/register?plan=platinum");
    stage = { stage: "choose_pack", email: "founder@circa.com", company_name: "Circa Corp" };
    serve();
    render(<CompanyRegisterFlow />);
    expect(await screen.findAllByRole("button", { name: /^Buy / })).toHaveLength(2);
    expect(screen.getByRole("heading", { name: "Choose your plan" })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("says a refused Trial in the server's words and keeps the other plans", async () => {
    window.history.replaceState({}, "", "/company/register?plan=trial");
    stage = { stage: "choose_pack", email: "founder@circa.com", company_name: "Circa Corp" };
    serve({
      "/company-onboarding/purchase": () => {
        throw new ApiError(422, {}, "The Trial is available once for each company.");
      },
    });
    render(<CompanyRegisterFlow />);
    fireEvent.click(await screen.findByRole("button", { name: "Buy Trial" }));
    expect((await screen.findByRole("alert")).textContent).toContain("The Trial is available once for each company.");
    expect((screen.getByRole("button", { name: "Buy Starter" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("does not invite a second payment when the verify call fails after Razorpay took the money", async () => {
    stage = { stage: "choose_pack", email: "founder@circa.com", company_name: "Circa Corp" };
    serve({
      "/company-onboarding/purchase/verify": () => {
        throw new Error("gateway timeout");
      },
    });
    checkout.openOrderCheckout.mockImplementation(async (options) => {
      options.onSuccess({ razorpay_order_id: "order_1", razorpay_payment_id: "pay_1", razorpay_signature: "sig" });
      return true;
    });
    render(<CompanyRegisterFlow />);
    fireEvent.click((await screen.findAllByRole("button", { name: /^Buy / }))[0]);
    await screen.findByText(/Do not pay again/);
    expect(screen.queryByText(/Please try again/)).toBeNull();
    for (const button of screen.getAllByRole("button", { name: /^Buy / })) {
      expect((button as HTMLButtonElement).disabled).toBe(true);
    }
    // The server settles it (its webhook); the next state read moves on.
    stage = { stage: "set_password", email: "founder@circa.com", company_name: "Circa Corp" };
    await screen.findByText("Set your password", {}, { timeout: 5000 });
  });

  it("keeps asking for the payment after Strict Mode's second mount, and stops with the page", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      stage = { stage: "choose_pack", email: "founder@circa.com", company_name: "Circa Corp" };
      serve({
        "/company-onboarding/purchase/verify": () => {
          throw new Error("gateway timeout");
        },
      });
      checkout.openOrderCheckout.mockImplementation(async (options) => {
        options.onSuccess({ razorpay_order_id: "order_1", razorpay_payment_id: "pay_1", razorpay_signature: "sig" });
        return true;
      });
      const stateReads = () => http.apiGet.mock.calls.filter(([path]) => path === "/company-onboarding/state").length;
      const view = render(<CompanyRegisterFlow />, { wrapper: StrictMode });
      fireEvent.click((await screen.findAllByRole("button", { name: /^Buy / }))[0]);
      await screen.findByText(/Do not pay again/);
      const before = stateReads();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10_000);
      });
      expect(stateReads()).toBeGreaterThan(before);

      view.unmount();
      const after = stateReads();
      await vi.advanceTimersByTimeAsync(120_000);
      expect(stateReads()).toBe(after);
    } finally {
      vi.useRealTimers();
    }
  });

  it("sets the password and opens the workspace", async () => {
    stage = { stage: "set_password", email: "founder@circa.com" };
    serve();
    render(<CompanyRegisterFlow />);
    fireEvent.change(await screen.findByLabelText("Create a password"), { target: { value: "Circa-Corp-2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Set password and open workspace" }));
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/org"));
    expect(http.apiPost).toHaveBeenCalledWith("/company-onboarding/activate", { password: "Circa-Corp-2026" });
    expect(auth.setSession).toHaveBeenCalled();
  });

  it("finishes with an existing sign-in when the address already has one", async () => {
    stage = { stage: "set_password", email: "founder@circa.com" };
    let activations = 0;
    serve({
      "/company-onboarding/activate": (body) => {
        activations += 1;
        if (activations === 1) {
          throw new ApiError(409, { detail: "This email address already has a ReadyPick sign-in." });
        }
        expect(body).toEqual({ id_token: "id-token" });
        return { user: { id: "u1", role: "client" }, capabilities: [] };
      },
    });
    firebaseSdk.signInWithEmailAndPassword.mockResolvedValue({
      user: { getIdToken: async () => "id-token" },
    });
    render(<CompanyRegisterFlow />);
    fireEvent.change(await screen.findByLabelText("Create a password"), { target: { value: "Circa-Corp-2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Set password and open workspace" }));
    const existing = await screen.findByLabelText("Your existing password");
    fireEvent.change(existing, { target: { value: "Old-Password-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in and open workspace" }));
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/org"));
    expect(firebaseSdk.signInWithEmailAndPassword).toHaveBeenCalledWith(
      { name: "test-auth" }, "founder@circa.com", "Old-Password-1",
    );
  });
});
