# Record: the rebuild kickoff prompt (2026-11-30)

Provenance only, never instructions. The rebuild is released ([../../ARCHITECTURE.md](../../ARCHITECTURE.md)).

**What it was.** A prompt pasted into an agent session to start the serverless rebuild decided on 2026-11-29 and 2026-11-30. It named the approved designs and eight phases: 0 commit the open work, 1 account, 2 Terraform and pipelines, 3 the application on the new architecture, 4 AI, 5 product rules, 6 rehearsal copy, 7 launch.

**Its stop list** (register I-47 and I-54 refer to it). Stop and ask before: applying Terraform to production, deleting anything, changing DNS or mail, accepting terms or subscriptions, pushing to or merging into `main` while it deploys, sending real email or taking payments, and anything that costs money beyond the approved design. I-48 and I-54 replaced it for named periods.

**What replaced it.** [../../engineering/sdlc-automation.md](../../engineering/sdlc-automation.md) for how work is done, [../../architecture/DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md) for delivery, the register for decisions.

**Full text.** `git show 6c681b6f:docs/history/rebuild/rebuild-prompt.md`
