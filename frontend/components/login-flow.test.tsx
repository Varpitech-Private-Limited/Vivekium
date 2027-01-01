// @vitest-environment jsdom
//
// The sign-in pages. Pinned: the company page offers no Google and names
// `company_login`; the candidate page offers Google and names
// `candidate_login`; the exchange carries the surface and no proof.

import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
const firebaseSdk = vi.hoisted(() => ({
  signInWithEmailAndPassword: vi.fn(),
  signInWithPopup: vi.fn(),
  getAdditionalUserInfo: vi.fn(() => null),
}));
vi.mock("firebase/auth", () => firebaseSdk);
vi.mock("@/lib/firebase", () => ({
  firebaseAuth: { name: "test-auth" },
  createCandidateGoogleProvider: () => ({}),
}));
const navigation = vi.hoisted(() => ({ replace: vi.fn(), params: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: navigation.replace }),
  useSearchParams: () => navigation.params,
}));
const auth = vi.hoisted(() => ({
  setSession: vi.fn(),
  user: null as { role: string } | null,
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ setSession: auth.setSession, user: auth.user }),
  homePathForRole: (role: string) =>
    ({ candidate: "/portal", super_admin: "/admin", bd: "/bd" })[role] ?? "/org",
}));

import { LoginFlow, LoginPageFlow } from "./login-flow";
import { RegisterFlow } from "./register-flow";

const order: string[] = [];

function serve() {
  http.apiPost.mockImplementation(async (path: string) => {
    order.push(path);
    if (path === "/auth/firebase/session") {
      return { user: { id: "u1", role: "recruiter" }, capabilities: [] };
    }
    throw new Error(`unexpected POST ${path}`);
  });
  firebaseSdk.signInWithEmailAndPassword.mockImplementation(async () => {
    order.push("firebase");
    return { user: { getIdToken: async () => "id-token" } };
  });
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  order.length = 0;
  navigation.params = new URLSearchParams();
  window.history.replaceState({}, "", "/");
  auth.user = null;
});

/** Opens an address the way the router and the address bar both see it. */
function visit(address: string) {
  window.history.replaceState({}, "", address);
  navigation.params = new URLSearchParams(window.location.search);
}

async function signIn() {
  fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "a@b.test" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Secret-123" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await waitFor(() => expect(auth.setSession).toHaveBeenCalled());
}

describe("the company sign-in page", () => {
  it("offers no Google and signs in with a company_login surface", async () => {
    serve();
    render(<LoginFlow surface="company" />);
    expect(screen.queryByRole("button", { name: /google/i })).toBeNull();
    expect(screen.queryByLabelText("Security check")).toBeNull();

    await signIn();
    expect(order.indexOf("firebase")).toBeLessThan(order.indexOf("/auth/firebase/session"));
    expect(http.apiPost).toHaveBeenCalledWith("/auth/firebase/session", {
      id_token: "id-token",
      captcha_purpose: "company_login",
    });
    expect(navigation.replace).toHaveBeenCalledWith("/org");
  });
});

