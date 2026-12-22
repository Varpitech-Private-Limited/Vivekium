import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { APP_URL, SITE_URL } from "@/lib/site";

// Cookie-presence gate only, the JWT is verified server-side by the backend;
// the Next.js edge cannot validate the signature (no shared secret by design).

/**
 * Which cookies count as "this browser still has a session".
 *
 * Both `pr_access` and `pr_session` are browser-session cookies at path "/",
 * named with the `__Host-` prefix over https (V-51).
 * The refresh cookie stays scoped to /api/v1/auth. Presence grants nothing:
 * the page calls /auth/me, which checks the signed JWT and server-side idle
 * deadline. An expired access JWT can refresh while the browser stays open.
 */
const SESSION_COOKIES = ["__Host-pr_access", "__Host-pr_session", "pr_access", "pr_session"] as const;

function hasSession(request: NextRequest): boolean {
  return SESSION_COOKIES.some((name) => request.cookies.has(name));
}

/** What the business site serves itself: marketing pages and the sign-in forms. */
const SITE_PATHS = [
  "/login",
  "/company/login",
  "/insights",
  "/privacy",
  "/terms",
  "/employers",
];
/** Exact paths: /company is marketing, /company/register belongs to the product host. */
const SITE_PAGES = ["/", "/why", "/report", "/humalligence", "/clients", "/company", "/investment", "/demo", "/demo/slots"];
const SIGN_IN_PATHS = ["/login", "/company/login"];

const under = (pathname: string, prefixes: string[]) =>
  prefixes.some((p) => pathname === p || pathname.startsWith(p + "/"));

/**
 * V-51: sign-in is on vivekium.com, the product on app.vivekium.com. The
 * viewer's host arrives in `x-viewer-host` from the CloudFront function
 * (infra/modules/edge/viewer_host); without it (a laptop) nothing moves.
 */
function otherHost(request: NextRequest): string | null {
  const host = request.headers.get("x-viewer-host");
  const { pathname, search } = request.nextUrl;
  if (host === new URL(SITE_URL).host && !SITE_PAGES.includes(pathname) && !under(pathname, SITE_PATHS)) {
    return APP_URL + pathname + search;
  }
  if (host === new URL(APP_URL).host && under(pathname, SIGN_IN_PATHS)) {
    return SITE_URL + pathname + search;
  }
  return null;
}

/**
 * The demo host serves the product itself: the same pages, with every API call
 * answered in the browser from sample data (lib/demo-backend). Its own pages
 * are the hub at `/` (choose who to be) and the mailbox under /demo-sim.
 * `demo.localhost` is the laptop's demo host. No other host shows /demo-sim.
 */
const DEMO_HOSTS = ["demo.vivekium.com", "demo.localhost"];
const DEMO_ROOT = "/demo-sim";
/** On the demo host these open the hub, where a visitor chooses who to be. */
const DEMO_SIGN_IN = ["/login", "/company/login", "/portal/login"];

function demoResponse(request: NextRequest): NextResponse | null {
  const { pathname } = request.nextUrl;
  const viewer = request.headers.get("x-viewer-host");
  const missing = () => new NextResponse("Not found", { status: 404 });

  const host = viewer ?? (request.headers.get("host") ?? request.nextUrl.hostname).split(":")[0];
  if (DEMO_HOSTS.includes(host)) {
    // This host has no API and no sign-in helper, even by hand-typed address.
    if (under(pathname, ["/api", "/__"])) return missing();
    if (under(pathname, DEMO_SIGN_IN)) {
      const url = request.nextUrl.clone();
      url.pathname = "/";
      url.search = "";
      return NextResponse.redirect(url);
    }
    if (pathname === "/") {
      const url = request.nextUrl.clone();
      url.pathname = DEMO_ROOT;
      return NextResponse.rewrite(url);
    }
    // The session lives in this browser, so the cookie gate does not apply.
    return NextResponse.next();
  }
  return under(pathname, [DEMO_ROOT]) ? missing() : null;
}

