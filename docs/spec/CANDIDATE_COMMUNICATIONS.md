# Candidate identity and communications

**Status:** current. **Reviewed:** 2026-10-14. Normative for the surfaces it names; ranks with [HIRING_WORKFLOW.md](HIRING_WORKFLOW.md), below the RBAC Specification and the Runbook, above the PRD and the ESD. Where the two touch (the sourced stage, the Updates feed), the workflow governs the sequence and this document governs who the candidate is and how words reach them. Written 2026-09-24 for the Vivekium release.

**Built (registers I-20 and I-60):** platform email goes through the Google Workspace SMTP relay first and Amazon SES as failover ([../architecture/EMAIL_DELIVERY.md](../architecture/EMAIL_DELIVERY.md)). Which From an email carries is decided in one place, `services/email_sender_resolution`:

| Mail | From | Display name |
|---|---|---|
| Security codes and the account notice | `noreply@vivekium.com` | Vivekium |
| Mail sent on a company's behalf when the company has a connected mailbox (I-58, W-45) | the connected Gmail or Microsoft 365 mailbox, sent through the provider's API | the mailbox's own name |
| Automatic mail on a company's behalf when it has NO connected mailbox (application confirmation, assessment invitation, pipeline transition emails, databank invitation, background-verification requests, report and message notices, staff invitations) | `contact@vivekium.com` | "<company> via Vivekium" |
| Every other platform email (customer invitation, credit notices, departmental inquiry, account-deletion confirmation, consent notices) | `contact@vivekium.com` | Vivekium |

**Mail a person writes leaves through their own mailbox (W-70, owner 2026-12-21).** The composer (`POST /api/v1/emails/send`: shortlist, rejected, hold) stamps the sender's own connected mailbox; a person with none sends from the platform address under the company name (the recorded fallback below). Automatic mail, which no person sent, always takes the fallback. The old "register a sender" feature (SES under a company address, the Sender Authorization page and the Email senders card) was removed on 2026-12-16 (W-45). Its table `client_email_senders` and the column `email_log.sender_id` are left in the schema, unread and unwritten, until the owner approves dropping them (R-02). Connecting a mailbox needs the Google and Microsoft OAuth app credentials, which are not configured yet (owner task); until they are, everyone is on the fallback.

The company-name fallback is never silent: `email_log.from_source` is `platform_fallback` (`company_mailbox`, `platform` and `security` are the other values written now; `company_sender` appears only on rows sent before 2026-12-16, with `from_email` beside it, migration 0140), the delivery audit row carries the same two fields, and each fallback logs `email.sender_fallback tenant_id=...`. Reply-To is unchanged: a conversation's own reply address when the email belongs to a thread, else none, so a reply goes to the From. The platform addresses must be on `vivekium.com` or the process refuses to boot (`PLATFORM_SENDER_EMAIL`, `PLATFORM_SECURITY_SENDER_EMAIL`). Tests use fake providers. Unresolved: no live send through either provider is recorded in `docs/verification/`, and what `manjunath@vivekium.com` receives (T-03).

---

## 0. What "email" means in this product

When a screen, a document or a person says a candidate or a recruiter was
"emailed", it means exactly two things and nothing else:

1. **Outbound email**, sent by the backend through the one deployment
   provider (register I-60), recorded row by row in
   `email_log` with the copy actually sent.
2. **In-portal threads** (`conversations`, `conversation_messages`), which a
   candidate reads under Messages and a recruiter reads on the candidate's
   case panel.

**There is no inbox synchronisation.** Vivekium never reads a Gmail, Outlook
or corporate mailbox, never imports a sent folder and never mirrors a
recruiter's personal correspondence. A reply reaches the product only through
the reply address of section 5, and only where inbound mail is enabled. Copy
that says "Gmail" to mean "email" is wrong on its face: no Gmail mailbox is
involved in sending.

---

## 1. Identity: one person, one candidate record

A signed-in candidate is a `users` row with `role = candidate`. Their
candidate record is the `candidates` row whose `user_id` is theirs.

