// @vitest-environment jsdom
//
// The sign-in and sign-up forms are in the HTML the server sends, so a person
// reads and fills them in before the scripts have run. Pinned: what is sent
// matches the address, React takes it over without a mismatch, what was typed
// stays, and a submit that comes too early puts nothing in the address.

import type { ReactElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const sdk = vi.hoisted(() => ({ signIn: vi.fn(), create: vi.fn() }));
vi.mock("firebase/auth", () => ({
  signInWithEmailAndPassword: sdk.signIn,
  createUserWithEmailAndPassword: sdk.create,
  signInWithPopup: vi.fn(),
  updateProfile: vi.fn(),
  getAdditionalUserInfo: () => null,
}));
vi.mock("@/lib/firebase", () => ({ firebaseAuth: {}, createCandidateGoogleProvider: () => ({}) }));
const address = vi.hoisted(() => ({ params: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => address.params,
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ user: null, setSession: vi.fn() }),
  homePathForRole: () => "/portal",
}));

import CompanyLoginPage, { dynamic as companyLogin } from "@/app/(auth)/company/login/page";
import LoginPage, { dynamic as login } from "@/app/(auth)/login/page";
import RegisterPage, { dynamic as register } from "@/app/(auth)/register/page";
import StaffLoginPage, { dynamic as staffLogin } from "@/app/(auth)/staff/login/page";

const PAGES: [string, () => ReactElement, string, string][] = [
  ["/login", LoginPage, "Login to Vivekium", "Sign in"],
  ["/company/login", CompanyLoginPage, "Login to Vivekium", "Sign in"],
  ["/staff/login", StaffLoginPage, "Sign in", "Sign in"],
  ["/register", RegisterPage, "Create your account", "Create account"],
];
const INVITE = "/assessments/invite/signed.token-1";

/** The server's HTML in the page, with no React on it yet. */
function serve(Page: () => ReactElement): HTMLElement {
  const container = document.createElement("div");
  container.innerHTML = renderToString(<Page />);
  document.body.append(container);
  return container;
}
const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;

let complaints: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  address.params = new URLSearchParams();
  complaints = vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal("fetch", vi.fn(async () => new Response()));
  http.apiGet.mockResolvedValue({ state: "needs_auth", invited_email: "asha@example.com" });
});
afterEach(() => {
  cleanup();
  document.body.replaceChildren();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("is rendered for each request, so the address is known", () => {
  expect([login, companyLogin, register, staffLogin]).toEqual(Array(4).fill("force-dynamic"));
});

describe.each(PAGES)("the first HTML of %s", (_path, Page, title, action) => {
  it("holds the form, and React takes it over with what was typed", async () => {
    const container = serve(Page);
    expect(screen.getByRole("heading", { level: 1, name: title })).toBeTruthy();
    expect(screen.getByRole("button", { name: action })).toBeTruthy();
    // Typed before the scripts ran: React has not seen these.
    const typed: Record<string, string> = { "Email address": "asha@example.com", Password: "Secret123" };
    if (title === "Create your account") Object.assign(typed, { "Full name": "Asha Rao", "Mobile number": "98765 43210" });
    for (const [label, value] of Object.entries(typed)) field(label).value = value;

    render(<Page />, { container, hydrate: true });
    // A render after the takeover is what would wipe a controlled field.
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    for (const [label, value] of Object.entries(typed)) expect(field(label).value).toBe(value);
    expect(complaints.mock.calls).toEqual([]);
    expect((screen.getByRole("button", { name: action }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("sends nothing by itself: no reload, no field in the address", () => {
    const container = serve(Page);
    const forms = [...container.querySelectorAll("form")];
    expect(forms).toHaveLength(1);
    // A form that is in no dialog and has this method does nothing natively.
    expect(forms[0].getAttribute("method")).toBe("dialog");
    expect(forms[0].closest("dialog")).toBeNull();
    expect(container.querySelectorAll("input[name]")).toHaveLength(0);
  });
});

describe("what the address decides is already in the first HTML", () => {
  it("?portal=org is the company's sign-in", () => {
    address.params = new URLSearchParams("portal=org");
    serve(LoginPage);
    expect(screen.queryByRole("button", { name: /google/i })).toBeNull();
    expect(screen.getByRole("link", { name: "Register your company" })).toBeTruthy();
  });

  it("the destination is on the links out of the page", () => {
    address.params = new URLSearchParams({ next: INVITE });
    serve(LoginPage);
    const href = screen.getByRole("link", { name: "Create your account" }).getAttribute("href");
    expect(new URLSearchParams(href?.split("?")[1]).get("next")).toBe(INVITE);
  });

  it("an invitation's address is locked from the start and then filled in", async () => {
    address.params = new URLSearchParams({ next: INVITE });
    const container = serve(RegisterPage);
    expect(field("Email address").disabled).toBe(true);
    render(<RegisterPage />, { container, hydrate: true });
    await waitFor(() => expect(field("Email address").value).toBe("asha@example.com"));
    expect(field("Email address").readOnly).toBe(true);
    expect(complaints.mock.calls).toEqual([]);
  });
});
