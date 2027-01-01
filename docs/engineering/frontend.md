# Frontend rules

**Status:** current. **Reviewed:** 2026-12-24 (visual system, W-102). Loaded on demand by `.claude/rules/frontend.md`.
Design authority: [../../DESIGN.md](../../DESIGN.md) and [../../PRODUCT.md](../../PRODUCT.md) (the Impeccable tooling resolves both at the repository root).

## Stack and layout

- Next.js 16 App Router, TypeScript strict, Server Components by default; `"use client"` only for interactivity. shadcn/ui primitives in `components/ui/` are not hand-edited; wrap or compose.
- Routes are grouped by audience: `(public)`, `(auth)`, `(org)` Company Workspace, `(candidate)` Candidate Portal, `(super-admin)` Provider Portal, `(bd)` Business Development Portal. Never interchange the portal names.
- The browser decides nothing about assessment, ranking or time: no client sort, arithmetic, number or timer logic. It renders server words and the server's own sentences verbatim.
- `proxy.ts` must name every generated route that has no file extension (`/icon`, `/apple-icon`, robots, sitemap, opengraph image) or a signed-out request gets a 307.
- Every poll of the API stops while the tab is hidden and resumes on `visibilitychange`, through `lib/visible-poll.ts` (`useVisibleInterval` for "every N ms while true", `whenVisible` inside a loop or timer chain). There is no socket: chat screens poll the message list (`MESSAGE_POLL_MS` in `lib/conversations.ts`). A poll that fails backs off (doubling, jittered, one minute at most), one that gets a 401, 403 or 404 stops (`pollFailure`), and a chat poll pauses after 15 idle minutes (`MESSAGE_IDLE_MS`) and reads again on the next touch.
- A poll of something the user picks (a thread) passes `subject` to `useVisibleInterval`, so a stop or backoff earned by one is not carried to the next. A load whose inputs change (job, candidate, thread, filter, page) drops an answer that arrives after a newer request: a ticket or a ref of what is on screen, as `app/(super-admin)/admin/bookings/page.tsx` does.
- A page that reads a fresh answer the shell also shows (the billing overview, the unread updates count) announces it through `lib/shell-events.ts` instead of the shell asking again.
- The first `/auth/me` answers only 401 or 403 with a sign-out; a 5xx or a dropped connection shows "We could not reach the server" and retries (`lib/auth-context.tsx`). A logout the server did not confirm is retried once, then said, and the page stays. The browser draws a radar spoke from the band word (`bandRadius`); no index travels for it.
- A shared job or employer link gets its title, share card and 404 on the server, from one anonymous read of the public endpoint (`lib/public-read.ts`): `BACKEND_INTERNAL_URL` when set, else `app.vivekium.com` on the live hosts, never from the demo host. It waits 0.8 seconds at most and keeps an answer, "missing" included, for a minute; an API that is slow or fails leaves the ordinary title and a working page. Only fields the public page shows may be used. A browser with a session never gets that 404 for a job, because a candidate may still open one the public cannot.
- A JavaScript chunk that fails to load is handled in one place, `lib/chunk-reload.ts`: the error screens (`RouteError`, `app/global-error.tsx`) reload the page once per address, and after that "Try again" loads it again, because rendering again cannot bring back a failed module. With session storage off nothing reloads by itself. The interview writes its draft to this browser as the page goes away.

- A page that fails in a browser writes one line to the API's log, `telemetry.client_error kind= route= error_name=` (`lib/report-error.ts`, `POST /telemetry/client-error`, 30 an hour per address, nothing stored, no alarm). The route is the pattern, built only from the fixed words in `ROUTE_WORDS`; a new public or signed-in page adds its words there. Never send the message, the stack, the address or a cookie. The demo sends nothing.

## Permissions in the UI