| Question | Answer | Where |
|---|---|---|
| Which record is this request's? | The row with `candidates.user_id = users.id`. Nothing else, ever. | `services/candidate_identity.resolve_candidate_id`, `require_candidate` |
| When is an email address matched? | At SIGN-IN only, and only when Firebase reports the address verified and it is the account's own (`proves_address`). An identity that now carries another address still opens the account it is bound to, and links and moves nothing. | `candidate_identity.link_on_sign_in` |
| Which record does a verified sign-in link? | The OLDEST unlinked record with that address, compared case-insensitively. Audited `candidate_linked`. | same |
| What does an unverified sign-in get? | A record of its own. It links nothing, because it proved nothing about the address. | same |
| How many records may one user own? | One. `uq_candidates_user_id` (unique where set), migration 0120. | database |
| Can a company address be invited as a candidate? | Not when it is an active, proven seat on the inviting company's own team (and nobody already applies under it). Another company's accounts are never consulted or revealed; the candidate sign-in tells the person their address is a company account, naming no company. | `candidate_identity.company_account_email`, `api/auth.py` |
| Which record does an upload attach to? | The signed-in record first, then the oldest, case-insensitively. | `candidate_identity.find_canonical_by_email` |

**There is no request-time email fallback.** A resolver that matches
`email = users.email` at request time hands a password sign-up that typed
somebody else's address the record a recruiter sourced for that somebody.

**Records are never merged; one company's rows move.** A company cannot see the
record of a person it has no application from, so its upload makes a second,
unlinked record for the same address. `candidate_identity.move_company_rows`
moves what that ONE company holds (applications, the resumes they use, message
threads, mail, updates and the search text cut from them) to the account's
record, each application audited `candidate_link_rehomed`:

- at every VERIFIED sign-in, for every company;
- when the holder of a company's signed invitation opens it, for that company
  only, whether or not Firebase verified the address, and also when the person
  was signed in all along;
- when an applicant whose open session proves the address (never the mark an
  earlier sign-in left) applies to a job that holds a `sourced` link, which
  then moves `sourced -> applied` through `hiring_pipeline.apply_transition`.

A record nobody signs in to is deleted at the move once nothing of any company
is on it. One another company still uses stays. What an earlier move left
behind is erased with the account (`erasure.left_behind`).

**One person, two applications on one job.** Opening a valid invitation never
answers "gone" to its rightful holder. When the person also applied on their
own, and that application was never invited, the invited one is kept with the
answers they gave and the other is removed (`candidate_applications_joined`).
The other is never removed when the invitation has ended (rejected or
archived), or when it holds anything a person wrote: a remark, an answer about
keeping records, or any table not known to be written by the system.
When their own went further, it is the one that opens. Signing in alone joins
nothing: a job the account is already on keeps both. Twenty-odd tables
reference `candidates.id`, so a bulk merge on live data is erasure-grade risk.

**What a company sees.** A record a company uploaded is shown to that company
alone. When a second company has an application on it, the record becomes the
person's (`open_to_company`): it carries the name the person gave, and a phone
number only when it is the person's own, so nothing one company typed reaches
another. Resumes stay visible to the company that uploaded them only.

**One candidate, one account (owner 2026-12-31, section 11).** One email, one
mobile number, one account. `services/candidate_signup.check` decides before a
candidate `users` row exists, for Firebase and for the public demo:

- **From an invitation the email is the invited one.** The page fills it in and
  locks it; the exchange carries the signed token (`invite`) and refuses any
  other address, password or Google. The token of a link whose application now
  has another address makes no account.
- **The mobile number is required.** Create your account asks for it; a Google
  sign-in, on Login, Create your account or an application page, is asked next.
  Until then the exchange answers `step: "mobile"`: no row and no cookies.
  Nothing is sent to the number, and nobody is asked to prove it.
- **One form for comparison:** `phone_numbers.canonical_mobile`. +91 98765
  43210, 098765 43210 and 9876543210 are one number; another country's `+`
  number stays as it is. Kept in `users.candidate_mobile`, unique among
  candidates (`uq_users_candidate_mobile`, migration 0183).
- **An email or a number that already has an account** makes no second one:
  "You already have a Vivekium account. Please log in with your first email."
  The address is never shown. The page removes the Firebase user it just made,
  or signs an older one out.
