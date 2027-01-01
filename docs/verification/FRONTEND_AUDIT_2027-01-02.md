# Frontend audit and improvements, 2027-01-02

**Status:** measurement (lab data, one laptop) and the record of what was changed. Asked for by the owner on 2027-01-01. The rules that came out of it are in [../engineering/frontend.md](../engineering/frontend.md). No finding was P0.

Cold loads, median of 3 (V-HINT desktop: worst of 9). Mobile is a processor slowed four times on slow 4G. Compare before and after only within this table. Google's field data was not available, and the signed-in product was measured through the demo.

## Before and after

| Page | Metric | Before | After |
|---|---|---|---|
| V-HINT Analysis, desktop | Worst layout shift | 0.349 | 0.026 |
| V-HINT Analysis, mobile | Layout shift | 0.293 | 0.045 |
| Job, mobile | Layout shift | 0.264 | 0.007 |
| `/login`, mobile | Largest paint | 4204 ms | 1980 ms |
| `/company/login`, mobile | Largest paint | 4420 ms | 2040 ms |
| `/register`, mobile | Largest paint | 4780 ms | 2456 ms |
| Home, mobile and desktop | Images | 768 and 1083 KB | 258 and 312 KB |
| `/login`, desktop | Images | 758 KB | 199 KB |
| Jobs, desktop and mobile | Requests | 95 and 55 | 80 and 47 |
| `/register` | First-load JavaScript, gzip | 224.9 KB | 180.1 KB |
| `/apply` | First-load JavaScript, gzip | 243.6 KB | 198.6 KB |
| `/org/candidates` | First-load JavaScript, gzip | 306.8 KB | 272.2 KB |
| `/portal/profile` | First-load JavaScript, gzip | 328.9 KB | 249.4 KB |

Blocking time on `/login`, mobile, rose from 143 to 644 ms: the page paints earlier, so more of the script work is counted after the paint. Interaction was 136 ms or less on every screen at normal speed, before the change. Processor timings on this laptop are noisy; bytes, requests and layout shift are not.

## Found and fixed

| Severity | Problem | Fix |
|---|---|---|
| P1 | Jobs after the newest 100 were missing from Jobs and the job pickers | One reader takes every page of the list (`lib/all-jobs.ts`) |
| P1 | A page whose JavaScript failed to load stayed dead, and "Try again" could not help | One reload by itself, then a real one (`lib/chunk-reload.ts`) |
| P1 | The interview dropped the keyboard after every answer and did not announce the next question | Read only while sending, chat history as a log |
| P1 | Closing a dialog sent the keyboard to the top of the page | The shared dialogs give focus back |
| P1 | The candidates table overlapped from 768 to 1280 px | The card layout below the width the table needs |
| P1 | The V-HINT Analysis and job pages jumped while loading; sign-in showed a loader until the scripts ran | Space is held; the form is in the first HTML |
| P2 | Header search opened the list unfiltered; an expired company session led to the candidate sign-in; the credit chip polled hidden tabs; the public job waited for the sign-in check | Fixed each |
| P2 | Links to another host were refused by the browser; 16 pages had no title; shared job and employer links showed the home page's card and answered 200 when unknown; browser errors were invisible | Plain anchors; titles with a test; server-side title, card and 404; `telemetry.client_error` |
| P2 | Oversized images; Firebase and framer-motion in the first load | Re-encoded; on demand; removed |
| P3 | Names, regions and groups for assistive technology; unused code and packages | Fixed; removed |

## Decisions

| Question | Answer | Reason |
|---|---|---|
| Backend for frontend | No | One backend, already on the same origin; a second hop would only add time |
| TanStack Query | No | Few duplicate reads, one polling helper, and answers are `no-store` on purpose |
| React Compiler, monorepo | No | No slow render and no second consumer was found |
| Content Security Policy with nonces | No | Every page would have to be rendered per request |
| Edge caching of public HTML | Not now | About 49 ms a page, against the risk of serving the wrong host's page |

## Proposed, not built

| Proposal | Why | Risk |
|---|---|---|
| Render `/apply/[job_uuid]` and the employer pages on the server | Their first HTML holds only a loader | Medium |
| Leave the job description out of the job list answer | Up to 200 full documents a page that no screen reads | Low to medium, an API change |
| Generate the response types from the FastAPI schema | `lib/types.ts` is written by hand, so a renamed field is not caught | Medium |
| React 19 as its own change | Next 16 runs its own React 19 while the tests run 18 | Medium |
| An accessibility check (axe) inside the demo walk | No gate catches a new fault; needs one development dependency | Low |
| An alarm on `telemetry.client_error` | The line is written and nobody is told | Infrastructure change |

## Release

PR 247, merge `2d69df99`: 39 CI checks passed and 4 were skipped on `cd3c253d`. Release run 53194949817: 0 added, 6 changed, 0 destroyed, migration `0183_candidate_mobile`, served digest `sha256:873b4d9e...`.

| Live check, same script before and after | Before | After |
|---|---|---|
| Sign-in form in the first HTML of login, company login and register | No | Yes |
| Unknown job link, unknown employer link | 200 and a general title | 404 and "not available" or "not found" |
| Demo job page at 390 px, layout shift | 0.259 | 0.004 |
| Demo candidates at 820 and 1180 px | Table | Cards |
| Public, sign-in, invitation and demo pages at 1440 and 390 px | 200, no sideways scroll | The same, and the invitation page no longer logs a blocked link |

The check also found that a job's own page showed "Job" in the tab without the site name; the change after this one fixes it.

## Not checked

Signed-in pages of the real product, staff screens, Safari, Firefox, a real phone, a real screen reader, and the Google popup against the real project.
