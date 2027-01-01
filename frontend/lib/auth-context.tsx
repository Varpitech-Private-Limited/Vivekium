"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import {
  apiGet,
  apiPost,
  isAuthError,
  onForbidden,
  resetRefreshBackoff,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { backoffDelay } from "@/lib/visible-poll";
import { isDemoRuntime } from "@/lib/demo-backend/runtime";
import { signInPath, withNext } from "@/lib/next-destination";
import { installInteractionTracking, markInteraction } from "@/lib/user-activity";
import type { Capability, Role, User } from "@/lib/types";

/**
 * How often a visible tab re-validates its session.
 *
 * A user action may validate the session at most once per interval. A passive
 * tab must never keep the server's thirty-minute idle deadline alive.
 */
const ACTIVITY_REVALIDATE_MS = 5 * 60 * 1000;

/**
 * The shortest gap between two capability revalidations triggered by
 * NAVIGATION rather than by the timer.
 *
 * Section 36 of the 2026-09-13 spec asks for permission refresh to be
 * reliable, and the ten-minute timer alone is not: an administrator who grants
 * somebody edit access and says "try it now" should not be met with "wait ten
 * minutes or reload". Revalidating when the person navigates covers that,
 * because the first thing they do is go to the page. Throttling it stops a
 * tab-happy user issuing one /auth/me per click.
 */
const NAVIGATION_REVALIDATE_MS = 60 * 1000;

/**
 * The shortest gap between two FORCED revalidations (a 403 forces one). A
 * dashboard whose eight calls are all refused would otherwise issue eight
 * /auth/me, and a polled panel one per tick.
 */
const FORCED_REVALIDATE_MS = 2 * 1000;

/**
 * Routes that render signed-out. A dead session on one of these is normal and
 * must never trigger a redirect (bouncing /login to /login is a reload loop).
 *
 * THE SAME LIST AS `PUBLIC_PREFIXES` IN `proxy.ts`, and
 * `lib/public-routes.test.ts` compares the two. This one had fallen behind:
 * the proxy admitted /keep-profile, /employers and the legal pages signed-out,
 * and then this provider answered the 401 from /auth/me by sending the visitor
 * to /login anyway. For /keep-profile that is the renewal link in a letter to
 * somebody who has not signed in for six months, bounced to a password form.
 */
const PUBLIC_PREFIXES = [
  "/login",
  "/company/login",
  "/company/register",
  "/register",
  "/why",
  "/report",
  "/humalligence",
  "/company",
  "/pricing",
  "/demo",
  "/insights",
  "/privacy",
  "/terms",
  "/employers",
  "/join",
  "/apply",
  "/verify-employment",
  "/keep-profile",
  // Assessment invitation landing. It MUST render signed-out: its whole
  // job is to resolve the token and then send the candidate through
  // /login carrying itself as `next`. Gating it here would bounce them
  // to a login with no destination, which is the bug it exists to fix.
  "/assessments/invite",
];

/** The 404 is not a protected page: no sign-in redirect and no outage screen over it. */
function onNotFoundPage(): boolean {
  return typeof document !== "undefined" && document.querySelector("[data-not-found]") !== null;
}

function isPublicPath(pathname: string): boolean {
  if (pathname === "/") return true;
  return PUBLIC_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(prefix + "/")
  );
}

/**
 * Pages that never read the session. Asking /auth/me there only logs a 401 in
 * every signed-out visitor's console; the first page that needs it asks.
 */
const SESSIONLESS_PAGES = [
  "/",
  "/why",
  "/report",
  "/humalligence",
  "/company",
  "/pricing",
  "/demo",
  "/insights",
  "/privacy",
  "/terms",
  "/employers",
];

