"""Company mailboxes: mail sent AS a company, through the company's own
Google Workspace or Microsoft 365 account (register I-20, amended 2026-12-14).

Two separate email systems, never mixed:

* PLATFORM mail (security codes, receipts, invitations to Vivekium itself) is
  Vivekium writing to a person. It leaves over Amazon SES from a Vivekium
  address (`services/email_sender_resolution`) and never touches this package.
* COMPANY mail (shortlisting, interview and assessment invitations, status
  updates, replies) is the company writing to its candidates. It leaves from
  the sending person's own connected mailbox (each company user connects
  their own, owner 2026-12-21, W-70), through the provider's own API, and
  lands in that mailbox's Sent folder; a person with none sends from the
  platform address. No DNS, DKIM, SPF or AWS step exists: OAuth consent by
  the mailbox's owner is the only step.

`base` is the provider contract, `providers/` holds one module per provider
(Gmail, Microsoft Graph), `crypto` seals the refresh tokens, and `service`
is the one place the rest of the application sends or syncs through.
"""
