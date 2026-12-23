# Open technical work and debt

**Status:** current. **Reviewed:** 2026-12-23. Eleven owner questions are open: O-J4, O-J5, O-V1, O-V2, O-L1, O-A1, O-A2, O-I1, O-C1, O-C2 and O-C3 (O-J1 to O-J3 were answered on 2026-12-16, W-48, W-49, W-51), from the owner's Join and Stay document of 2026-12-11 (register rows V-53 to V-58). Every other owner question was answered and is recorded in [REGISTER.md](REGISTER.md). The rest of this page lists technical work and debt that no owner answer decides.
**Rule:** an item here is not decided and is never approved. When the work is done, move the outcome to [REGISTER.md](REGISTER.md) or to [../history/RULINGS.md](../history/RULINGS.md) and delete the row here.

## Owner questions

Each is built with the default beside it, and that default is labelled as a default wherever it is described. The default is not an answer.

| ID | Open question | Default built today |
|---|---|---|
| O-J4 | The founder re-measures the cost per report with the added questions before launch. | Not measured. |
| O-J5 | The founder checks the finished product and the sample page against the landing page wording. | Not checked. |
| O-L1 | A lawyer reviews the Privacy and Terms text of 2026-12-21 (W-82) and the additions of 2026-12-22 (W-88), above all the 7-day refund window, the liability cap, the marketing email clause, and the promises the old text made and this one does not (LEGAL_PAGES.md). | Published as the owner wrote it; the 2026-12-22 additions are released on the owner's instruction. |
| O-A1 | May a Recruiter edit the evaluation skills? The owner's matrix marks it L; the older rule says never. | Never. |
| O-A2 | Should a job team member be limited to named candidates or report sections (specification section 7, "Scope")? It has to hold in every list, count, report and PDF. | Not built; the server refuses a scope. |
| O-I1 | Which grade words count as a positive joining or stay prediction, and where do post-joining performance facts come from? | Each company's HR states the words; Quality of Hire is not calculated. |
| O-V1 | V-16 lists "Vivekium Profile" as a retired name for the report. In the product it names something else: the candidate dashboard's evidence panel, which `services/dashboard.py` and its tests keep apart from the report. Rename the panel, and to what? | The panel keeps the name Vivekium Profile. |
| O-V2 | When a candidate withdraws the consent given on the wording of W-96, may the hiring team still view the report? V-13 let the employer view it whatever the consent; the new wording names viewing as well as downloading. | Withdrawal closes viewing and downloading, of the report and of the video. Chosen in the build, not by the owner, who may reverse it (`services/report_access.sharing`). |
| O-C1 | May an invited candidate start the assessment after the job was closed or archived? | No. The start, and every step before it, is refused with a plain sentence; nothing is recorded, video stored before the job stopped is deleted, and no credit is used. An assessment already started can be finished. Chosen in the build, not by the owner, who may reverse it (`services/assessment_paper/delivery.require_open_job`). |
| O-C2 | Does a wholly blank paper that ran out of time use a report? Example: a candidate starts, reads a few questions, answers none, and the 60 minutes end. | Yes. The paper is finished, graded with every question unanswered, and one report is used, as for any finished paper. The other option, no charge for a blank paper, would give the company nothing to pay when a candidate walks away, but the platform would bear the cost of writing the paper, and the company would get either a free report or none. Chosen in the build, not by the owner, who may reverse it (`services/assessment_paper/delivery.finish`). |
| O-C3 | Does an answer count when it arrives after the deadline because the connection was lost? Example: a candidate chooses an answer in minute 58, the connection drops, and it returns in minute 62. | No. The device keeps the answer and sends it, and the server refuses it: only what arrived by the deadline, with 5 seconds for an answer on its way, counts. The other option, accepting a late answer, would mean trusting the time the browser gives, so a candidate could disconnect and gain time. Chosen in the build, not by the owner, who may reverse it (`services/assessment_paper/clock.py`). |

## A. Unresolved technical work

