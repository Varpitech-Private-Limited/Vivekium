// @vitest-environment jsdom
//
// Create account. Pinned: the background verification message (owner,
// 2026-12-30), and one candidate, one account (owner, 2026-12-31): the locked
// invited email, the username message, the mobile number, the question about
// it, and a refusal that leaves no Firebase user behind.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiGet: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const sdk = vi.hoisted(() => ({
  createUserWithEmailAndPassword: vi.fn(),
  isNewFirebaseUser: vi.fn(() => true),
  signInWithPopup: vi.fn(),
  updateProfile: vi.fn(),
}));
vi.mock("@/lib/firebase-auth", () => sdk);
const firebaseAuth = vi.hoisted(() => ({ signOut: vi.fn(async () => undefined) }));
vi.mock("@/lib/firebase", () => ({ firebaseAuth, createCandidateGoogleProvider: vi.fn() }));
const navigation = vi.hoisted(() => ({ replace: vi.fn(), params: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: navigation.replace }),
  useSearchParams: () => navigation.params,
}));
const setSession = vi.hoisted(() => vi.fn());
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ setSession }),
  homePathForRole: () => "/portal",
}));

import { ApiError } from "@/lib/api";
import { LoginFlow } from "./login-flow";
import { BGV_NOTICE, RegisterFlow } from "./register-flow";

const INVITE = "/assessments/invite/signed.token-1";
const SESSION = { user: { id: "u1", role: "candidate" }, capabilities: [], step: null };
const REFUSAL = "You already have a Vivekium account. Please log in with your first email.";
const remove = vi.fn(async () => undefined);

function visit(path: string) {
  window.history.replaceState({}, "", path);
  navigation.params = new URLSearchParams(window.location.search);
}

/** Every exchange body, in order. */
const exchanges = () => http.apiPost.mock.calls.filter(([path]) => path === "/auth/firebase/session").map(([, body]) => body);

const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

function fillForm(mobile = "98765 43210") {
  type("Full name", "Asha Rao");
  if (!(screen.getByLabelText("Email address") as HTMLInputElement).readOnly) type("Email address", "asha@example.com");
  type("Mobile number", mobile);
  type("Password", "Secret123");
  press("Create account");
}

beforeEach(() => {
  const credential = { user: { getIdToken: async () => "id-token", delete: remove } };
  sdk.createUserWithEmailAndPassword.mockResolvedValue(credential);
  sdk.signInWithPopup.mockResolvedValue(credential);
  http.apiGet.mockResolvedValue({ state: "needs_auth", invited_email: "asha@example.com" });
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  visit("/register");
});

/** The new question has replaced the form, and its heading holds the focus. */
const focused = (name: string) =>
  waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { name })));

