---
paths:
  - "backend/app/services/{yukti,miti,siddhi,vhint,hiring,rag,tools,agents,evidence,assessment_pipeline,assessment_paper,assessment_conversation,assessment_formats,leadership}/**"
  - "backend/app/services/{assessment_contract,evidence_retrieval,agent_loop,generation_sufficiency,llm_router,skills}.py"
  - "backend/app/prompts/**"
  - "backend/app/config/llm_providers.py"
  - "backend/app/evaluation/**"
---
# AI and hiring intelligence (digest; full rules in docs/engineering/ai-runtime.md)

- Assess against the bound snapshot (`assessment_contract`), never live skill rows. Miti is the sole grader; three statuses: graded, unanswered, not_assessed.
- The model returns words; code decides what they are worth. No number reaches a client. A model failure is "not assessed", never a substitute score.
- Evidence RAG only through `services/evidence_retrieval` and the tool layer; every tool is a bounded read. Miti and Siddhi import neither retrieval nor the index.
- Judges live in `app/evaluation/` only. `unavailable` is never a pass.
- The AI interview (W-106) is the only assessment engine, in `assessment_conversation/`. Code decides the question count, the slot types and the extra turn; a model words a question and confirms a guardrail flag. No coding and no multiple choice. No model rewrites a voice transcript. Yukti scores five parts, 45/15/20/15/5 (S-21); compensation, notice and document readiness are shown as words (`yukti/answers.py`), never scored; provenance records `weights_version`. A suspicious retrieved chunk is quarantined and recorded (A-20) in `rag.retrieval.retrieve_with_record`; never bypass it.
- Bump a prompt's version line; register its builder in `tests/test_ctc_never_in_prompt.py`.
- Models: a task names a tier in `config/model_registry.json`, never a model id (I-43): Luna `gpt-6-luna` (extracts, classifies), Terra `gpt-6.1-terra` (judges, writes), Sol `gpt-6.2-sol` (rubrics, third grade), Astra `gpt-6.3-astra` (offline only); Voyage `voyage-4` (embeddings), called directly (A-32). `gpt-6-terra` in older register rows does not exist at the vendor (I-55).
- Decided and NOT built: the open rows of docs/architecture/AI_DESIGN.md section 2.