- **A number that differs from the resume's** (the invited application's, or
  the record a verified address is about to claim) is questioned once: "Is this
  number correct?" (`step: "confirm_mobile"`). The resume's number is never
  shown. No question when the resume has none.
- **The email cannot be changed** by the candidate, a company or the staff
  console. A candidate who needs help writes to contact@vivekium.com. The
  mobile number can be changed in Settings, under the same rule, and not cleared.
- **Accounts from before 2026-12-31** are not blocked and not asked. The
  migration gave each readable number to the oldest account that held it.

The number belongs to the account: it is in the candidate's data copy, goes
with the account, and is never put on the candidate record a company reads.

**From the email to the interview (owner 2026-12-31, section 10).** The one
button, "Start your conversation", opens the signed invitation. Signed out, it
goes to Login, Candidate side, with the email filled in from the resolver's
answer and never from a URL; signing in or creating an account returns to the
invitation, which opens that job's assessment. When the account's record is not
the one the company invited (a password account Firebase has not verified),
that company's applications move to it (`candidate_identity.claim_invited_link`,
audited `candidate_link_rehomed`): holding the mailed link is the proof of the
address. A link sent to an address the hiring team has since corrected fills in
nothing, makes no account and opens nothing (`address_replaced`). So the company's email log and messages show the link without its token.

**Sign-in is Google or email and password for a candidate.** Phone sign-in is
removed (owner ruling); `users.phone` survives as contact data.

---

## 2. Sessions: the idle deadline moves for a person, never for a timer

- A session is the short-lived store record in `services/auth_sessions`; every auth cookie
  is a browser-session cookie (no Max-Age, no Expires). The access JWT expires
  after fifteen minutes and is refreshed; the SESSION ends after thirty
  minutes without real activity, or when the browser closes.
- **Only a request carrying `X-User-Activity: 1` renews the thirty minutes.**
  The browser sends it only within five seconds of a real pointer, key or
  touch event (`frontend/lib/user-activity.ts`). A polling tab, a background
  refetch and a socket never renew it.
- A socket checks the session (a `sid` is required, the store is asked, a
  store outage refuses) and never renews it.
- Signing in is activity. A session store that cannot answer is 503, never a fail-open check.

The consequence is deliberate: somebody who reads a page for thirty minutes
without touching it is signed out. Typing and clicking in an assessment count.

---

## 3. Applying

There is ONE application form, used by the in-portal New Jobs dialog and by
the public `/apply/{job}` page.

- **Fields:** a resume (the main resume reused, or a new upload) and the six
  mandatory validation fields of `services/application_validation.py`.
  Nothing else. The 40-aspect questionnaire, the mandatory Age and Gender, and
  the full-name and city fields are gone, and nothing wrote anything anybody
  read (`candidates.age` and `gender` had no reader).
- **Applying never touches consent.** The databank consent is changed only on
  the consent surfaces; an application that rewrote it could revoke a consent
  given elsewhere without the candidate noticing.
- **Applying never starts an assessment.** The confirmation is "Application
  submitted" with a link to the application. An assessment exists only when a
  recruiter invites (`select-candidates`), because the
  `assessment_conversations` row IS the invitation.
- **`application_source` is `direct` or `external_link`** (`sourced` survives
  only on historical rows). A person who applied through a shared link is an
  APPLICANT: `source_type` is `applied`, never `sourced`.
- **Already applied is said before any field is shown**, on the New Jobs board
  and in the dialog. A recruiter's databank entry (`status = sourced`) is not
  an application and is never listed under Applied Jobs.
- Retired with the form: `GET/POST /portal/outreach/{token}`,
  `POST /verification/outreach` and the outreach token helpers.

---

## 4. Messages

- **The database is the record; the socket is a notification.** Unchanged
  from 2026-09-12.
- **Unread is per candidate**, a forward-only watermark
  (`conversations.candidate_last_read_at`). The candidate nav badges Messages
  with the unread count; opening a thread marks it read.
- **"Load earlier" pages backwards** with `?before=`; nothing caps a thread at
  its last fifty messages.
