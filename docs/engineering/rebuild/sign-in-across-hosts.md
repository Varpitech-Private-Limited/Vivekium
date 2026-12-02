# Sign-in across hosts (proposed)

Status: **proposed, awaiting the owner.** Nothing here is built. Hosts are owner statement I-46: the business site and sign-in form at `vivekium.com` (`/login`), the product and its API at `app.vivekium.com` (`/api`, `/bd`, `/<space>`), the provider demo at `demo.vivekium.com`, no `api.` host.

## How it works today (code facts)

- The browser talks to one origin. The Next.js app forwards `/api/*` to the backend (`frontend/app/api/[...path]/route.ts`), so there is no CORS in practice.
- Cookies `pr_access` (Path `/`), `pr_session` (Path `/`, value always `1`, a hint only) and `pr_refresh` (Path `/api/v1/auth`) are HttpOnly, Secure when the site is https, `SameSite=Strict`, and have no Domain (`backend/app/api/deps.py:84-141`, `COOKIE_DOMAIN` empty).
- CORS allows only `FRONTEND_URL` plus localhost, with credentials (`backend/app/main.py:156-176`).
- **There is no CSRF defence other than `SameSite=Strict`.**
- Firebase runs in the browser with `inMemoryPersistence`. The ID token goes to `POST /api/v1/auth/firebase/session`, which verifies it (revocation checked) and sets the cookies. Every request is authorised by verifying the signed JWT and its session id in the session store. A cookie being present grants nothing; the Next.js gate (`frontend/proxy.ts`) only uses presence to decide whether to redirect to the sign-in page.

## Proposal

The owner's starting design, with five changes marked **(added)**.

1. The page at `vivekium.com/login` signs in with Firebase, then calls `https://app.vivekium.com/api/v1/auth/firebase/session` with `credentials: "include"`.
2. The API sets the session cookies **host-only on `app.vivekium.com`** (no Domain), Secure, HttpOnly.
   - `pr_access` and `pr_session`: `SameSite=Lax`, so a link in an email that opens `app.vivekium.com/...` arrives signed in. **(added)** Name them `__Host-pr_access` and `__Host-pr_session`: the browser then refuses any version with a Domain or without Secure, so a sibling host can never plant or widen them.
   - `pr_refresh`: stays scoped to `/api/v1/auth`. **(added)** It stays `SameSite=Strict` and is named `__Secure-pr_refresh`; nothing ever needs it on a link from outside.
   - `vivekium.com` and `app.vivekium.com` share the registrable domain, so the call in step 1 is same-site and the browser stores and sends these cookies even where third-party cookies are blocked.
3. CORS allows exactly `https://vivekium.com` with credentials. No wildcard, no `www` (`www` redirects to the apex at the edge). Requests from `app.vivekium.com` are same-origin and need no CORS. Local development keeps `http://localhost:3000`.
4. **(added) CSRF.** `SameSite` only separates sites, and every `*.vivekium.com` host is the same site: today the apex and `www` are served by Squarespace, and `demo.vivekium.com` will serve other content. So the API checks the `Origin` header on every state-changing request (POST, PUT, PATCH, DELETE) that carries a session cookie, and accepts only `https://app.vivekium.com` and `https://vivekium.com`. A missing or other `Origin` gets 403. One middleware, one test.
5. After sign-in the API returns the target space. The page sends the browser to `https://app.vivekium.com/<space>`. **(added)** Any `next=` parameter is accepted only as a path on `app.vivekium.com`, so the sign-in page cannot be used to bounce people to another site.
6. Only the CloudFront signed cookies for the demo use `Domain=.vivekium.com`. No session cookie is ever shared with another host.
7. Presence of a cookie still grants nothing. The backend verifies the signed JWT and its session, unchanged.

**(added) Wake-up.** The sign-in page sends one `GET https://app.vivekium.com/api/health` when it loads, so the API is warm by the time the person submits (CLOUD_WORKLOADS, "sign-in and apply pages ping the API").

## Consequences

- **CSRF:** covered by the `Origin` check in point 4, not by `SameSite` alone. This is new code where today there is none.
- **Firebase authorised domains:** add `vivekium.com` (the sign-in page runs there) and `app.vivekium.com` (re-authentication inside the product). Keep `localhost` for development. Remove the old `readypick` hosts and the default `*.firebaseapp.com` only if nothing still uses them.
- **Firebase auth domain:** the browser should talk to Firebase's handler on its own host, otherwise Safari and Chrome storage partitioning break popup and redirect sign-in. CloudFront forwards `vivekium.com/__/auth/*` and `/__/firebase/*` to `<project>.firebaseapp.com` (today `next.config.js` does this rewrite), and `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=vivekium.com`.
- **Settings:** `FRONTEND_URL` becomes `https://app.vivekium.com`. A new list setting `CORS_ALLOWED_ORIGINS=https://vivekium.com`, in `.env.example`. `COOKIE_DOMAIN` stays empty and a test keeps it empty in production. `COOKIE_SAMESITE` becomes `lax` for access and session.
- **The marketing site cannot read the session** (HttpOnly, other host). Showing "Open app" instead of "Sign in" on `vivekium.com` would need a credentialed call to `/api/v1/auth/me`; not proposed.
- **Sign-out** happens on `app.vivekium.com` and clears its cookies; nothing to clear on the apex.

## Alternatives rejected

- **Form on `app.vivekium.com/login`, apex `/login` redirects there.** Simplest: same origin, no CORS, `Strict` cookies kept, no `Origin` check strictly needed. Rejected only because the owner wants the address bar to show `vivekium.com/login`. It is the fallback if the cross-host design misbehaves in some browser.
- **Session cookies with `Domain=.vivekium.com`.** Every subdomain, including the Squarespace-served apex today and the demo host, would receive the session. Rejected.
- **A separate `api.vivekium.com`.** Refused by the owner (I-46).
- **`SameSite=None`.** Not needed (the hosts are same-site) and weaker. Rejected.

## Where it gets built

Phase 3 (API middleware, cookie names, settings) and Phase 5 (vivekium.com everywhere, sign-in page). Firebase domains are added by the owner at launch (Phase 7).