const PUBLIC_PREFIXES = [
  "/login",
  "/company/login", // the company sign-in page (email, password, security check)
  "/company/register", // company self-registration (details, security code, first purchase, password)
  "/register", // candidate self sign-up (register first, log in later)
  "/why", // the public case for Vivekium
  "/report", // the public V-HINT Analysis page
  "/humalligence", // the public Humalligence page
  "/clients", // the public clients page
  "/company", // the public company page; also covers /company/login and /company/register, which stay listed above
  "/investment", // the public plans page
  "/demo", // the public book-a-demo page
  // THE REST OF THE PUBLIC SITE, WHICH WAS BEING REDIRECTED TO SIGN-IN.
  //
  // This list is a deny-by-default allowlist, and five genuinely public pages
  // were missing from it, so a signed-out visitor asking for any of them got a
  // 307 to /login. Two consequences, and the second is the serious one:
  //
  //  * The site footer links to /insights on every public page, so
  //    the marketing site dead-ended at a sign-in form.
  //  * /privacy and /terms are LEGAL pages. A privacy policy nobody can read
  //    without an account is not a published privacy policy.
  //
  // It was also about to get worse rather than better: `app/robots.ts` now
  // allows all five and `app/sitemap.ts` lists them, so a crawler following the
  // sitemap would have been handed a redirect to a login form for every URL it
  // had just been invited to index.
  //
  // Found by probing the deployed site. Every route below was checked to exist
  // under `app/(public)/`.
  "/insights",
  "/privacy",
  "/terms",
  "/employers", // the public employer directory and each employer page
  "/join", // tokenized staff invitation acceptance
  // Public job application link. The JD must be readable WITHOUT an account
  // (FR-3.5); the page itself gates submission on a verified candidate
  // session, so letting it render signed-out grants nothing.
  "/apply",
  "/verify-employment", // public employer verification form
  // The one-click consent renewal link (feature 8). It MUST render
  // signed-out: the reader is by definition somebody who has not signed in
  // for six months, and bouncing them to /login is exactly the friction that
  // makes their profile get deleted instead of kept.
  "/keep-profile",
  // Assessment invitation landing. It MUST render signed-out: its whole
  // job is to resolve the token and then send the candidate through
  // /login carrying itself as `next`. Gating it here would bounce them
  // to a login with no destination, which is the bug it exists to fix.
  "/assessments/invite",
];

const PORTAL_BY_ROLE: Record<string, string> = {
  super_admin: "/admin",
  // Business Development is the fourth portal. A bd token legitimately carries
  // the OWNER audience (it is a platform console, not a tenant one), so the
  // audience map below would send them to /admin. The ROLE lookup is tried
  // first in portalFromAccessToken and wins, which is what keeps them on /bd.
  bd: "/bd",
  candidate: "/portal",
  client: "/org",
  recruitment_manager: "/org",
  hr_manager: "/org",
  recruiter: "/org",
  hiring_manager: "/org",
  interview_manager: "/org",
  ceo: "/org",
  md: "/org",
  functional_head: "/org",
  chro: "/org",
  cxo: "/org",
  coordinator: "/org",
  bgv_officer: "/org",
};

const PORTALS = ["/admin", "/bd", "/org", "/portal"];

const PORTAL_BY_AUDIENCE: Record<string, string> = {
  "pickready:owner": "/admin",
  "pickready:org": "/org",
  "pickready:candidate": "/portal",
};

/**
 * Routing hint only: the backend remains the sole JWT verifier. Decoding here
 * selects one fixed, safe destination and never grants access to a route.
 */