- **A retry is the same message.** The client token belongs to the DRAFT: kept
  across failed attempts, rotated after a confirmed send or an edit to the
  text (`frontend/lib/composer-token.ts` on the recruiter side). Minting a
  token per click turned a send whose response was lost into two messages.
- **A candidate is told when a recruiter writes**, by an Updates feed row and a
  `message_notification` email (`pickready.notify_candidate_of_message`,
  dispatched after commit). Fixed deterministic copy, no model. Debounced: a
  burst of messages inside `candidate_message_notify_debounce_minutes` is one
  email, and a message the candidate has already read sends none.
- **A thread with no message is not shown** to either side.
- **A BGV thread stays refused** to chat sends and invisible to the candidate
  it concerns (unchanged from 2026-09-12).

---

## 5. Reply threading

Every recruiter-sent candidate email and every message notification carries
`Reply-To: conversations+<thread token>@<inbound domain>`. The inbound webhook
reads the token from the ADDRESS, never from a subject line (unchanged rule),
and posts the reply into the thread:

- a `candidate` thread records the reply as the CANDIDATE, `channel = email`,
  with the sending address shown to the recruiter, so a reply from a different
  address is visible rather than silent;
- the quoted history below the reply (`On ... wrote:`, `-----Original
  Message-----`, a trailing `>` block) is cut, and an empty result keeps the
  original text rather than posting nothing;
- a `bgv` thread is unchanged: the employer's reply, and no inferred verdict.

**Automatic emails (application confirmation) keep today's
Reply-To**, because a reply to an email no human sent would land in a thread
nobody is watching. ASSUMPTION, owner visible.

**Inert on pilot.** The pilot region is not an SES receiving region, so
`INBOUND_EMAIL_DOMAIN` is empty there, no reply address is minted and a reply
reaches the sending mailbox instead. The code ships and is tested; making it
live is an owner infrastructure decision (a receipt rule in a receiving region
and MX on the reply subdomain). **Do not describe candidate reply threading as
working in production until that is done and observed.**

---

## 6. Outbound email: one writer, a mailbox, no duplicates

- **`services/email_outbox.queue_candidate_email` is the one writer** of a
  candidate-facing `email_log` row, for the recruiter's composer, the
  lifecycle transition emails, the databank invitation and the automatic
  emails alike. It dispatches the send after commit.
- **Every row carries the tenant's connected mailbox** (`mailbox_connection_id`),
  or NULL, meaning the recorded platform fallback of the table at the top.
  There is no sender to choose (W-45). The composer's own send is refused
  without a mailbox (see the top of this document).
- **A send is claimed atomically** (`queued -> processing`), so two
  deliveries of one dispatch send one email. A row stuck in `processing` is
  logged and counted, NEVER resent: the send may have happened, and a
  duplicate email is worse than a late alarm. Rows left `queued` by a lost
  dispatch are re-dispatched by `pickready.reconcile_queued_emails`.
- **The assessment email is sent once per candidate per job** (build document
  2026-12-27, section 10), under the unique key
  `assessment_invitation:<link>`. There is no reminder, and nobody composes it
  by hand (`lifecycle_email.NOT_COMPOSED`, refused by `/emails/draft` and
  `/emails/send`). An email that was not delivered (bounced, complaint,
  failed, or not accepted 30 minutes after it was queued) can be sent again
  by the company, and one sent to a wrong address, delivered or not, can be
  sent to the corrected one until the candidate has an account (change
  document 2026-12-31, section 11). Either goes at most once in 10 minutes,
  each send under its own key (`assessment_invitations.resend_invitation`,
  owner 2026-12-30), under the first send's stage and job conditions. In the
  same transaction every earlier `queued` row, and any stuck in `processing`
  past 30 minutes, is marked failed ("superseded by a later send") so `claim`
  can never take it; one still being sent refuses the send again. A row stuck
  in `processing` is never resent by the system itself.

---

## 7. Leaving: Delete My Profile and the Firebase identity

- Delete My Profile erases the candidate's rows (`cascade_erasure`) and, in
  the SAME transaction, deletes their Firebase identity. If the identity
  cannot be deleted the request answers 503 and NOTHING is deleted; a person
  asked to leave and must not be left half gone.
