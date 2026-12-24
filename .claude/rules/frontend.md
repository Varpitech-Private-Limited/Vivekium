---
paths:
  - "frontend/**/*.{ts,tsx,css,mjs}"
---
# Frontend (digest; full rules in docs/engineering/frontend.md)

- Ask `can(...)` (`lib/permissions.ts`), never the role. The read-only sentence comes only from `components/permission-notice.tsx`.
- The browser decides nothing about grades, ranking or time. Show server words and sentences verbatim. No numbers beside an assessment.
- No em dash. Recruiter vocabulary: JD, Skills, AI Match, Tatva Assessment, V-HINT Analysis, Proctoring Report.
- Light only, no dark theme (W-104). Ink fills and structure, grey pale fills, violet only as the accent (W-105); teal only the "Confirmed" label; tokens, never hex. Outfit headings, Figtree text, no serif. Buttons 12px, cards 20px. Design authority: root `DESIGN.md`.
- `proxy.ts` must name extensionless generated routes. The Run button and test results of code answers belong to assessments started before the paper (W-91); do not extend them.
- Do not hand-edit `components/ui/` primitives.
