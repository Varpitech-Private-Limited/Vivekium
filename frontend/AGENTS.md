# frontend/AGENTS.md

Scope: `frontend/` (Next.js 16 App Router, TypeScript strict, shadcn/ui, Vitest). Root [AGENTS.md](../AGENTS.md) applies first; this adds the domain pointers.

- Rules: [frontend](../docs/engineering/frontend.md). Design authority: root [DESIGN.md](../DESIGN.md) and [PRODUCT.md](../PRODUCT.md).
- Ask `can(...)`, never the role. The browser decides nothing about grades, ranking or time; no numbers beside an assessment; no em dash.
- `components/ui/` primitives are not hand-edited. `proxy.ts` must name extensionless generated routes.
- Restart the dev container after edits (the Windows bind mount does not deliver file changes).

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