interface AuthContextValue {
  user: User | null;
  /** Capabilities from the RBAC engine ("*" = owner/all). Empty until loaded. */
  capabilities: Capability[];
  loading: boolean;
  refresh: () => Promise<void>;
  /** Store the authenticated session (verify / select-context responses). */
  setSession: (user: User | null, capabilities?: Capability[]) => void;
  hasCapability: (capability: Capability) => boolean;
  logout: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue>({
  user: null,
  capabilities: [],
  loading: true,
  refresh: async () => {},
  setSession: () => {},
  hasCapability: () => false,
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<User | null>(null);
  const [capabilities, setCapabilities] = React.useState<Capability[]>([]);

  const [loading, setLoading] = React.useState(true);
  // The first /auth/me got no definite answer (a 5xx, a cold start, a dropped
  // connection). That is not "signed out": say so and ask again.
  const [unreachable, setUnreachable] = React.useState(false);
  const [retryTick, setRetryTick] = React.useState(0);
  const [logoutFailed, setLogoutFailed] = React.useState(false);

  const refresh = React.useCallback(async () => {
    try {
      // GET /auth/me returns {user, capabilities} (contract rev 2). `api()`
      // already retries once through /auth/refresh on a 401, so reaching the
      // catch below means the refresh cookie could not save us either.
      const res = await apiGet<{ user: User; capabilities?: Capability[] }>(
        "/auth/me"
      );
      setUser(res.user);
      setCapabilities(res.capabilities ?? []);
      setUnreachable(false);
    } catch (error) {
      // Only a definite answer FROM the server ends the session. A network
      // failure, the API restarting, a dropped connection, the laptop waking
      // up, says nothing about whether the session is still valid, and
      // clearing `user` here is what bounced signed-in users to a login screen
      // and made them think they had been logged out. The same holds on the
      // FIRST load, when the database may still be waking: only a 401 or 403
      // ends the session; anything else is retried and said out loud.
      if (!isAuthError(error)) {
        if (!user) setUnreachable(true);
        return;
      }
      setUnreachable(false);
      setUser(null);
      setCapabilities([]);
      // The server has definitively refused the session and the silent refresh
      // inside api() could not save it. On a protected route there is nothing
      // left to render, so send them to sign in once, remembering where they
      // were. Public routes render signed-out and are left alone, and so is
      // the 404: an unknown address is not a protected page, and sending it
      // to sign in replaced "We could not find that page" with Login.
      if (
        typeof window !== "undefined" &&
        !isPublicPath(window.location.pathname) &&
        !onNotFoundPage()
      ) {
        const { pathname: page, search } = window.location;
        window.location.replace(withNext(signInPath(page), page + search));
      }
    } finally {
      setLoading(false);
    }
  }, [user]);

  // `refresh` closes over `user`, so keep a stable handle for the effects below
  //, otherwise every session change would tear down and restart the timer.
  const refreshRef = React.useRef(refresh);
  refreshRef.current = refresh;
  const userRef = React.useRef(user);
  userRef.current = user;

  const pathname = usePathname();
  const probedRef = React.useRef(false);
  React.useEffect(() => {
    if (probedRef.current || SESSIONLESS_PAGES.includes(pathname ?? "") || pathname?.startsWith("/insights/")) return;
    probedRef.current = true;
    void refreshRef.current();
  }, [pathname]);

  // Ask again with backoff while the first answer is missing.
  React.useEffect(() => {
    if (!unreachable) return;
    const timer = setTimeout(() => {
      setRetryTick((tick) => tick + 1);
      void refreshRef.current();
    }, backoffDelay(2000, retryTick));
    return () => clearTimeout(timer);
  }, [unreachable, retryTick]);

  // ── Keeping the capability snapshot honest (spec section 36) ─────────────
  //
  // The server resolves permissions per request, so it is never stale. The
  // CLIENT's copy is, between polls, and the two disagreeing is what produces
  // a control that is offered and then refused. Two cheap triggers close most
  // of that window: a navigation (the upgrade direction, where somebody has
  // just been granted access and goes to use it) and a 403 (the revocation
  // direction, where the server has just told us we are out of date).
  const lastRevalidateRef = React.useRef(0);
  const revalidateCapabilities = React.useCallback((force: boolean) => {
    if (!userRef.current) return;
    const now = Date.now();
    const gap = force ? FORCED_REVALIDATE_MS : NAVIGATION_REVALIDATE_MS;
    if (now - lastRevalidateRef.current < gap) return;
    lastRevalidateRef.current = now;
    void refreshRef.current();
  }, []);

  React.useEffect(() => {
    revalidateCapabilities(false);
  }, [pathname, revalidateCapabilities]);

  React.useEffect(
    () => onForbidden(() => revalidateCapabilities(true)),
    [revalidateCapabilities]
  );

  // Only actual interaction renews the idle deadline. A timer or a bare
  // visibility event would keep a forgotten tab signed in indefinitely.
  //
  // The server renews only for a request carrying the activity header, which
  // `lib/api.ts` attaches within a few seconds of a recorded interaction. The
  // tracking is installed ONCE here, in the capture phase, so the mark lands
  // before any page handler fires its request. The revalidation below marks
  // explicitly as well: it runs on an interaction by construction, and its
  // /auth/me is what keeps a person who is reading or typing (and so sending
  // no other request) signed in.
  React.useEffect(() => installInteractionTracking(), []);

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    let lastValidation = Date.now();
    const onActivity = () => {
      if (!userRef.current || document.visibilityState !== "visible") return;
      const now = Date.now();
      if (now - lastValidation < ACTIVITY_REVALIDATE_MS) return;
      lastValidation = now;
      markInteraction(now);
      void refreshRef.current();
    };
    window.addEventListener("pointerdown", onActivity);
    window.addEventListener("keydown", onActivity);
    return () => {
      window.removeEventListener("pointerdown", onActivity);
      window.removeEventListener("keydown", onActivity);
    };
  }, []);