- Ask `can(...)` (`lib/permissions.ts`, `lib/use-permissions.ts`), never the role. Import `CAP.x`, not a string literal.
- A resource-scoped answer from the server (`can_edit` on a payload) beats the capability list. A 403 refreshes the capability snapshot.
- On a surface that belongs to one job, ask `useJobAccess(jobId).can(...)` (`lib/use-job-access.ts`), not the account's `can`: it reads `GET /jobs/{id}/access` and answers no until the server has. View, download, share and export are separate permissions. Team, role limits and approvals are drawn by `components/access/`, which takes a client (`lib/job-access-client.ts`, or the demo's) and may not import `lib/api`, except the share dialog.
- A read-only sentence is rendered by `components/permission-notice.tsx` and nowhere else; it shows only when the user can view and genuinely cannot edit (`lib/read-only-messaging.test.ts`).

## Copy

- No number ever appears beside an assessment: grades are words. A countdown shown as `m:ss` is a deadline, not an assessment number.
- No em dash anywhere, including seeded and generated content. Never name a storage vendor in user copy. Page titles do not repeat the site name (`%s | Vivekium`), and every signed-in page has its own (`lib/page-titles.test.ts`): a small `layout.tsx` beside a Client Component page.
- Use only the recruiter vocabulary of decision P-05. `lib/user-facing-copy.test.ts` reads structure and asserts a floor on what it swept.
- A promise printed on a control is a claim about the code. A failed read is never rendered as an empty answer; `apiErrorMessage` reads the server's `detail`.
- A deleted feature leaves no screen, route, nav entry or string. A server sentence is shown verbatim, never paraphrased.

## Visual system

- Light only, no theme choice (W-104). Ink is structure and the colour of solid fills and selected states (`brand-600`); pale fills are neutral grey (`brand-100`); violet is the accent, about a quarter of the colour (W-105): link text, the logo, focus rings, grade chips, the AI indicator. Teal marks only the "Confirmed" label. Rating chips run deep violet (Very High), mid violet (High), light violet (Medium), white with an ink border (Low). Use tokens, never hex. Buttons 12px corners, cards 20px.
- The logo and icon are the owner's violet artwork in `public/brand/` (DESIGN.md section 3). Outfit for headings, Figtree for text, no serif. Public pages are `components/site/v/`, copied from the owner's HTML preview (`__fixtures__/preview.html`, checked by `preview-parity.test.tsx`); drawings are the owner's images in `public/brand/drawings/`.
- Images load, never change: a picture below a page's opening section has `loading="lazy" decoding="async"` and its file's `width` and `height` (the parity test checks). Interactivity lives in leaf client components (`why-tabs`, `report-rows`, `demo-card`), so the pages are server rendered. No page loads Firebase with itself (`lib/firebase-lazy.ts`): the first focus, key press or touch loads it, and a page that offers Google also shortly after load, so the Google popup opens from the click itself (`firebase-lazy.test.tsx`).
- The sign-in and sign-up pages are rendered for each request, with the real form in the first HTML (`sign-in-first-html.test.tsx`). A form a person can fill in before the scripts run keeps what was typed (`useTypedBeforeHydration`), has `method="dialog"` so an early submit does nothing, and gives its inputs no `name`.
- Typography follows DESIGN.md section 4.
- `frontend/scripts/impeccable-gate.mjs` fails CI on any finding not listed with a reason in `.impeccable-exceptions.md`.
- `frontend/scripts/check-bundle.mjs` fails CI when a route's first-load JavaScript is over the budget of its group. It reads the last `npm run build`.

## Assessment surfaces

- Paste, copy, cut and drop are refused in every answer field, each reported with its kind; Ctrl, Alt and Meta shortcuts the page can intercept are blocked during the interview ([../spec/PROCTORING.md](../spec/PROCTORING.md)). Ctrl or Cmd plus Enter never submits. **There is no code editor: the AI interview has no coding questions (W-106, released 2026-12-25).** Words from the mic land in the text box and nothing sends itself.
- The answer box is read only while an answer is on its way, never `disabled` or `hidden`, either of which drops the keyboard; after that focus follows to the words above Ready, the box or the end. The chat history is a `role="log"`, so a new question is read out.
- A 409 puts a typed answer back into the field. The draft goes to the server keyed by turn. The face freezes the countdown during a pause and re-reads the server at zero.
- Candidate pages use one application form (`components/apply-form.tsx`).
- The frontend dev container does not see file changes over the Windows bind mount: restart the `frontend` service after editing.
