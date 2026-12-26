# Removal: generated candidate email (2026-12-21)

Owner walkthrough of 2026-12-21: candidates could tell the emails were generated. A shortlist praised the candidate's agentic AI experience; a rejection said that experience was not as expected.

Removed:

- The model path in `services/lifecycle_email` (bounded loop, sufficiency gate, deterministic fallback) and the thirteen `app/prompts/email_*.txt` prompts. Every lifecycle email is now a fixed template.
- `api/emails._strengths_prose`, `yukti.projection.strengths_for_prompt` and `skill_list_phrase`, and the lifecycle and outreach parts of `services/generation_sufficiency`.
- `/api/v1/outreach` (preview, send, status), `services/outreach_content`, `schemas/outreach` and the `outreach_email_system` and `email_generation` prompts. No screen called the routes.
- The seeded tenant `staff_invite` row (`api/companies._ensure_invite_template`): its editor was deleted earlier, so the row only froze old copy over the default.

Kept on 2026-12-21: the `email_composition` task type (the BGV Agent's HR request, reviewed by a recruiter) and the `outreach_direct` pass-through template name (the skills reminder, and existing tenant rows).

Removed on 2026-12-26 (owner, W-113: every platform email is fixed, formal corporate copy): the model path of the BGV verification request (`bgv_agent.draft_verification_email`, `verify_grounding`, `FactBlock.as_prompt_block`), the `bgv_verification_request` prompt, `generation_sufficiency.verification_email_state` and its empty-state copy, the `bgv_verification_email_body` output schema, the attack-suite adapter and the `email_composition` task type (its last caller). The request is `bgv_agent.deterministic_body`. Original: `git show fa30db1e:backend/app/services/bgv_agent.py`.

Current behaviour: [../spec/CANDIDATE_COMMUNICATIONS.md](../spec/CANDIDATE_COMMUNICATIONS.md) section 10. Sweep: `backend/tests/test_generated_candidate_email_removed.py`.
