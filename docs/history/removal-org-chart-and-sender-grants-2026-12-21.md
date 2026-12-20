# Removed 2026-12-21: the org chart, Super Admin-only mailboxes, Ctrl K, four sign-in tabs

What: the Hiring Team page's Org chart tab, `GET /companies/me/staff/org-chart`, the "Reports to" field and `services/reporting_lines` (migration 0152's feature); the company-wide mailbox that only a Super Admin could connect, with its typed hiring address, provider detection (`POST /mailboxes/detect`) and the "different account" refusal, and the capabilities `manage_email_senders`, `authorize_email_senders` and `view_email_senders`; the "Search pages Ctrl K" box (`components/quick-jump.tsx`); the Provider and Business dev sign-in tabs (`provider_login`, `bd_login`).

Why: the founder's walkthrough of 2026-12-21 (register W-70 to W-73).

Replaced by: each person's own mailbox (`connect_own_mailbox`), the header search (`GET /search`), the Hiring Team page at `/org/hiring-team`, and one Vivekium Staff sign-in (`staff_login`).

Kept in the database, unread: `users.reports_to_id`, `mailbox_connections.is_default` and the three retired capabilities' rows, for the release still running during a rollout (migration 0155). Code before the change: `git show d4d57a33`.
