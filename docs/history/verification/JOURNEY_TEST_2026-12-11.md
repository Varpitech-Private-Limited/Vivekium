# Journey test, 2026-12-11

Local run of every product journey, to find functional defects that CI and
health checks miss. Nothing here touched AWS or production.

## How it was run

- Backend from branch `fix/journeys` on the `docker-compose.test.yml` stack
  (Postgres, Redis, MinIO, DynamoDB Local), tasks dispatched locally.
- Doubles for Firebase, SES (mail written to a file), Razorpay, and the models.
  A PASS therefore proves product code, not a vendor.
- Journeys were driven through the HTTP API. **No page was driven in a
  browser.** The two UI changes are covered by component tests only.
- Most steps ran before `origin/main` (#90, #91, #92) was merged; the steps
  from "Conversations" onward and the second scheduled-task pass ran after.
- One unintended real OpenAI call was made (JD generation, 1122 tokens in, 314
  out): the shell exported model keys and the first test server lost its model
  double. The keys were then unset and outbound network access blocked.

Harness: smoke tier 3 of 3, full run 30 of 30. Frontend calls against backend
routes: no mismatch. GET sweep of every role: no 5xx.

## Results

| Journey | Step | Result |
|---|---|---|
| Provider | Sign-in, customer list, detail, analytics, activity, notes | PASS |
| Provider | Compliance document read and download | PASS |
| Provider | Job reclassify, review queue, billing overview | PASS |
| Provider | Archive and restore a customer (portal stays usable, as documented) | PASS |
| Company | Registration, emailed code, plan purchase (bad signature refused), activation | PASS |
| Company | Sign-in, invoice PDF and email | PASS |
| Company | Password reset (wrong code, reused code, old session refused) | PASS |
| Company | Departments, profile gate, profile research (honest empty state) | PASS |
| Staff | Invite, accept, reuse refused, resend rotates the link | PASS |
| Staff | Role edit, permission override, reactivate | PASS |
| Staff | Deactivated person keeps working with the old session | FAIL fixed |
| Company | Compliance document upload, download, delete | PASS |
| Company | Email sender add and approve | PASS |
| Company | Leadership notes save; draft fails visibly with no model | PASS |
| Company | Intelligence dashboard catalogue | PASS |
| Company | Each intelligence dashboard | NOT RUN: only the catalogue was read |
| Job | JD generation (no model: result labelled as a template) | PASS |
| Job | Create, Skills draft, add, rename, delete, save | PASS |
| Job | SWOT generate | PASS |
| Job | Publish (refused before Skills are saved), public page | PASS |
| Job | HR Manager publishes their own job | FAIL open (1) |
| Job | Close, retention notice, dispute open and clear, archive, restore | PASS |
| Job | Purge of a closed job's assessment records | PASS |
| Job | Renew a live job is refused | PASS |
| Job | Renew an expired job | NOT RUN: no expired posting in the data |
| Candidate | Register, consents, profile, direct upload, apply, duplicate refused | PASS |
| Candidate | Resume parse and ranking (stub scores) | PASS |
| Candidate | Recruiter upload, databank upload, invite, remove and restore | PASS |
| Candidate | Outreach preview and send, lifecycle email draft | PASS |
| Candidate | Project submission and processing (deeper analysis pending, no model) | PASS |
| Candidate | Messages both ways and notification | PASS |
| Assessment | Invite, consent, ten questions with follow-up and MCQ, completion | PASS |
| Assessment | Server timer closes an expired turn | PASS |
| Assessment | Proctoring warnings, device pause count, heartbeat | PASS |
| Assessment | Wrong turn refused, draft saved | PASS |
| Assessment | Recording upload, finalize, assembly and compression (real WebM) | PASS |
| Assessment | Recording playback and download by staff | NOT RUN |
| Assessment | Voice answers | NOT RUN: no transcription service locally |
| Assessment | Coding questions and code execution | NOT RUN: execution is disabled |
| Assessment | Camera and microphone checks in a browser | NOT RUN: no browser run |
| Report | Report, transcript, citations, proctoring report, credit debit | PASS |
| Report | Integrity finding sentences ("Ten answers were contained...") | FAIL fixed |
| V-HINT | Lock settings, Analysis, list, manager decision | PASS |
| V-HINT | Report access consent request and accept, PRISM report PDF | PASS |
| V-HINT | V-HINT Analysis PDF export | NOT RUN: decided, pending |
| Pipeline | Shortlist after a completed assessment from the UI | FAIL fixed |
| Pipeline | Shortlist, interview, offer, joined, candidate emails | PASS |
| Pipeline | Offer while verification is open answered 500 | FAIL fixed |
| BGV | Employment history, portal inquiry, inbound reply matched | PASS |
| BGV | HR initiate, draft, send, employer form, second submit refused | PASS |
| BGV | Employer form did not show the stated title and period | FAIL fixed |
| BGV | The item marked optional was mandatory | FAIL fixed |
| BGV | Recruiter could not decide a per-job request, so the offer stayed blocked | FAIL fixed |
| BGV | Employer asked to confirm compensation that is never stated | FAIL open (2) |
| Billing | Credit purchase (test keys), webhook and duplicate webhook, invoice | PASS |
| Billing | Real payment | NOT RUN: test mode only |
| Support | Thread, reply, resolve | PASS |
| Email | `send_email` crashed after sending and left the row queued | FAIL fixed |
| Email | Bold text rendered a broken style attribute | FAIL fixed |
| Data removal | Candidate deletes their profile; rows, objects, sign-in removed | PASS |

## Tasks

- Scheduled: all 20 entries in `workers/schedule.py` run once, no error.
  `repair_semantic_index` reported `embedding_not_configured`.
- Background: run once through a journey or directly, except
  `execute_coding_submission` and `transcribe_voice_answer` (NOT RUN, services
  above). `verify_code_execution_sandbox` reported `disabled`.
  `parse_bgv_reply` ran, but with no scripted model it raised
  `LLMUnavailableError`, which is its retry path; extraction itself NOT RUN.

## Open findings

1. A job created by an HR Manager can be published only by the company admin:
   a recruiter needs an assignment and nothing creates one. Decided, pending
   (J-10 to J-21).
2. The employer form asks whether stated compensation is accurate and states
   none. Owner decision.
3. A failed outcome suggestion for V-HINT settings shows nothing in the UI.
4. A portal verification inquiry has no Reply-To, so replies depend on the
   inbound relay for the default address.
5. The local development compose has no object storage event, so uploads stay
   pending there. Production wiring is separate.
6. A rejected assessment answer can return raw validation text (the UI sends
   valid shapes).
7. `/candidates/links/{id}/interviews` duplicates the pipeline interview route
   and the frontend does not call it.