describe("the words below and above the form (owner, 2026-12-31)", () => {
  it("names who the company side is for, and offers one clear button to register", () => {
    render(<LoginFlow surface="company" />);
    expect(screen.getByText("Access for companies registered with Vivekium.")).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/purchased a Vivekium plan/);
    expect(screen.getByText("New to Vivekium?")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Register your company" }).getAttribute("href")).toBe("/company/register");
    expect(
      screen.getByText("Joining a team? Use the invitation email your company admin sent you."),
    ).toBeTruthy();
  });

  it("offers a candidate Create your account, and no team line", () => {
    render(<LoginPageFlow />);
    expect(screen.getByText("New to Vivekium?")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Create your account" })).toBeTruthy();
    expect(screen.queryByText(/Joining a team/)).toBeNull();
  });

  it("keeps one card size on every screen height, with no zoom", () => {
    render(<LoginFlow surface="company" />);
    const card = screen.getByRole("main");
    expect(card.className).toContain("max-w-[780px]");
    expect(card.className).toContain("auth-card");
    expect(document.body.innerHTML).not.toContain("zoom");
  });

  it("links Back to Home to the website itself, on every page but the staff one", () => {
    for (const page of [<LoginFlow key="c" surface="company" />, <LoginPageFlow key="l" />, <RegisterFlow key="r" />]) {
      render(page);
      expect(screen.getByRole("link", { name: "Back to Home" }).getAttribute("href")).toBe("https://vivekium.com/");
      cleanup();
    }
    render(<LoginFlow surface="staff" />);
    expect(screen.queryByRole("link", { name: "Back to Home" })).toBeNull();
  });
});

describe("the plan Buy Now was pressed for", () => {
  it("goes on to Register your company and through the candidate tab and back", () => {
    visit("/company/login?plan=growth");
    render(<LoginFlow surface="company" />);
    expect(screen.getByRole("link", { name: "Register your company" }).getAttribute("href")).toBe(
      "/company/register?plan=growth",
    );
    expect(screen.getByRole("link", { name: /^Candidate/ }).getAttribute("href")).toBe("/login?plan=growth");
    cleanup();
    render(<LoginPageFlow />);
    expect(screen.getByRole("link", { name: /^Company/ }).getAttribute("href")).toBe("/company/login?plan=growth");
  });

  it("keeps the destination too when somebody changes side", () => {
    visit("/login?next=%2Forg%2Fbilling%3Fplan%3Dgrowth");
    render(<LoginPageFlow />);
    expect(screen.getByRole("link", { name: /^Company/ }).getAttribute("href")).toBe(
      "/company/login?next=%2Forg%2Fbilling%3Fplan%3Dgrowth",
    );
  });

  it("opens the payment page for that plan after Sign in, also after Forgot password was opened", async () => {
    visit("/company/login?plan=growth");
    serve();
    render(<LoginFlow surface="company" />);
    fireEvent.click(screen.getByRole("button", { name: "Forgot password?" }));
    expect(screen.queryByRole("button", { name: "Sign in" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /back to sign in/i }));
    await signIn();
    expect(navigation.replace).toHaveBeenCalledWith("/org/billing?plan=growth");
  });

  it("goes straight to payment for a company that is already signed in", () => {
    visit("/company/login?plan=growth");
    auth.user = { role: "client" };
    render(<LoginFlow surface="company" />);
    expect(navigation.replace).toHaveBeenCalledTimes(1);
    expect(navigation.replace).toHaveBeenCalledWith("/org/billing?plan=growth");
  });

  it("crosses to the product host from the website", () => {
    visit("/company/login?plan=growth");
    const assign = vi.fn();
    vi.stubGlobal("location", { origin: "https://vivekium.com", search: "?plan=growth", assign });
    auth.user = { role: "client" };
    render(<LoginFlow surface="company" />);
    vi.unstubAllGlobals();
    expect(assign).toHaveBeenCalledWith("https://app.vivekium.com/org/billing?plan=growth");
    expect(navigation.replace).not.toHaveBeenCalled();
  });

  it("moves nobody without a plan, and leaves a candidate or staff session on the form", () => {
    auth.user = { role: "client" };
    render(<LoginFlow surface="company" />);
    cleanup();
    visit("/company/login?plan=growth");
    for (const role of ["candidate", "super_admin", "bd"]) {
      auth.user = { role };
      render(<LoginFlow surface="company" />);
      expect(screen.getByRole("button", { name: "Sign in" }), role).toBeTruthy();
      cleanup();
    }
    expect(navigation.replace).not.toHaveBeenCalled();
  });

  it("means nothing to a candidate who signs in", async () => {
    visit("/login?plan=growth");
    http.apiPost.mockResolvedValue({ user: { id: "c1", role: "candidate" }, capabilities: [] });
    firebaseSdk.signInWithEmailAndPassword.mockResolvedValue({ user: { getIdToken: async () => "id-token" } });
    render(<LoginPageFlow />);
    await signIn();
    expect(navigation.replace).toHaveBeenCalledWith("/portal");
  });

  it("drops a value that is not a plan id", async () => {
    for (const bad of ["", "..%2F..%2Fevil", "%3Cscript%3E", "a%26next%3D%2Fx", "x".repeat(41)]) {
      visit(`/company/login?plan=${bad}`);
      render(<LoginFlow surface="company" />);
      expect(screen.getByRole("link", { name: "Register your company" }).getAttribute("href"), bad).toBe(
        "/company/register",
      );
      cleanup();
    }
    serve();
    render(<LoginFlow surface="company" />);
    await signIn();
    expect(navigation.replace).toHaveBeenCalledWith("/org");
  });
});

describe("the candidate sign-in page", () => {
  it("offers Google, links to the company page, and signs in with a candidate_login surface", async () => {
    serve();
    render(<LoginPageFlow />);
    expect(screen.queryByLabelText("Security check")).toBeNull();
    expect(screen.getByRole("button", { name: /continue with google/i })).toBeTruthy();
    expect(screen.getByRole("link", { name: /^Company/ }).getAttribute("href")).toBe(
      "/company/login",
    );
    await signIn();
    expect(http.apiPost).toHaveBeenCalledWith(
      "/auth/firebase/session",
      expect.objectContaining({ captcha_purpose: "candidate_login" }),
    );
  });

  it("opens Google from the click, with no security check", async () => {
    serve();
    firebaseSdk.signInWithPopup.mockImplementation(async () => {
      order.push("popup");
      return { user: { getIdToken: async () => "id-token" } };
    });
    render(<LoginPageFlow />);
    fireEvent.click(screen.getByRole("button", { name: /continue with google/i }));
    await waitFor(() => expect(firebaseSdk.signInWithPopup).toHaveBeenCalled());
    expect(screen.queryByLabelText("Security check")).toBeNull();
  });

  // The address bar is empty here, as it is for the server's own render.
  it("keeps the destination on the links between Sign in and Create account", () => {
    navigation.params = new URLSearchParams({ next: "/assessments/a1?x=1" });
    render(<LoginPageFlow />);
    expect(screen.getByRole("link", { name: "Create your account" }).getAttribute("href")).toBe(
      "/register?next=%2Fassessments%2Fa1%3Fx%3D1"
    );
    cleanup();
    render(<RegisterFlow />);
    expect(screen.getByRole("link", { name: /sign in/i }).getAttribute("href")).toBe(
      "/login?next=%2Fassessments%2Fa1%3Fx%3D1"
    );
    cleanup();
    navigation.params = new URLSearchParams({ next: "//evil.example" });
    render(<LoginPageFlow />);
    expect(screen.getByRole("link", { name: "Create your account" }).getAttribute("href")).toBe("/register");
  });

  it("signs staff in from their own page, with no Google and no other way in", async () => {
    serve();
    render(<LoginFlow surface="staff" />);
    expect(screen.queryByRole("button", { name: /continue with google/i })).toBeNull();
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("link", { name: /register|create/i })).toBeNull();
    await signIn();
    expect(http.apiPost).toHaveBeenCalledWith("/auth/firebase/session", {
      id_token: "id-token",
      captcha_purpose: "staff_login",
    });
  });

  it("offers exactly two ways in, Company and Candidate, whatever the address asks for", () => {
    navigation.params = new URLSearchParams("portal=staff");
    render(<LoginPageFlow />);
    // The retired staff address is the candidate page, Google included.
    expect(screen.getByRole("button", { name: /continue with google/i })).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/varpitech|staff|admin|provider|business development/i);
    const ways = within(screen.getByRole("navigation", { name: "Choose how you sign in" })).getAllByRole("link");
    expect(ways.map((link) => [link.querySelector("span")?.textContent, link.getAttribute("href")])).toEqual([
      ["Company", "/company/login"],
      ["Candidate", "/login"],
    ]);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Login to Vivekium");
  });

  it("offers Google only on the candidate page", () => {
    navigation.params = new URLSearchParams("portal=org");
    render(<LoginPageFlow />);
    expect(screen.queryByRole("button", { name: /continue with google/i })).toBeNull();
  });
});