function portalFromAccessToken(token: string | undefined): string | undefined {
  if (!token) return undefined;
  try {
    const encoded = token.split(".")[1];
    if (!encoded) return undefined;
    const base64 = encoded.replace(/-/g, "+").replace(/_/g, "/");
    const payload = JSON.parse(
      atob(base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "="))
    ) as { role?: string; aud?: string };
    return (
      (payload.role ? PORTAL_BY_ROLE[payload.role] : undefined) ??
      (payload.aud ? PORTAL_BY_AUDIENCE[payload.aud] : undefined)
    );
  } catch {
    return undefined;
  }
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;

  const demo = demoResponse(request);
  if (demo) return demo;

  // ONE login page for every role (contract rev 2), the old candidate
  // login URL permanently redirects to /login.
  if (pathname === "/portal/login" || pathname.startsWith("/portal/login/")) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    return NextResponse.redirect(url);
  }

  const elsewhere = otherHost(request);
  if (elsewhere) return NextResponse.redirect(elsewhere);

  const isPublic = under(pathname, PUBLIC_PREFIXES);
  if (pathname === "/") {
    // Forward a signed-in visitor straight to their portal. This needs the
    // ACCESS cookie specifically, because the role lives in it; the presence
    // hint says a session exists but not whose. When only the hint is left, the
    // landing page renders as usual and its "Sign in" link resumes the session
    // through the normal refresh path. Guessing a portal here would send an
    // owner to /org and produce a 403 for no reason.
    const access = (request.cookies.get("__Host-pr_access") ?? request.cookies.get("pr_access"))?.value;
    if (!access) return NextResponse.next();

    const url = request.nextUrl.clone();
    url.pathname = portalFromAccessToken(access) ?? "/login";
    return NextResponse.redirect(url);
  }

  if (isPublic) {
    return NextResponse.next();
  }

  // /admin, /bd, /org and /portal all require an auth cookie. This is a
  // deny-by-default list: everything the matcher sees that is not in
  // PUBLIC_PREFIXES needs a session, so /bd is covered without an entry.
  if (!hasSession(request)) {
    const url = request.nextUrl.clone();
    // A company page sends a signed-out visitor to the COMPANY sign-in page,
    // because a company account cannot sign in on the candidate one.
    url.pathname =
      pathname === "/org" || pathname.startsWith("/org/") ? "/company/login" : "/login";
    url.search = "";
    // Carry the QUERY too, not just the path. A destination like
    // /portal/assessments/<id>?from=email loses its meaning without it, and
    // the whole point of `next` is that the person lands where they were
    // going rather than on a generic dashboard.
    url.searchParams.set("next", pathname + request.nextUrl.search);
    return NextResponse.redirect(url);
  }

  // Somebody else's portal would render its menu around a page of refusals.
  // The platform owner may also open /bd, whose endpoints accept them.
  const home = portalFromAccessToken(
    (request.cookies.get("__Host-pr_access") ?? request.cookies.get("pr_access"))?.value
  );
  const portal = PORTALS.find((root) => under(pathname, [root]));
  if (home && portal && portal !== home && !(home === "/admin" && portal === "/bd")) {
    const url = request.nextUrl.clone();
    url.pathname = home;
    url.search = "";
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    // `robots.txt`, `sitemap.xml` and `opengraph-image` are EXCLUDED, and this
    // was found in production rather than in a test. They are GENERATED routes
    // rather than files under `public/`, so they fall inside the matcher, and
    // this middleware is deny-by-default: anything outside PUBLIC_PREFIXES
    // without a session is redirected to /login. Every one of them therefore
    // answered a crawler with a 307 to the sign-in page.
    //
    // That is worse than not shipping them at all. `robots.txt` is the one file
    // whose entire job is to be read by something that has no session and never
    // will, so the disallow rules protecting /org, /portal, /admin and the
    // tokenised links were never delivered to anybody.
    // All app routes except static assets and Next internals.
    //
    // `api` is excluded deliberately. Those paths are not pages: they are the
    // same-origin proxy to the backend (next.config.js rewrites), and the
    // backend is the only thing that can validate a token. Letting the
    // deny-by-default branch below see them would answer an unauthenticated
    // API call with a 307 to /login, so the browser would receive an HTML
    // redirect where it expected JSON and every 401-triggered silent refresh
    // would break instead of refreshing.
    //
    // `llms.txt` is excluded for exactly the same reason and was added with
    // the same care: it is a generated route, so it sits inside the matcher,
    // and a file whose only reader is an unauthenticated agent must never be
    // answered with a redirect to a sign-in form.
    //
    // `__/auth` and `__/firebase` are the Firebase Auth helper endpoints,
    // proxied to <project>.firebaseapp.com by the rewrites in next.config.js
    // so the sign-in popup can run on this origin. They are loaded by a
    // browser that BY DEFINITION has no session yet; answering them with a
    // 307 to /login would break every sign-in the moment the auth domain
    // moves to this host.
    // `icon` and `apple-icon` joined this list on 2026-09-20 with the icons
    // themselves. They are GENERATED routes (`app/icon.tsx`,
    // `app/apple-icon.tsx`), so they carry no file extension and the
    // extension clause below does not cover them, exactly like
    // `opengraph-image`. A browser requests a favicon with no session on the
    // very first paint, so without this every tab icon would 307 to /login
    // and render nothing. That is not hypothetical: `robots.txt`,
    // `sitemap.xml` and `opengraph-image` all shipped broken this precise way
    // while every local test passed.
    "/((?!api|__/auth|__/firebase|_next/static|_next/image|favicon.ico|icon|apple-icon|robots.txt|sitemap.xml|llms.txt|opengraph-image|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico)$).*)",
    // Paths the rule above leaves alone, seen only on the demo host so that the
    // demo can refuse them. Other hosts never enter the proxy for these.
    {
      source: "/(api|__)/:path*",
      has: [{ type: "header", key: "x-viewer-host", value: "demo.vivekium.com" }],
    },
  ],
};
