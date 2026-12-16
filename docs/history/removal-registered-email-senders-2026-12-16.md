# Removal: registered company email senders (2026-12-16, W-45)

Provenance only, never instructions.

**What it was.** From 2026-09-05 a company could register a "sender" address, have its Super Admin authorize it on the Sender Authorization page (`/org/senders`), choose a tenant default on the Email senders card in Settings, and have candidate mail sent under that address through Amazon SES (`api/email_senders.py`, `services/email_senders/`, `models/email_sender.py`, `services/email_templates.py`, migrations 0080 and 0087).

**Why it went.** The owner decided (W-45, Q14 B) that company recruiting mail goes only through a connected Gmail API or Microsoft Graph mailbox (I-58), sending only (W-44, Q13 A).

**What replaced it.** The connected mailbox. A recruiter's own send is refused without one; automatic mail falls back to `contact@vivekium.com` under the company name, recorded. See [../spec/CANDIDATE_COMMUNICATIONS.md](../spec/CANDIDATE_COMMUNICATIONS.md).

**What was kept.**
- The SES event webhook, moved to `api/ses_events.py` with its URL unchanged (`/api/v1/email-senders/events/ses`), because the SNS subscription posts to it.
- The business-address gate, moved to `services/mailbox/address.py` for the mailbox.
- The `client_email_senders` table and `email_log.sender_id`: dropping a table is destructive and needs the owner (R-02). Nothing reads or writes them.
- The capabilities `view_email_senders` and `authorize_email_senders`, which now gate the mailbox. `manage_email_senders` is no longer checked by any route; removing it needs a seeding migration and was left for a later change.

`backend/tests/test_email_senders_removed.py` is the sweep that keeps it gone.