describe("create account", () => {
  it("shows the background verification message once, with no tick", () => {
    render(<RegisterFlow />);
    expect(BGV_NOTICE).toBe(
      "Your background verification stays in your account until you delete the account. A company can see it only with your consent."
    );
    expect(screen.getAllByText(BGV_NOTICE)).toHaveLength(1);
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });

  it("says under the email box that the email is the username, word for word", () => {
    render(<RegisterFlow />);
    expect(screen.getByText("Your email is your username")).toBeTruthy();
    expect(
      screen.getByText(
        "Please use the same email address on which the employer contacted you about this job. It will remain your username for as long as you use Vivekium, and it cannot be changed. Vivekium allows only one account for each candidate.",
      ),
    ).toBeTruthy();
    expect(screen.getByLabelText("Email address").getAttribute("aria-describedby")).toBe("register-username");
    expect(http.apiGet).not.toHaveBeenCalled();
  });

  it("sends the mobile number, and makes no Firebase user for what is not one", async () => {
    http.apiPost.mockResolvedValue(SESSION);
    render(<RegisterFlow />);
    fillForm("12345");
    expect(await screen.findByText("Enter a mobile number with its country code, for example +91 98765 43210.")).toBeTruthy();
    expect(sdk.createUserWithEmailAndPassword).not.toHaveBeenCalled();

    fillForm();
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/portal"));
    expect(exchanges()).toEqual([
      { id_token: "id-token", captcha_purpose: "candidate_register", mobile: "98765 43210" },
    ]);
  });

  it("locks the invited email and returns to that job's invitation", async () => {
    visit(`/register?next=${encodeURIComponent(INVITE)}`);
    http.apiPost.mockResolvedValue(SESSION);
    render(<RegisterFlow />);
    const email = await screen.findByDisplayValue("asha@example.com");
    expect((email as HTMLInputElement).readOnly).toBe(true);
    expect(window.location.href).not.toContain("asha");
    fillForm();
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith(INVITE));
    expect(sdk.createUserWithEmailAndPassword.mock.calls[0][1]).toBe("asha@example.com");
    expect(exchanges()[0].invite).toBe("signed.token-1");
  });

  it("lets a person with an expired link sign up as usual", async () => {
    visit(`/register?next=${encodeURIComponent(INVITE)}`);
    http.apiGet.mockResolvedValue({ state: "expired", invited_email: null });
    http.apiPost.mockResolvedValue(SESSION);
    render(<RegisterFlow />);
    await waitFor(() => expect((screen.getByLabelText("Email address") as HTMLInputElement).disabled).toBe(false));
    fillForm();
    await waitFor(() => expect(exchanges()).toHaveLength(1));
    expect(exchanges()[0]).not.toHaveProperty("invite");
  });

  it("asks a Google account for the number, then whether it is correct", async () => {
    http.apiPost
      .mockResolvedValueOnce({ step: "mobile" })
      .mockResolvedValueOnce({ step: "confirm_mobile" })
      .mockResolvedValueOnce(SESSION);
    render(<RegisterFlow />);
    press("Continue with Google");
    await screen.findByRole("heading", { name: "Add your mobile number" });
    expect(setSession).not.toHaveBeenCalled();
    type("Mobile number", "91234 56789");
    press("Continue");

    await focused("Is this number correct?");
    expect(screen.getByText("91234 56789")).toBeTruthy();
    press("Correct the number");
    expect((screen.getByLabelText("Mobile number") as HTMLInputElement).value).toBe("91234 56789");
    type("Mobile number", "98765 43210");
    press("Continue");
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/portal"));
    expect(exchanges().map((body) => body.mobile)).toEqual([undefined, "91234 56789", "98765 43210"]);
    expect(remove).not.toHaveBeenCalled();
  });

  it("continues with the number as typed when the candidate says it is correct", async () => {
    http.apiPost.mockResolvedValueOnce({ step: "confirm_mobile" }).mockResolvedValueOnce(SESSION);
    render(<RegisterFlow />);
    fillForm();
    await focused("Is this number correct?");
    press("Yes, continue");
    await waitFor(() => expect(navigation.replace).toHaveBeenCalled());
    expect(exchanges()[1]).toMatchObject({ mobile: "98765 43210", mobile_confirmed: true });
  });

  it("a refusal uses the owner's sentence and removes the Firebase user it made", async () => {
    http.apiPost.mockRejectedValue(new ApiError(409, { detail: REFUSAL }));
    render(<RegisterFlow />);
    fillForm();
    expect(await screen.findByText(REFUSAL)).toBeTruthy();
    expect(remove).toHaveBeenCalledTimes(1);
  });

  it("signs an older Google user out instead of removing it", async () => {
    sdk.isNewFirebaseUser.mockReturnValueOnce(false);
    http.apiPost.mockRejectedValue(new ApiError(422, { detail: "Please use the email address your invitation was sent to. No account was created." }));
    render(<RegisterFlow />);
    press("Continue with Google");
    await waitFor(() => expect(firebaseAuth.signOut).toHaveBeenCalled());
    expect(remove).not.toHaveBeenCalled();
  });

  it("keeps the Firebase user when the server only asked to wait", async () => {
    http.apiPost.mockRejectedValue(new ApiError(503, { detail: "x" }));
    render(<RegisterFlow />);
    fillForm();
    await screen.findByRole("alert");
    expect(remove).not.toHaveBeenCalled();
    expect(firebaseAuth.signOut).not.toHaveBeenCalled();
  });

  it("an email Firebase already holds gets the same sentence, and the way in for a Google sign-in", async () => {
    sdk.createUserWithEmailAndPassword.mockRejectedValue({ code: "auth/email-already-in-use" });
    render(<RegisterFlow />);
    fillForm();
    expect(await screen.findByText(`${REFUSAL} If you used Google, choose Continue with Google.`)).toBeTruthy();
  });
});

describe("the login page from an invitation", () => {
  it("fills in the invited email, which the address bar never carries, and keeps the job", async () => {
    visit(`/login?portal=candidate&next=${encodeURIComponent(INVITE)}`);
    render(<LoginFlow surface="candidate" />);
    expect(await screen.findByDisplayValue("asha@example.com")).toBeTruthy();
    expect(http.apiGet).toHaveBeenCalledWith("/api/v2/assessments/invitations/signed.token-1");
    expect(window.location.href).not.toContain("asha");
    expect(screen.getByRole("link", { name: "Create your account" }).getAttribute("href")).toBe(
      `/register?next=${encodeURIComponent(INVITE)}`,
    );
  });
});