| ID | Open point |
|---|---|
| T-01 | **Job state machine.** The exact database states, allowed transitions, correction and resubmission paths and the migration design for J-17. How the five names map onto the six states in `ck_jobs_lifecycle_state` (J-06). |
| T-03 | **Email (I-20, I-60), built.** Open: whether `noreply@vivekium.com` and `contact@vivekium.com` send successfully in production (the `vivekium.com` identity is in `infra/modules/mail`; no live send is recorded, and SES production access is phase 1 task 1.6); what local development sends without AWS credentials (tests use a fake SES client; a local stack fails visibly rather than falling back); where replies to `contact@vivekium.com` and support notices go (inbound routing). Also the back end for the Book Demo request (L-02). |
| T-04 | **Credit pricing (C-10).** Conversion rates for existing subscribers, treatment of unused plan benefits and rollover credits, customer notification terms, credit price, GST treatment, consumption, expiry and billing transitions. Settled: subscribers keep their paid period and move to credits at their next renewal. Refunds for credits are not yet written (V-24 covers plan refunds). |
| T-05 | **Scoring policy versioning (S-21).** What a policy version stores, and how a historical score is reproduced after the weights change. Recorded so far: each Yukti provenance carries `weights_version` "S-21" (2026-12-14); rows scored under the earlier six-part weights carry none, and nothing recomputes them. |
| T-06 | **Assessment snapshot consistency (J-19).** How concurrent edits to a job are handled and how snapshots stay consistent with them. |
| T-07 | **Remaining security, infrastructure, CI/CD and technical-debt findings:** Q-21 to Q-33 below. |
| T-08 | **Material-change field list (J-13).** Which exact fields of the JD, hiring requirements, Skills and compensation count as material. The rule is settled; the list is not written. |
| T-9 | **Company mailbox go-live (I-58).** Not yet verified with a real mailbox. Needs: a Google Cloud OAuth app (Internal type works for `straftstudio.com` itself without review; any other company needs Google verification, and `gmail.readonly` is a restricted scope that needs the annual third-party security assessment, so a public launch may set `MAILBOX_REQUEST_READ_SCOPE=false` first); a Microsoft Entra multi-tenant app with publisher verification and the five delegated permissions; the OAuth client ids and secrets, `MAILBOX_TOKEN_KEYS` and `MAILBOX_WEBHOOK_TOKEN` in Secrets Manager; a Cloud Pub/Sub topic and push subscription for Gmail. Then the live Gmail and Microsoft 365 tests recorded in `docs/verification/`. |
| T-10 | **Retire the old SES company-sender flow (I-20, spec 2026-09-05).** Company mail now prefers the connected mailbox; the registered-sender screens, routes and the SES fallback under the company name remain for a company with no mailbox, and for background-check and staff mail sent by `pickready.send_email`. Decide whether they are removed outright once every company has a mailbox. |
| T-11 | **Recordings and documents left in storage by earlier account deletions.** Until `021fab1f` (built, release pending) deleting a candidate's account erased the compressed video and missed three things: recording segments (`assessment-raw/`), uploads still open, and spoken answers not yet deleted (`voice-answers/`). Until `a2c9cfee` it also missed the verification documents of V-47 (`bgv-documents/`). Their rows went with the account, so nothing in the database names these files, and only a bucket listing finds them: an object under `assessment-raw/` or `voice-answers/` whose conversation id (the first part of the key) has no row in `assessment_conversations`, or under `bgv-documents/` whose key no row of `candidate_bgv_documents` names. The storage rules delete segments after 30 days and open uploads after one; no rule covers the other two prefixes, although a comment in `services/video/voice.py` says one does. How many files there are is not known. To do after the release: list and count, then delete what no row names, with a record in `docs/verification/` that holds no names. |

## B. Carried over from earlier records, never ruled

These are facts and debt, not owner decisions. Each has the default that applies today.

| ID | Open point | Default today |
|---|---|---|
| Q-20 | A designed logo mark (today a drawn V). | The drawn V. |
| Q-21 | `LLM_KEY_ENCRYPTION_SECRET` is held and granted to no service. | Held. |
| Q-23 | The `impeccable` design tool is unpinned by hash and gates CI. | Unpinned. |
| Q-24 | Inbound reply email is inert on pilot (`INBOUND_EMAIL_DOMAIN` empty); `transcribe_enabled` off until the deploy stage. | Inert, off. |
| Q-26 | Leftovers: `agent_execution_traces` has no writer; `RequestTrace.add_cost` has no caller; the older per-key JD path (`jd_generation`, `jd_generation_system.txt`) survives; column `hm_access_granted` has no model attribute; the request coalescer has four uncalled functions. | Kept. |
| Q-27 | Documentation figures never re-measured: test counts and baselines recorded on 2026-08-29 ([../history/AUDITS.md](../history/AUDITS.md)). | Treat the remaining figures as stale. |
| Q-29 | Never verified (2026-09-17 security pass): the CSP against the Razorpay checkout and the Google sign-in popup; whether any secret still holds `PLACEHOLDER_NOT_CONFIGURED`; rate limits under load. | Unverified. |
| Q-31 | Durable execution for long workflows (brief item W5.2: Lambda durable functions or DBOS). | No ruling; not built. |
| Q-32 | Technical debt from the 2026-09 audits: pilot is single-AZ (`multi_az = false`; must flip before real tenant data); `audit_log` has no index serving the cross-tenant ordered scan; the two JSON-LD payloads are client-rendered; no distributed tracing across dispatch hops; retrieval quality unmeasured (golden set 60 of 300, none human verified); shadow eval, tenant canary and drift watch are designed, not built. | Accepted debt. |
| Q-33 | Two frontend advisories remain after the 2026-10-14 dependency fix: `braces` 3.0.3 (high, no patched version published) and `postcss-selector-parser` 6.1.4 (medium; fixed by a major bump that arrives with a Tailwind 3 upgrade). Neither fails the Security scan. | Open, accepted. |
