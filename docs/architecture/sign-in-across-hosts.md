# Sign-in across hosts

Status: **built** (register V-51, W-97). Hosts are owner statement I-46: the business site and sign-in forms at `vivekium.com` (`/login`, `/company/login`), the product and its API at `app.vivekium.com`, the demo at `demo.vivekium.com`, Vivekium's own staff at `admin.vivekium.com`, no `api.` host. Evidence: [the release of 2026-12-23](../verification/STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md). Not yet verified on production by a signed-in person.

## How it works

1. A page on `vivekium.com` calls `https://app.vivekium.com/api/...` with credentials (`frontend/lib/api.ts` `apiBaseFor`). On the product host and on a laptop every call is same-origin.
2. The API sets host-only cookies on `app.vivekium.com` (never a Domain), HttpOnly, Secure over https (`backend/app/api/deps.py`, names in `core/security.py`): `__Host-pr_access` and `__Host-pr_session` are `SameSite=Lax`, so an email link arrives signed in; `__Secure-pr_refresh` is `SameSite=Strict` on `/api/v1/auth`. Over plain http the bare names are used.
3. CORS allows `FRONTEND_URL` plus `CORS_ALLOWED_ORIGINS` (production: `https://vivekium.com`); the local frontend ports are trusted only over http.
4. **CSRF.** Every `*.vivekium.com` host is the same site, so a POST, PUT, PATCH or DELETE carrying a session cookie must have a trusted `Origin`; otherwise 403 (`core/origin_check.py`).
5. After sign-in the page sends the browser to `https://app.vivekium.com/<space>`. `next=` is accepted only as a path.
6. Hosts are kept apart by `frontend/proxy.ts`, which reads `x-viewer-host` set by the CloudFront function `infra/modules/edge/viewer_host` (`www` answers 301 to the apex): the apex serves the marketing pages and sign-in forms and forwards every other page to the product host; the product host forwards the two sign-in pages to the apex.
7. **Staff.** `admin.vivekium.com` serves the staff sign-in, `/admin` and `/bd` and nothing else; every other host, the demo included, answers those paths with 404. The API holds the same line at sign-in, at refresh and on every request (`backend/app/core/admin_host.py`), reading the host CloudFront writes, never one a client sent. Nothing public names the host, and its answers say noindex. Locally it is `http://admin.localhost:3000` (`ADMIN_URL`).
8. **Buy Now.** `/company/login?plan=<plan id>` opens the company side. The plan stays in the address through the tab switch, Register your company and every registration step, because both host redirects keep the query. After sign-in, or at once when `/auth/me` answers with a company session, the page opens `https://app.vivekium.com/org/billing?plan=<plan id>`. A candidate or staff session stays on the form. What the plan does there: [BILLING.md](../spec/BILLING.md#from-buy-now-to-the-company-page).
9. "Back to Home" on the sign-in and registration pages is the whole address `https://vivekium.com/`: the product host's own `/` is not the website's Home.
10. A cookie's presence grants nothing: the backend verifies the signed JWT and its session.

The marketing site cannot read the session (HttpOnly, other host). Sign-out happens on the product host.

**Firebase.** The apex, `www` and `app` hosts are authorised domains (read from the project on 2026-12-23). `admin.vivekium.com` is not: staff use an email address and password, which does not need it. Popup sign-in works with the project's `firebaseapp.com` auth domain. CloudFront already forwards `/__/auth/*`; setting `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=vivekium.com` also needs `https://vivekium.com/__/auth/handler` on the Google OAuth client, and is not done.

## Alternatives rejected

- **Form on `app.vivekium.com/login`, apex `/login` redirects there.** Same origin and no CORS, but the owner wants the address bar to show `vivekium.com/login`. It is the fallback if the cross-host design misbehaves in some browser.
- **Session cookies with `Domain=.vivekium.com`.** Every subdomain, including the Squarespace-served apex today and the demo host, would receive the session. Rejected.
- **A separate `api.vivekium.com`.** Refused by the owner (I-46).
- **`SameSite=None`.** Not needed (the hosts are same-site) and weaker. Rejected.