- **A shared identity is kept**: when the same address is also a staff login,
  deleting the Firebase account would lock that staff member out, so the
  identity stays and the response says so.
- The browser signs out of Firebase before it leaves the page.
- **A consent or dormancy warning is recorded only after it went out**
  (W-46): the nightly sweep sends each letter itself and writes the warning
  stamp (and the renewal token) only when the transport accepted it. A
  refused send leaves the person un-warned, is audited by the send path and
  counted as `unsent` in the sweep's log, and the next sweep tries again.
  The deletion stages read those stamps, and automatic deletion is off.
- **The inactivity erasure run by a worker keeps the Firebase identity, by
  design**: workers hold no Firebase key, and a person who never asked to
  leave keeps the door back.

---

## 8. The recruiter's side

- **One place per candidate for follow-up work**: the candidate case panel
  (`components/candidate-case-panel.tsx`) carries Messages, Background
  verification and Projects. It is the only mount of the BGV verification
  panel, which the offer gate depends on.
- **Deleted, not hidden**: the unlinked `/org/review` screen, the
  `/org/templates` builder, their components, and the two routes that moved a
  pipeline status without `apply_transition`
  (`POST /candidates/links/{id}/decision` and `/status`). Every status change
  goes through the one chokepoint and its offer gate, feed row and email.
- **A closed job's assessment records** are explained on the job page by the
  retention panel (`components/assessment-retention-panel.tsx`): the server's
  own sentence, the deletion date, and for a holder of
  `retrieve_disputed_assessment` the dispute path (open with a stated reason,
  close). Dates only; no count and no candidate detail. The dispute never
  extends the thirty days.

---

## 9. What is NOT true yet

- Candidate reply threading does not work on pilot (section 5).
- `/companies/me/email-templates` lost its last screen with the templates builder; whether it is still declared in `tests/test_route_callers.py` is not re-checked here. (The `/outreach` routes were deleted on 2026-12-21, section 10.)
- No live send of the rewritten copy is recorded in `docs/verification/`.

## 10. Email copy (owner, 2026-12-21 and 2026-12-26)

Candidates could tell the emails were generated: a shortlist praised the
candidate's "agentic AI" experience and a rejection said that experience was
"not as expected". So no model writes or personalises any candidate email.
On 2026-12-26 the owner extended this to every email the platform sends
(W-113, released 2026-12-26):
fixed, formal corporate copy, never personalised.

- **Fixed, reviewed templates.** The application emails are
  `services/lifecycle_email.TEMPLATES`; the rest (interview invitation, BGV
  notices to the candidate, consent and deletion letters, invitations, billing
  and support notices) are `services/email_render.DEFAULT_TEMPLATES`; security
  codes are `services/security_email.TEMPLATES`; the recruiter's message
  notice is `candidate_message_notifications.compose_email`; the BGV request to
  a previous employer is `bgv_agent.deterministic_body`. Only the name, the role, the
  company, links and dates are filled in. A template has no slot that could
  carry a skill, a remark or a grade.
- **The rules.** No praise, no skill names, no evaluation content, no grades,
  no numbers about the candidate, no em dash, no exclamation marks. A decision
  email (shortlist, rejection, hold, offer, closed role) is the decision, what
  happens next and the candidate portal link, within 120 words; others within
  150. The assessment invitation has one link, drawn as the button "Start your
  conversation". A rejection thanks the candidate, says "After careful consideration, we
  will not be moving forward with your application.", wishes them well, and
  gives no reason. Subjects are specific and under 70 characters.
- **Formal form (W-113).** Every email opens "Dear <name>," ("Dear Sir or
  Madam," when there is no name; "Dear Hiring Team," for a company notice with
  no named person) and closes "Kind regards," followed by the recruiter's name
  and the company when the recruiter is known, else "<Company> Hiring Team",
  or Vivekium for Vivekium's own notices. No casual word ("Hi", "Hello",
  "Hey", "Cheers", "Great news", "awesome", "excited") and no exclamation mark.
- **Assessment wording (W-106).** No candidate email describes how the
  assessment is sat: it never mentions a camera, a video, a recording, a
  paper, a number of questions or a time per question. The invitation links
  to the assessment page, where the terms and the consent screen say what the
  AI interview is. Read against `email_render.DEFAULT_TEMPLATES` and
  `lifecycle_email.TEMPLATES` on 2026-12-25: none of these words appears.
