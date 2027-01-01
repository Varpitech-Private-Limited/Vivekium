# Finish report (2026-12-20)

**Status:** measurement. Choices made while the owner was away: [DECISIONS.md](../../DECISIONS.md). The task ledger and the 208 screenshots were removed on 2027-01-01: `git show 6c681b6f:docs/FINISH_LEDGER.md`, `git ls-tree -r 6c681b6f docs/verification/finish-2026-12-19`.

**Ledger:** 37 rows, 37 DONE, 0 FAILED.

## Releases and live checks

| Release | Holds | Result |
|---|---|---|
| `release-20261219-0b7fd80324b3` | Everything in PR 171; migrations `0152` and `0153`, after a database snapshot | Success |
| `release-20261219-0891ce6235ef` | PR 174: the demo defects and cross-host links | Success |

Checked on the live addresses. The pages, health and logs were read after the second release, the links and open roles after the first:

- 40 pages of `vivekium.com`, `app.vivekium.com` and `demo.vivekium.com` at 1440 and again at 390: no overflow, no page error, and no demo request to another origin or to `/api`. The only console error is the sign-in `401` described below.
- 62 links: 60 answer 200, the 2 LinkedIn addresses answer 999 to scripts.
- API and database health: ok. Production logs since the first release: no error in `api`, `web`, `worker`, `worker-long` or `migrate`. No alarm.
- Open roles on the 4 public employer pages: 0 before and 0 after, asked of the previous API version and the new one, so the new gate hid nothing.

## Per workstream

| Workstream | What changed | Proof |
|---|---|---|
| Docker (asked in chat) | Containers rebuilt. The stack also gained a session store and file storage: without them nobody could sign in or upload | `/auth/me` and the portal answer 200 for six roles with a minted session; a file written and read back |
| W1 Demo | `demo.vivekium.com` simulates 47 of 56 real pages in the browser; the other 9 are reading-only public pages | [DEMO_COVERAGE.md](../../DEMO_COVERAGE.md); CI fails on a page without a demo twin; an independent tester made 10,600 clicks and found no dead control and 11 defects, all fixed |
| W2 Rename | Company Workspace everywhere | `git grep`: only applied migrations `0002` and `0020` keep the old words, because applied migrations are never edited |
| W3 Deployments | Two fixes the release needed: web image moved off Alpine (CVE-2026-124747), and an image build broken by a demo test | Releases below |
| W4 Dead code and documents | 7 frontend files, 7 packages and 5 helpers removed; 32 documents moved to `history/` | `check-dead-code.py`: "No dead code"; knip |
| W5 Landing page | Product screens, gallery and their images deleted | `website-spec.test.tsx`; live page |
| W6 Website | Appendix A, every section; all 25 boxes of its section 8 | `website-spec.test.tsx`, `investment-section.test.tsx`, screenshots `www-*` and `live-www-*` |
| W7 Leaders | Invitations, guest form, versions, conflicts, role brief, confirmation, reminders, emails, and a server-side gate on every path that brings in a candidate | `test_job_leaders_api.py`, `test_role_brief.py`; golden journey in CI |
| W8 Roles | One owner, transfer, reporting lines, org chart, audit log; the permission ceiling enforced on every endpoint | `test_staff_hierarchy.py`, `test_privilege_escalation.py`: 153 passed; [ROLES.md](../../ROLES.md) |
| W9 Sweep | Every portal clicked through at 1440 and 390; 25 groups of defects fixed | 208 screenshots (removed from the tree, see the top) |

## Not exercised

These were not tested tonight, anywhere:

- AI steps against live models: JD, SWOT and skills drafting, matching, grading. Saving skills depends on one.
- A recorded assessment from start to finish.
- Delivery of a real email, including the new leader and job-closed emails.
- Signing in through the real Google or password screen; sessions were minted locally.
- The two LinkedIn addresses: LinkedIn answers 999 to scripts.
- Real phones, other browsers and screen readers.

## Known and left as it is

- Signed-out visitors to the sign-in and registration pages still cause a `401` from `/auth/me` in the browser console. The page has to ask, because the session cookie is on the other host and unreadable to it.
- "Owner decision" remains in code comments that cite decisions already made, with their dates.
- `Prices are per report, excluding GST.` is kept word for word above plan totals (F-14).
- A new 20-report Trial shows the low-report warning at once, and invoice numbers start with `RP-` (F-16).
- A recruiter can still mention an unconfirmed job in a free-text portal message; those messages carry no job.
- The local pg17 database was deleted with the containers and was rebuilt from the seed. The old pg16 volume is untouched (F-01).
