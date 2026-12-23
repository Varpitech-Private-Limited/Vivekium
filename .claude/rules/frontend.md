---
paths:
  - "frontend/**/*.{ts,tsx,css,mjs}"
---
# Frontend (digest; full rules in docs/engineering/frontend.md)

- Ask `can(...)` (`lib/permissions.ts`), never the role. The read-only sentence comes only from `components/permission-notice.tsx`.
- The browser decides nothing about grades, ranking or time. Show server words and sentences verbatim. No numbers beside an assessment.
- No em dash. Recruiter vocabulary: JD, Skills, AI Match, Tatva Assessment, V-HINT Analysis, Proctoring Report.
- Navy is structure, teal is evidence; teal text on white is `teal-700`; text is never grey; no two-hue gradient. Dark mode is black (`#000000`) with `#FFFFFF` text and white primary buttons, not a navy canvas. Design authority: root `DESIGN.md`.
- `proxy.ts` must name extensionless generated routes. The Run button and test results of code answers belong to assessments started before the paper (W-91); do not extend them.
- Do not hand-edit `components/ui/` primitives.
