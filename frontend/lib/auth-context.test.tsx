// @vitest-environment jsdom
//
// A first /auth/me with no definite answer is not "signed out" (FE-09), and a
// logout the server never confirmed is not a logout (FE-11).

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
}));

vi.mock("@/lib/api", () => {
  class ApiError extends Error {
    status: number;
    detail: unknown = null;
    constructor(status: number) {
      super(`API error ${status}`);
      this.status = status;
    }
  }
  return {
    ApiError,
    apiGet: api.apiGet,
    apiPost: api.apiPost,
    isAuthError: (e: unknown) => e instanceof ApiError && (e.status === 401 || e.status === 403),
    isNetworkError: () => false,
    onForbidden: () => () => {},
    resetRefreshBackoff: () => {},
  };
});
const firebase = vi.hoisted(() => ({ loads: vi.fn(), signOut: vi.fn(async () => {}) }));
vi.mock("@/lib/firebase", () => {
  firebase.loads(); // Throws in the test where the chunk cannot be fetched.
  return { firebaseAuth: { signOut: firebase.signOut } };
});
const nav = vi.hoisted(() => ({ path: "/org/jobs" }));
vi.mock("next/navigation", () => ({ usePathname: () => nav.path }));

import { ApiError } from "@/lib/api";
import { AuthProvider, useAuth } from "@/lib/auth-context";

const replace = vi.fn();

function Probe() {
  const { user, logout } = useAuth();
  return (
    <div>
      <span>{user ? `in:${user.email}` : "out"}</span>
      <button onClick={() => void logout()}>sign out</button>
    </div>
  );
}

const me = { user: { email: "r@example.com", role: "client" }, capabilities: [] };

beforeEach(() => {
  nav.path = "/org/jobs";
  api.apiGet.mockReset();
  api.apiPost.mockReset();
  replace.mockReset();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { pathname: "/org/jobs", search: "", replace, href: "/org/jobs" },
  });
});
afterEach(cleanup);

describe("first /auth/me", () => {
  it("is not asked on a marketing page, and is asked once the visitor leaves it", async () => {
    api.apiGet.mockResolvedValue(me);
    const tree = () => (
      <AuthProvider>
        <Probe />
      </AuthProvider>
    );
    nav.path = "/company";
    const view = render(tree());
    expect(api.apiGet).not.toHaveBeenCalled();

    nav.path = "/login";
    view.rerender(tree());
    await screen.findByText("in:r@example.com");
    expect(api.apiGet).toHaveBeenCalledTimes(1);
  });

  it("says the server is unreachable on a 503 instead of sending the user to /login", async () => {
    api.apiGet.mockRejectedValueOnce(new ApiError(503, null)).mockResolvedValue(me);
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText("We could not reach the server");
    expect(replace).not.toHaveBeenCalled();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    });
    await screen.findByText("in:r@example.com");
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["/org/jobs", "?job=j1", "/company/login?next=%2Forg%2Fjobs%3Fjob%3Dj1"],
    ["/portal/updates", "", "/login?next=%2Fportal%2Fupdates"],
    ["/admin/billing", "", "/login?next=%2Fadmin%2Fbilling"],
  ])("sends a definite 401 on %s to the sign-in page of that account", async (pathname, search, expected) => {
    Object.assign(window.location, { pathname, search });
    api.apiGet.mockRejectedValue(new ApiError(401, null));
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await waitFor(() => expect(replace).toHaveBeenCalledWith(expected));
  });

  it("leaves the 404 page alone on a 401", async () => {
    api.apiGet.mockRejectedValue(new ApiError(401, null));
    const marker = document.createElement("div");
    marker.setAttribute("data-not-found", "");
    document.body.appendChild(marker);
    try {
      render(
        <AuthProvider>
          <Probe />
        </AuthProvider>,
      );
      await waitFor(() => expect(api.apiGet).toHaveBeenCalled());
      await act(async () => {});
      expect(replace).not.toHaveBeenCalled();
    } finally {
      marker.remove();
    }
  });
});

describe("logout", () => {
  const signedIn = async () => {
    api.apiGet.mockResolvedValue(me);
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText("in:r@example.com");
  };

  // First in the file to sign out: a module loads once.
  it("still ends the server session and leaves when the Firebase chunk cannot load", async () => {
    await signedIn();
    // Nothing before a logout needs the SDK, so no page has loaded it.
    expect(firebase.loads).not.toHaveBeenCalled();
    firebase.loads.mockImplementationOnce(() => {
      throw new Error("Loading chunk 42 failed.");
    });
    api.apiPost.mockResolvedValue(undefined);
    fireEvent.click(screen.getByRole("button", { name: "sign out" }));
    await waitFor(() => expect(window.location.href).toBe("/company/login"));
    expect(firebase.loads).toHaveBeenCalled();
    expect(api.apiPost).toHaveBeenCalledWith("/auth/logout");
    // Never "out": AppShell would answer that with this page as `next`.
    expect(screen.getByText("in:r@example.com")).toBeTruthy();
  });

  it("ends the server session first, then the Firebase session, then leaves", async () => {
    vi.resetModules();
    await signedIn();
    let serverAnswers: () => void = () => {};
    api.apiPost.mockReturnValue(new Promise<void>((resolve) => (serverAnswers = resolve)));
    fireEvent.click(screen.getByRole("button", { name: "sign out" }));
    expect(api.apiPost).toHaveBeenCalledWith("/auth/logout");
    expect(firebase.signOut).not.toHaveBeenCalled();
    await act(async () => serverAnswers());
    await waitFor(() => expect(firebase.signOut).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(window.location.href).toBe("/company/login"));
  });

  it("asks twice, then says so and stays when the server never answers", async () => {
    api.apiGet.mockResolvedValue(me);
    api.apiPost.mockRejectedValue(new ApiError(503, null));
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText("in:r@example.com");
    fireEvent.click(screen.getByRole("button", { name: "sign out" }));
    await screen.findByText(/We could not sign you out/);
    expect(api.apiPost).toHaveBeenCalledTimes(2);
    expect(screen.getByText("in:r@example.com")).toBeTruthy();
  });
});