- **The composer.** "Standard email" prepares the template per candidate
  (`POST /emails/draft`); the recruiter may edit it. "Write it myself" sends the
  recruiter's own text as written. There is no AI draft.
- **One HTML layout** (`email_render.text_to_html`): the company name as a text
  header, the body, and a footer "Sent by Vivekium on behalf of <Company>"
  (or "Sent by Vivekium" for Vivekium's own notices). The plain-text part is
  sent beside it.
- **Enforced** by `tests/test_candidate_email_copy.py` (renders every template
  with sample data: banned evaluation phrases, job skill names, digits outside
  links and dates, word budgets, subject length, company name, portal link,
  sign-off, the walk section 14 banned words, and for every template the
  "Dear" opening, the "Kind regards," close and the casual-word ban) and
  `tests/test_banned_words_lint.py`.
- **Removed:** the model path in `lifecycle_email` and its thirteen prompts,
  the strengths prose fed to it, and `/api/v1/outreach` with
  `services/outreach_content` (no screen called it; its "next round" email was
  a model praising evidenced skills). Sweep:
  `tests/test_generated_candidate_email_removed.py`. On 2026-12-26 (W-113) the
  model-written BGV request to a previous employer's HR and the
  `email_composition` task type went too: the request is the fixed template,
  which a recruiter may still edit before sending. The same test asserts that
  no email-writing module calls a model.

## Company mail through each person's own mailbox (I-58, W-70; not yet verified live)

Every company user connects, reconnects and disconnects their OWN mailbox in Settings, Your mailbox (`connect_own_mailbox`, every company role, migration 0155). They choose Google (Workspace or Gmail) or Microsoft (365 or Outlook) and sign in there as themselves; nothing is typed, so the mailbox is the account the provider returns and there is no account mismatch to refuse. The callback checks that the encrypted state was minted for this person, tenant and provider, that the address is on the company's domain, and that send permission and offline access were granted; it seals the refresh token. The connection belongs to that person (`connected_by`): one live connection each (connecting another address disconnects their old one), a shared address another colleague connected is refused rather than taken over, and listing or disconnecting another person's mailbox, in the company or outside it, is a 404.

- **Sending.** `email_outbox` stamps `email_log.mailbox_connection_id` with the sender's own connection at queue time (`mailbox_service.sending_connection(tenant, sent_by)`); `pickready.send_lifecycle_email` re-loads the connection at send time (same tenant, `active`) and sends through `services/mailbox/outbound`. The message appears in the mailbox's own Sent folder. No From field exists in the contract, so an arbitrary sender cannot be requested. `email_log.transport` is `gmail` or `graph`, `from_source` is `company_mailbox`.
- **Failures.** Revoked or expired consent marks the connection `needs_reauth`, fails the email as `mailbox_reauth_required`, and reconnecting re-queues those emails from the last 24 hours. Rate limits and 5xx are retried by the task runtime; refusals of one message are terminal for that email.
- **Replies.** Gmail `users.watch` through Pub/Sub and Graph change notifications hit `/api/v1/webhooks/gmail` and `/graph` (a shared URL token), which only queue `pickready.mailbox_push`; the sync re-reads from a stored cursor (Gmail history id, Graph delta link), writes `mailbox_messages` once per provider message, and matches a reply by our `X-Vivekium-Ref` header, then provider thread id, then the In-Reply-To chain, always within that one mailbox. A match is posted into the candidate's conversation as an email message. `pickready.reconcile_mailboxes` re-reads every mailbox nightly and renews subscriptions. Mail that matches nothing we sent is never stored.
- **Platform mail is separate.** Security codes, verification, reminders and announcements use the platform service (`services/security_email`, `services/platform_email`); `tests/test_mailbox_core.py` fails if those modules or any other platform mail module import the mailbox package.

A reply is filed as the candidate's only if the receiving provider did not mark it as spam and its authentication result proves the From domain (DMARC pass, or with no DMARC verdict an SPF or DKIM pass for that domain). Otherwise it stays in the company's mailbox only.