  const setSession = React.useCallback(
    (u: User | null, caps: Capability[] = []) => {
      // A fresh sign-in means new cookies: drop any cooldown left over from the
      // expired session, or the first call after login would skip its refresh.
      if (u) resetRefreshBackoff();
      setUser(u);
      setCapabilities(u ? caps : []);
    },
    []
  );

  const hasCapability = React.useCallback(
    (capability: Capability) =>
      capabilities.includes("*") || capabilities.includes(capability),
    [capabilities]
  );

  const logout = React.useCallback(async () => {
    setLogoutFailed(false);
    // The auth cookies are httpOnly: only the server can clear them. A logout
    // that did not reach it leaves the next person at this machine signed in as
    // this one, so ask twice and, if it still fails, say so and stay. A 401 or
    // 403 means the session is already gone, which is what we wanted.
    let signedOut = false;
    for (let attempt = 0; attempt < 2 && !signedOut; attempt += 1) {
      try {
        await apiPost("/auth/logout");
        signedOut = true;
      } catch (error) {
        signedOut = isAuthError(error);
      }
    }
    if (!signedOut) {
      setLogoutFailed(true);
      return;
    }
    // Also clear the Firebase session so a subsequent login starts clean. The
    // SDK is loaded here, not by every page this provider wraps. If it cannot
    // be loaded there is nothing to clear: its session lives in memory only and
    // the navigation below ends it.
    try {
      // The demo host never signs in through Firebase and may not reach it.
      if (!isDemoRuntime()) {
        const { firebaseAuth } = await import("@/lib/firebase");
        await firebaseAuth.signOut();
      }
    } catch {
      /* ignore */
    }
    setUser(null);
    setCapabilities([]);
    if (typeof window !== "undefined") {
      window.location.href = signInPath(window.location.pathname);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        capabilities,
        loading,
        refresh,
        setSession,
        hasCapability,
        logout,
      }}
    >
      {unreachable && !user && !isPublicPath(pathname ?? "") && !onNotFoundPage() ? (
        <div
          role="alert"
          className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center"
        >
          <p className="text-lg font-semibold">We could not reach the server</p>
          <p className="max-w-md text-sm">
            You are still signed in. We are trying again, or you can try now.
          </p>
          <Button onClick={() => void refresh()}>Try again</Button>
        </div>
      ) : (
        children
      )}
      {logoutFailed ? (
        <div
          role="alert"
          className="fixed inset-x-0 bottom-0 z-50 flex flex-wrap items-center justify-center gap-3 border-t bg-background p-4 text-sm"
        >
          <span>
            We could not sign you out. Try again, or close this browser window
            before anyone else uses this computer.
          </span>
          <Button size="sm" onClick={() => void logout()}>
            Try again
          </Button>
          <Button size="sm" variant="outline" onClick={() => setLogoutFailed(false)}>
            Dismiss
          </Button>
        </div>
      ) : null}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return React.useContext(AuthContext);
}

/**
 * Four portals, one login (contract rev 2, BD added 2026-07-28):
 * Owner → /admin, Business Development → /bd, Candidate → /portal,
 * every company role → /org.
 *
 * A bd session carries the OWNER token audience because the BD console is a
 * platform console, so the ROLE is the only thing that separates it from the
 * Provider Portal here. Keep the two cases distinct.
 */
export function homePathForRole(role: Role): string {
  switch (role) {
    case "super_admin":
      return "/admin";
    case "bd":
      return "/bd";
    case "candidate":
      return "/portal";
    case "client":
    case "recruitment_manager":
    case "hr_manager":
    case "recruiter":
    case "hiring_manager":
    // interview_manager fell through to /login until 2026-09-29, which sent a
    // signed-in Interview Manager back to the sign-in page.
    case "interview_manager":
    case "chro":
    case "cxo":
    case "coordinator":
    case "bgv_officer":
      return "/org";
    // A leader signs in to write: their three fields are the one thing they do
    // here, and every other page is theirs to read (W-54).
    case "ceo":
    case "md":
    case "functional_head":
      return "/org/leadership";
    default:
      return "/login";
  }
}
