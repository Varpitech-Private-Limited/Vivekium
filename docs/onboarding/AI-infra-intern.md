# How AI works inside Vivekium: a guide for interns

**Status:** onboarding guide. **Written:** 2026-12-24, from the code on branch `fix/site-match-html`. **Audience:** a new intern who knows the product but not its AI.

This guide is evidence first. Every claim names a file and a function. Every count comes from a command that was run on the working tree; the command is given where it matters. Where the documents and the code disagree, both are named. Anything decided but not built is marked **decided, pending**.

Rules for this guide come from [CLAUDE.md](../../CLAUDE.md), [the AI rules](../engineering/ai-runtime.md), [the AI runtime](../architecture/AI_RUNTIME.md) and [the register](../decisions/REGISTER.md). If this page and those disagree, they win.

---

## 1. Read this first: five facts

1. **The models are OpenAI and Voyage, called directly. Not Amazon Bedrock.** Bedrock was the plan on 2026-11-29. The owner reversed it on 2026-12-08 (register A-32, "final"). The code has no Bedrock call: `grep -rni bedrock backend/app` finds nothing. If someone tells you "LLMs on Bedrock", that is the old plan.
2. **There are exactly three model ids.** `gpt-6.1-terra` judges and writes. `gpt-6-luna` extracts and classifies. `voyage-4` makes every embedding. They live in one file, `backend/app/config/llm_providers.py` (`MODEL_TERRA`, `MODEL_LUNA`, `EMBEDDING_MODEL`). A test greps the code for any other model id (`tests/test_llm_task_routing.py`).
3. **The model returns words. Code decides what they are worth.** Points, caps and grades are arithmetic in code. No number reaches a client.
4. **A paper is graded by code, not by a model.** Since 2026-12-24 (W-89) a new Tatva Assessment is a timed paper of choices and up to two coding answers. Only a coding answer is read by a model.
5. **Nothing yet proves that a chosen candidate was a good hire.** There is no outcome loop. Section 11 explains this honestly.

---

## 2. The words you will hear

| Word | What it means in the code |
|---|---|
| **Sutra** | The agent that drafts Skills from a job description and writes the hidden assessment context. `services/hiring/sutra.py` |
| **Yukti** | AI Match. Reads each resume against the saved Skills and produces one rank key. `services/yukti/` |
| **Vaada** | Writes the assessment paper: questions, answer keys, what each option shows. `services/assessment_paper/` |
| **Miti** | The only grading authority. `services/miti/` |
| **Siddhi** | Composes reports and enforces citations. `services/siddhi/` |
| **V-HINT** | The final, immutable analysis. Written by `services/vhint/` from Miti's grades |
| **Contract snapshot** | The frozen copy of a job's Skills that a candidate is assessed against. `services/assessment_contract.py` |
| **Router** | The one door to the model vendor. `services/llm_router.py` |
| **Task** | A background job declared with `@task(...)` in `backend/app/workers/` |
| **Degraded** | A step that could not run fully, and says so in a record |

---

## 3. The whole system, end to end

### Diagram 1: the overall system

```mermaid
flowchart TD
    C["Candidate applies<br/>resume upload"] --> API["API Lambda<br/>backend/app/api"]
    R["Recruiter saves Skills<br/>and publishes job"] --> API
    API -->|"dispatch_after_commit"| Q["SQS queues<br/>waiting-person, mail, bulk,<br/>scoring, data-duties"]
    Q --> W["worker Lambda 120 s"]
    Q --> WL["worker-long Lambda 900 s"]
    Q --> F["Fargate task<br/>video only"]
    WL --> PARSE["parse_resume<br/>gpt-6-luna + voyage-4"]
    PARSE --> IDX["index_document<br/>context_chunks"]
    PARSE --> YUK["Yukti AI Match<br/>gpt-6.1-terra"]
    W --> SUT["Sutra skills draft<br/>gpt-6.1-terra"]
    WL --> GEN["Vaada writes paper<br/>gpt-6.1-terra, blind check"]
    GEN --> PAPER["Candidate sits paper<br/>60 minutes, server clock"]
    PAPER --> GRADE["Miti grades by code<br/>coding review by model"]
    GRADE --> PROC["Proctoring report<br/>code only"]
    GRADE --> VH["V-HINT Analysis<br/>code grades, model prose"]
    PROC --> VH
    VH --> DB[("Aurora PostgreSQL + pgvector<br/>row-level security")]
    YUK --> DB
    DB --> UI["Recruiter sees words<br/>never numbers"]
```

**Walkthrough.**

1. A candidate uploads a resume. A recruiter saves Skills and publishes the job. Both reach the API Lambda (`docs/ARCHITECTURE.md`).
2. The API never does slow work inline. It writes a row and sends a message after the commit (`workers/dispatch.py`, `dispatch_after_commit`).
3. SQS carries the message to one of three runners. `worker` has 120 s. `worker-long` has 900 s. One Fargate task handles video only (`infra/modules/functions/main.tf`; `process_assessment_video` is `container=True`).
4. `pickready.parse_resume` extracts fields with `gpt-6-luna` and embeds the resume with `voyage-4` (`services/resume_parsing.py`, `extract_structured_fields`).
5. Parsing dispatches two more tasks: `pickready.index_document` (chunks for evidence search) and `pickready.yukti_score_profile` (AI Match).
6. When the candidate is invited, `pickready.generate_candidate_questions` writes a personal paper (`services/assessment_paper/generation.py`).
7. The candidate sits the paper. The server holds the 60 minute clock (`assessment_paper/clock.py`, `PAPER_MINUTES = 60`).
8. Miti grades by code (`services/miti/paper.py`). A coding answer is reviewed by a model first (`assessment_paper/coding_review.py`, `review`).
9. The proctoring report is written by code (`services/proctoring/report.py`). No model reads proctoring.
10. V-HINT waits for both reports, then writes the analysis (`services/vhint/gate.py`, `blocked_by`; `vhint/generation.py`, `generate`).
11. Everything is stored in PostgreSQL under row-level security. The recruiter sees words, never scores.

### Diagram 2: one candidate's journey as a timeline

```mermaid
sequenceDiagram
    participant Cand as Candidate
    participant API as API Lambda
    participant Q as SQS
    participant WK as Workers
    participant LLM as OpenAI and Voyage
    participant DB as PostgreSQL
    Cand->>API: Upload resume
    API->>DB: Save profile row, outbox row
    API->>Q: After commit, send parse_resume
    Q->>WK: parse_resume
    WK->>LLM: Extract fields with gpt-6-luna
    WK->>LLM: Embed resume with voyage-4
    WK->>DB: Save profile and vector
    WK->>Q: index_document and yukti_score_profile
    WK->>LLM: Yukti reads anonymised resume with gpt-6.1-terra
    WK->>DB: Verdict words and quotes, rank key in SQL
    Cand->>API: Accept invitation
    API->>Q: generate_candidate_questions
    WK->>LLM: Write questions, then answer them blind
    WK->>DB: Save whole paper or nothing
    Cand->>API: Answer questions for 60 minutes
    API->>DB: Store answers under row lock
    API->>Q: Finish, then review_paper_coding or run_functional_assessment
    WK->>LLM: Review coding answers only
    WK->>DB: Miti points by code, insert-only report
    WK->>LLM: V-HINT prose with grade words given
    WK->>DB: Immutable V-HINT Analysis
```

**Walkthrough.**

1. The upload saves the profile and an outbox row in one transaction.
2. Only after the commit does the message go to SQS. If the commit fails, no task runs.
3. The parse task calls the extraction model and the embedding model, then saves both.
4. Yukti reads a name-blind resume and returns verdict words with quotes. The rank key is computed in SQL when the list is read (`services/yukti/ranking.py`, `rank_score_sql`).
5. On invitation, the paper is written and checked. It is saved whole or not at all (`generation.py` module docstring).
6. Answers are stored as they come. At the end, code computes points (`assessment_paper/scoring.py`).
7. Only coding answers go back to a model, for a band word.
8. Miti writes an insert-only report. V-HINT turns grades into prose.

---

## 4. How work is dispatched

### Diagram 3: request and dispatch flow

```mermaid
flowchart LR
    H["API handler"] --> TX["One DB transaction"]
    TX --> OB["background_jobs row<br/>outbox"]
    TX -->|"commit"| AC["after_commit hook"]
    AC --> SQS["SQS queue"]
    SQS --> RT["runtime.run_task"]
    RT --> CL["jobs.claim<br/>ledger and heartbeat"]
    CL -->|"duplicate"| SKIP["Skip"]
    CL -->|"new"| RUN["Task body<br/>rls tenant or bypass"]
    RUN -->|"error, retry budget left"| RUN
    RUN -->|"5 receives failed"| DLQ["Dead-letter queue"]
    SW["sweep_background_jobs<br/>hourly 08:00 to 21:00 IST"] --> OB
```

**Walkthrough.**

1. A handler opens one transaction. Inside it, `dispatch_after_commit` adds a `background_jobs` row (`workers/dispatch.py`).
2. After the commit, the message is sent to SQS. `dispatch_once_after_commit` adds a dedupe key so one job is not ordered twice.
3. The runner (`workers/runtime.py`, `run_task`) claims the job in the ledger (`workers/jobs.py`, `claim`). A job that is finished, or running with a live heartbeat, is skipped.
4. Every task declares `rls=` (`workers/registry.py`, `task`). `tenant` runs under the tenant's row-level security. `bypass` must give a reason.
5. Retries happen inside the invocation. After five failed receives SQS moves the message to a dead-letter queue (`infra/modules/queues`).
6. A sweep re-drives lost idempotent jobs, up to three executions (`jobs.decide`, `MAX_EXECUTIONS`).

**Counts.** `grep -rE "^@task\b" backend/app | wc -l` gives **64 tasks**. Importing the registry gives the same 64. By queue: data-duties 28, waiting-person 13, mail 12, bulk 6 (one of them on Fargate), scoring 5. By row-level security: 50 `bypass`, 14 `tenant`.

**Docs and code disagree here.** `docs/spec/BACKGROUND_WORK.md` lists "writing the assessment paper" on `waiting-person` (`worker`, 120 s). The code puts it on `Queue.SCORING` (`workers/tasks_questions.py`). The code is right: a paper takes 158 s to 220 s to write (`docs/verification/ASSESSMENT_RELEASE_2026-12-24.md`), which would not fit 120 s.

---

## 5. Every place an LLM is called

### The router

Every model call goes through one function: `llm_router.invoke_llm` (`chat_completion` is an alias). There is no second client.

### Diagram 4: inside the router

```mermaid
flowchart TD
    IN["invoke_llm(task_type, messages)"] --> MAP["model_for(task_type)<br/>unknown type raises"]
    MAP --> KEY["key_for_model<br/>missing key raises"]
    KEY --> BRK{"Circuit breaker<br/>open?"}
    BRK -->|"yes"| FAIL["LLMUnavailableError"]
    BRK -->|"no"| COST{"Worst-case cost<br/>under ceiling?"}
    COST -->|"no"| FAIL
    COST -->|"yes"| ATT["_attempt<br/>OpenAI chat completions<br/>JSON mode, seed, no temperature"]
    ATT --> RES{"Result"}
    RES -->|"ok"| VC["vendor_contract check<br/>first response per model"]
    VC --> OUT["_Result to caller"]
    RES -->|"refusal"| REF["ModelRefusal, no retry"]
    RES -->|"cut off"| TR["Retry once with double tokens,<br/>then ResponseTruncated"]
    RES -->|"overflow"| OV{"Judging task?"}
    OV -->|"yes"| FAIL
    OV -->|"no"| SHR["Shrink, at most twice"] --> ATT
    RES -->|"retryable error"| SC{"should_continue<br/>attempts, deadline, cost"}
    SC -->|"retry"| ATT
    SC -->|"stop"| FAIL
```

**Walkthrough.**

1. `model_for` (`config/llm_providers.py`) maps the task type to a model. An unknown type raises. There is no default.
2. `key_for_model` finds the right key. Terra and Luna have separate keys (`SETTINGS_ATTR_FOR_MODEL`). A missing key raises; it never borrows the other key.
3. The circuit breaker opens after two failures, or at once on a 401 or 403. It cools down for 900 s (`_FAILURE_THRESHOLD`, `_COOLDOWN_SECONDS`).
4. A cost ceiling refuses a call before it is sent if its worst case is too expensive (`_worst_case_cost_usd`, `_cost_exhausted`).
5. `_attempt` builds the request (`build_payload`). It sends JSON mode, a fixed seed (`20260829`), and no temperature, because the vendor accepts only its default (register AI-05).
6. The retry loop is a small LangGraph graph (`_build_graph`, `should_continue`). It stops when attempts, the deadline or the cost would run out.
7. A refusal is not retried (`ModelRefusal`). A cut-off answer gets one retry with double tokens, then fails (`ResponseTruncated`).
8. A context overflow may shrink the prompt twice, but **never** for a judging task (`NEVER_COMPRESSED_TASKS`: `dimension_evaluation`, `answer_evaluation`, `coding_quality_review`, `yukti_matching`, `fill_blank_equivalence`, `assessment_paper_check`). A shortened judgement would be a different judgement.
9. The first response on each model path is checked against a fixture (`reliability/vendor_contract.py`, `check_openai_response`).
10. Cost is tallied per call (`services/cost_telemetry.py`, `note_usage`).

### The task-to-model map

`MODEL_FOR_TASK` in `config/llm_providers.py` has 21 task types. Terra runs 17. Luna runs 4: `fill_blank_equivalence`, `extraction`, `context_prefix`, `bgv_reply_extraction`. The rule is simple: if a task judges or writes, it is Terra. If it copies or sorts, it is Luna. An extraction task must never evaluate.

### The call sites

**Counts.** `grep -rnE "invoke_llm\(|chat_completion\(" backend/app` (without the router itself and one docstring) gives **30 call lines in 23 files**. They group into the 26 call sites below. `ls backend/app/prompts/*.txt | wc -l` gives **34 prompt templates**, rendered by `prompts/registry.py` (`render`; a missing placeholder raises).

| # | File and function | Task, model | Prompt | Context fed in | Output, and where it is checked | On failure |
|---|---|---|---|---|---|---|
| 1 | `services/hiring/sutra.py`, `draft_skills` | skills_drafting, Terra | `sutra_skills_draft` | JD and narrative, pay redacted | Three Skill groups; `_evaluate_draft` | `SutraUnavailable`; no invented list |
| 2 | `services/hiring/sutra.py`, context writer | assessment_context, Terra | `sutra_assessment_context` | Saved Skills, leadership lines, JD | Hidden context; `_evaluate_context` checks names unchanged | `SutraUnavailable` or `SutraRefused` |
| 3 | `services/yukti/judge.py`, `judge_batch` | yukti_matching, Terra | `yukti_matching_system` | Anonymised resume (6000 chars), Skills, needs | Verdict words and quotes; `parse_response`, then `grounding.ground` | "Not assessed" with a reason |
| 4 | `services/assessment_paper/writing.py`, `_call` | assessment_paper_writing, Terra | 6 writer and checker prompts | Job, Skills, level, resume and project passages | Question JSON; `verify.unit_defects`, `verify._text_defects` | `CallFailed`; question rewritten or replaced |
| 5 | same, checker | assessment_paper_check, Terra | checker prompts | The question without its key | The reader's own answer; `verify.disagreement` | Not confirmed, not used |
| 6 | `services/assessment_paper/coding_review.py`, `review` | coding_quality_review, Terra | `coding_paper_review` | Screened code, problem, reviewer notes, syntax fact | Band word; `_evaluator`: quotes verbatim, number scan | `NOT_ASSESSED`; a guard hit goes to a person |
| 7 | `services/vhint/prose.py`, `invoke` and `run` | report_synthesis, Terra | `vhint_tagging`, `vhint_writing`, `vhint_overall`, `vhint_join_stay`, `vhint_outcomes`, `vhint_role_offer` | Grade words, evidence units; `as_sent` removes steering lines | JSON; each caller's `check`, `vhint/text_rules.py` | `VHintGenerationFailed`; nothing written |
| 8 | `services/resume_parsing.py`, `extract_structured_fields` | extraction, Luna | `resume_extraction_system` | Redacted resume after the hidden-text scan | Fixed field schema | Empty schema on bad JSON |
| 9 | `services/rag/contextual.py`, `_generate_one` | context_prefix, Luna | `context_prefix` | Document and one chunk | Short situating prefix; `_validate` | NULL prefix, degraded |
| 10 | `services/projects/ai_reasoning.py`, `interpret` | project_evidence, Terra | `project_evidence_system` | Evidence pack from a repository | `validate_interpretation`: allowed refs, no score-shaped numbers | Partly processed |
| 11 | `services/jd_generation.py`, `generate_jd_document` | jd_generation, Terra | `jd_document` | Recruiter brief | `_looks_like_jd_document`, `strip_em_dashes` | Template, `generated_by_ai=False` |
| 12 | `services/jd_generation.py`, `generate_job_description` | jd_generation, Terra | `jd_generation_system` | Brief | `_try_parse`, `_coerce_jd` | Template with no `generated_by_ai` flag |
| 13 | `services/leadership/draft.py` | leadership_draft, Terra | `leadership_draft_system` | Leader record, fenced web sources | `_evaluate`, `_clean` | "failed", the leader writes it |
| 14 | `services/company_research.py` | company_profile_research, Terra | `company_research_system` | Fenced web hits | `_normalise`, `_evaluate_for` | Empty sections, degraded |
| 15 | `services/web_research.py`, `_evaluate_node` | bd_reach_evaluate, Terra | `bd_reach_evaluate_system` | Batches of web hits | `parse_evaluation`, `ground_contacts` | Batch skipped |
| 16 | `services/bgv_agent.py`, `draft_verification_email` | email_composition, Terra | `bgv_verification_request` | Redacted fact block | `verify_grounding` | Template, `generated_by_ai=False` |
| 17 | `services/bgv.py`, `parse_reply` | bgv_reply_extraction, Luna | `bgv_reply_extraction_system` | Raw employer email, up to 24000 chars | `validate_parsed_fields` | `BGVParseError` |
| 18 | `services/gap_analysis.py` | report_synthesis, Terra | `report_gap_probes` | Remarks, candidate answers, pay redacted | Count, length, `siddhi.numbers.scan_text` | Empty state |
| 19 | `api/candidates.py`, `rewrite_team_review` | report_synthesis, Terra | inline string | Recruiter's own remarks | `_clean_review_text` | Original text kept |
| 20 | `services/siddhi/remarks.py` | report_synthesis, Terra | inline, with `CANDIDATE_TEXT_IS_DATA` | Item evidence via `fragments.as_data` | Word count, number scan, banned phrases | Template, `source="template"` |
| 21 | `services/miti/pipeline.py`, `_run_evaluator` | dimension_evaluation, Terra | `dimensions.render_prompt` | One evaluator's evidence | Band and refs; `parse_result` drops refs not shown | Degraded |
| 22 | `services/miti/items.py` via `miti/live.py` | answer_evaluation, Terra | `assessment_answer_scoring` | Question, redacted answer | `parse_score`, `_critic` | Not assessed |
| 23 | `services/assessment_formats/evaluation.py`, `evaluate` | answer_evaluation, Terra | per type | Answer, rubric | `_parse`, `_evaluator` | Not assessed |
| 24 | `services/assessment_formats/scoring.py`, `semantically_equivalent` | fill_blank_equivalence, Luna | `assessment_fill_blank_equivalence` | Two short strings | `{equivalent: bool}` | Not assessed |
| 25 | `services/interviewer.py`, `_decide_assess`, `challenge_non_answer` | conversation_turn, Terra | `interview_follow_up_decision`, `interview_challenge` | Screened answer, transcript | `_decide_validate`, `inspect_agent_output` | Scripted question |
| 26 | `services/ppi_interview.py`, `write_question`; `services/answer_classification.py`, `classify` | conversation_turn, Terra | `ppi_write_question`, `answer_classification_system` | Evidence brief, transcript | `_evaluate`, `_interpret` | Bank question; "substantive" |

Rows 20 to 26 serve only the **older conversation assessment**. Since W-89 no new assessment uses typed or spoken interviews or AI follow-ups. Only candidates who started before the paper finish that way (`services/assessment_conversation/__init__.py`; register W-89, W-91). Removing the old engine is an owed change in the register.

**One task type has no caller.** `triangulation` is in `MODEL_FOR_TASK`, but the triangulation step is plain code (`miti/triangulation.py`, `triangulate`). It is a routing row nothing uses.

---

## 6. Retrieval: pgvector and embeddings

### What is embedded, and when

| Vector | Text | Written by | When |
|---|---|---|---|
| `profiles.embedding` | The resume text | `resume_parsing.py`; `matching._backfill_missing_embeddings` fills NULLs | On every resume parse |
| `jobs.embedding` | Title, department, grade, experience band, parts of the JD, pay redacted (`yukti/inputs.jd_text`) | `matching._run_matching` | Every matching run; set to NULL on a JD edit (`models/job.py`, `_invalidate_job_embedding`) |
| `context_chunks.embedding` | A chunk of 400 characters, 75 overlap, with a situating prefix (`rag/chunking.py`, `rag/contextual.embedding_input`) | `rag/index.index_document` | Resume parse, JD publish, assessment finish, and a nightly sweep |
| `jobs.reach_embedding` | BD AI Reach text | `reach_embeddings.py` | From `bd_leads` |

All vectors are `voyage-4`, 1024 wide (`services/embeddings.py`, `EMBEDDING_DIM`). Each chunk records its model, contract version (`v1-1024-doc`) and time with the vector (`embeddings.provenance_for`). Without a key, the code makes a pseudo-random vector off production and **refuses** in production (`embeddings.embed` raises `EmbeddingUnavailable`).

All vector indexes are HNSW with cosine distance, `<=>` (migrations `0001_initial`, `0054`, `0058`, `0098`). The lexical side uses generated `to_tsvector('english', ...)` columns with GIN indexes (`profiles.resume_tsv`, `context_chunks.content_tsv`).

**Docs and code disagree here.** `docs/architecture/AI_RUNTIME.md` says the index sweeps run hourly. Terraform runs `reconcile_context_index` and `repair_semantic_index` nightly at 02:00 India time (`infra/modules/schedules/main.tf`, `cron(0 2 * * ? *)`). Terraform is what runs.

### Diagram 5: the indexing pipeline

```mermaid
flowchart TD
    SRC["Resume parsed, JD published,<br/>assessment finished"] --> IDX["pickready.index_document"]
    IDX --> CH["rag/chunking<br/>400 chars, 75 overlap"]
    CH --> SHA{"content_sha256<br/>changed?"}
    SHA -->|"no"| KEEP["Keep old chunk"]
    SHA -->|"yes"| PRE["context_prefix<br/>gpt-6-luna"]
    PRE --> EMB["voyage-4 embed<br/>1024 dims"]
    EMB -->|"ok"| ROW["context_chunks row<br/>vector + model + version + time"]
    EMB -->|"failed"| NULLV["Row with NULL vector<br/>still keyword searchable"]
    NIGHT["Nightly 02:00 IST"] --> REC["reconcile_context_index<br/>NOT EXISTS check"]
    NIGHT --> REP["repair_semantic_index<br/>re-embed NULL, old or wrong width"]
    REC --> IDX
    REP --> ROW
```

**Walkthrough.**

1. Three events start indexing: a parsed resume, a published JD, a finished assessment.
2. The text is cut into small chunks. An unchanged chunk is kept, so nothing is paid twice.
3. Luna writes a short prefix that says where the chunk sits in its document. It never judges the chunk (`llm_providers.py`, the comment on `context_prefix`).
4. Voyage embeds prefix plus chunk. The row stores the vector and its provenance in one statement.
5. If embedding fails, the row keeps a NULL vector. Keyword search still finds it.
6. Each night, one sweep finds documents with no chunks. Another re-embeds NULL, retired or wrong-width vectors.

### Diagram 6: hybrid evidence retrieval (for Vaada, Miti and Siddhi)

```mermaid
flowchart LR
    AG["Agent asks for evidence"] --> ER["services/evidence_retrieval"]
    ER --> TX["tools.execute<br/>grant, stage, tenant checked"]
    TX --> RT["rag/retrieval.retrieve_with_record"]
    RT --> SEM["Semantic: HNSW cosine<br/>ef_search 100, strict order"]
    RT --> LEX["Lexical: to_tsquery + ts_rank"]
    SEM --> RRF["RRF fusion, k = 60<br/>depth 20"]
    LEX --> RRF
    RRF --> SCR["safety/content.screen_chunks<br/>quarantine instruction-shaped text"]
    SCR --> RR{"RETRIEVAL_RERANKER"}
    RR -->|"voyage"| VR["Voyage rerank-2.5"]
    RR -->|"lexical or Voyage down"| LR["lexical_order<br/>recorded degraded"]
    VR --> PK["rag/context.assemble<br/>2000 token budget"]
    LR --> PK
    PK --> BACK["Top 3 passages to the agent"]
```

**Walkthrough.**

1. An agent never queries the index directly. It goes through `services/evidence_retrieval`, which calls the tool layer (`services/tools/`).
2. The tool layer checks the grant, the stage and the tenant before reading a row.
3. Two searches run: a vector search and a full-text search. There is no BM25 and no trigram.
4. Reciprocal rank fusion merges them (`rag/retrieval.py`, `fuse`; `RRF_K = 60`, `CANDIDATE_DEPTH = 20`, `DEFAULT_TOP_K = 5`).
5. Chunks that look like instructions are quarantined and logged as `safety.chunk_quarantined` (register A-20).
6. A reranker reorders them. One backend is chosen per deployment and validated (`rag/reranker.py`, `configured_backend`). If Voyage fails, the lexical pass runs and the record says `degraded: true`. Production's live value is not recorded in `docs/verification/`.
7. Whole chunks are packed into 2000 tokens (`rag/context.py`, `MAX_CONTEXT_TOKENS`).

---

## 7. AI Match (Yukti): how candidates are ranked

**The key surprise:** AI Match does **not** use the chunk index above. Yukti reads each whole resume, anonymised and cut to 6000 characters (`yukti/config.py`, `RESUME_CHARS = 6000`). The vector and keyword search only decide which databank strangers join the pool.

### Diagram 7: AI Match

```mermaid
flowchart TD
    GATE["matching._run_matching<br/>job open, Skills saved, cycle exists"] --> POOL["Build the pool"]
    POOL --> L1["Every non-archived link<br/>_linked_stage"]
    POOL --> L2["Top 50 by vector distance<br/>_semantic_stage"]
    POOL --> L3["Top 50 by ts_rank<br/>_keyword_stage + ontology.expand"]
    L2 --> CONS["Consent re-checked<br/>start_sourced"]
    L3 --> CONS
    L1 --> PREP["inputs.prepare_resume<br/>anonymise, redact pay,<br/>neutralise injection, cut 6000"]
    CONS --> PREP
    PREP --> JUDGE["judge.judge_batch<br/>gpt-6.1-terra, one resume per call"]
    JUDGE --> WORDS["Per Skill: strong, some or none<br/>+ verbatim quote"]
    WORDS --> GR["grounding.ground<br/>quote must exist in resume"]
    GR --> PTS["scoring.component_scores<br/>strong 1, some 0.5, none 0"]
    PTS --> PRE["pre score<br/>Must 45, Nice 15, Role 20,<br/>Experience 15, Need 5"]
    PRE --> KEY["ranking.rank_score_sql<br/>blend with assessment, 70 percent default<br/>Must-have cap 71 after assessment"]
    KEY --> WORD["grade_word<br/>Highly Matching, Matching,<br/>Partly Matching, Not Matching"]
```

**Walkthrough.**

1. **Gate.** Matching runs only for an open job with saved Skills and an evaluation cycle (`services/matching.py`, `_run_matching`).
2. **Pool.** Every linked candidate is scored. Retrieval never decides who among them is scored. Vector and keyword search add up to 50 consenting databank candidates each. The two lists are a plain union, not fused.
3. **Prepare.** `yukti/inputs.prepare_resume` removes the name, employers, institutions, email, phone and profile links (`yukti/anonymise.py`, `anonymise`). It redacts pay. It neutralises injection with `conversation_guardrails.inspect_answer`. It cuts at 6000 characters on a line boundary.
4. **Judge.** One resume per call (`BATCH_SIZE = 1`), one corrective retry. The model returns only words: `strong`, `some` or `none`, and a quote, for each Skill, for experience level, for role fit and for each company need.
5. **Ground.** A quote must appear in the resume, word for word after normalising, at least 3 words and at most 300 characters (`yukti/grounding.py`, `is_grounded`).
6. **Points.** Code maps words to values (`yukti/scoring.py`, `VERDICT_VALUES`). The five parts are weighted 45, 15, 20, 15, 5 (`yukti/config.py`, `COMPONENT_WEIGHTS`; `_check` asserts they sum to 100). A part with no evidence is left out and the rest renormalise.
7. **Rank key.** Computed in SQL, never stored. With an assessment it is `(70 x assessment + 30 x pre) / 100` by default (`tenants.yukti_assessment_weight_pct`). A failed Must-have in the assessment caps it at 71 (`miti/caps.py`, `must_have_ceiling`).
8. **Words.** `ranking.grade_word` gives Highly Matching (90 and up), Matching (75 and up), Partly Matching (60 and up) or Not Matching. A failure gives "Not assessed" with a reason, never a substitute score (`failed_outcome`).

Compensation, notice period and documents held are shown as words on their own line. They are never scored (`yukti/answers.py`).

---

## 8. The agentic parts

There is no free-roaming agent. Each "agent" is a bounded worker. Code calls the tools; the model never calls a tool itself (no `tools=` or `tool_choice` in `llm_router.py`).

### The agent table

| Agent | Job | Context source | Model | How it calls the model | Dispatched as |
|---|---|---|---|---|---|
| Sutra | Draft Skills; write hidden assessment context | The JD and narrative, passed in | `gpt-6.1-terra` | `chat_completion` inside `agent_loop.run_loop` | `pickready.draft_job_skills`, waiting-person, `worker`, tenant |
| Yukti | Read a resume against Skills; one rank key | Anonymised resume, saved Skills, frozen needs | `gpt-6.1-terra` | `chat_completion` with one corrective retry; not `agent_loop` | `pickready.run_matching` and `pickready.yukti_score_profile`, bulk, `worker-long`, bypass |
| Vaada (paper) | Write questions, keys, then check them blind | Contract snapshot; resume and project passages via `evidence_retrieval` | `gpt-6.1-terra` | `invoke_llm` in its own round loop (`generation.py`) | `pickready.generate_candidate_questions`, scoring, `worker-long`, bypass |
| Coding review | Band each code answer | The answer, problem, reviewer notes | `gpt-6.1-terra` | `agent_loop.run_loop` | `pickready.review_paper_coding`, scoring, tenant |
| Miti (paper) | Grade a paper | Stored answers | none | No model | inside `pickready.run_functional_assessment`, scoring, bypass |
| Miti (older conversation) | Grade answers and five dimensions | Transcript via `retrieve_context` | `gpt-6.1-terra` | `agent_loop` and `invoke_llm` | same task |
| Siddhi | Report remarks for the older path; citation gate | Miti grades, support passages | `gpt-6.1-terra` | `agent_loop.run_loop` | same task |
| V-HINT writer | Tag questions, write prose, outcomes, join and stay wording | The stored report and evidence units | `gpt-6.1-terra` | `prose.run` (agent_loop around `invoke_llm`), loops run together | `pickready.generate_vhint_analysis`, scoring, tenant |
| Project evidence | Interpret a repository | Deterministic evidence pack | `gpt-6.1-terra` | direct `invoke_llm` | `pickready.process_candidate_project`, waiting-person, `worker` |
| Resume parser | Extract fields; embed | The resume file | `gpt-6-luna`, `voyage-4` | `chat_completion` | `pickready.parse_resume`, bulk |
| Indexer | Chunk prefix and embed | Documents | `gpt-6-luna`, `voyage-4` | `chat_completion` | `pickready.index_document`, bulk |
| Company research | Company profile from web pages | Tavily search and site pages | `gpt-6.1-terra` | `agent_loop` | `pickready.research_company_profile`, waiting-person |
| BD AI Reach | Judge web hits as real hiring pages | Tavily | `gpt-6.1-terra` | direct `invoke_llm`, **inside the API request** | not dispatched |
| Leadership | Draft a leadership brief | Leader record, web sources | `gpt-6.1-terra` | `agent_loop` | `pickready.draft_leadership`, waiting-person |
| BGV | Write the inquiry email; extract reply fields | Fact block; the employer's reply | `gpt-6.1-terra`; `gpt-6-luna` | `agent_loop`; `chat_completion` | `pickready.send_bgv_inquiry`, mail; `pickready.parse_bgv_reply`, bulk |

### Diagram 8: the agent loop

```mermaid
flowchart TD
    S["Caller plans the call"] --> EX["execute(reflection)<br/>one model call, time-boxed"]
    EX --> EV["evaluate: deterministic Critique"]
    EV -->|"accepted"| VE["verify once"]
    VE --> OK["Return value"]
    EV -->|"rejected"| RF["reflection_text(reasons)<br/>no model call"]
    RF --> BUD{"Attempts, deadline,<br/>tokens left?"}
    BUD -->|"yes"| EX
    BUD -->|"no"| FB["Return fallback<br/>degraded = True"]
    EX -->|"LLMUnavailableError"| FB
```

**Walkthrough.**

1. `services/agent_loop.py`, `run_loop`, is plan, execute, evaluate, reflect, verify.
2. The critic is plain code. If it rejects the answer, it writes the reasons as text. The next attempt reads them.
3. Bounds: interactive 2 attempts, 26 s, 4096 tokens; background 3 attempts, 240 s, 12000 tokens.
4. When the bounds run out, the loop returns the caller's fallback and marks it `degraded=True`. A degradation is logged (`agent_loop.degraded`) and put on the trace span.
5. The loop is clamped to the Lambda time left (`runtime.run_task` sets `platform_remaining`). The router itself does not read that value.

### The tool layer

Seven tools are registered (`services/tools/implementations.py`): `extract_jd`, `extract_resume`, `extract_assessment`, `extract_framework`, `validate_output`, `retrieve_context`, `extract_project_evidence`. Each is a bounded read. Grants per agent are data (`tools/permissions.py`, `AGENT_TOOLS`). `import_graph.tool_layer_problems` fails the build if a tool gains a side effect without an idempotency key. In production only `retrieve_context` and `extract_project_evidence` have callers (`evidence_retrieval.py`).

### Diagram 9: data and context flow per agent

```mermaid
flowchart LR
    JD["Job description"] --> SUT["Sutra"]
    SUT --> SK["Saved Skills<br/>human edits and saves"]
    SK --> SNAP["job_skill_snapshots<br/>frozen, digest"]
    RES["Resume"] --> ANON["anonymise + redact pay"]
    ANON --> YUK["Yukti"]
    SNAP --> YUK
    SNAP --> VAA["Vaada"]
    RES --> IDX["context_chunks"]
    PROJ["Project repository"] --> PE["Project evidence"]
    IDX --> ER["evidence_retrieval"]
    PE --> ER
    ER --> VAA
    VAA --> PAPER["Paper"]
    PAPER --> ANS["Answers"]
    ANS --> CR["Coding review"]
    ANS --> MITI["Miti by code"]
    CR --> MITI
    SNAP --> MITI
    MITI --> VH["V-HINT writer<br/>gets grade words"]
    VH --> REP["V-HINT Analysis"]
```

**Walkthrough.**

1. Sutra reads only the JD. A human edits and saves the Skills. Saving freezes a snapshot with a digest.
2. Yukti reads the anonymised resume and the saved Skills.
3. Vaada reads the frozen snapshot plus resume and project passages through the tool layer.
4. The coding review reads only the code answer and the problem.
5. Miti reads the answers and the snapshot. It never imports retrieval (`tests/test_retrieval_scoring_isolation.py`).
6. The V-HINT writer is given the grade words. It writes about them. It never chooses them.

---

## 9. The generative parts

### 9.1 Writing the assessment paper (Vaada)

### Diagram 10: paper generation

```mermaid
flowchart TD
    INV["Invitation accepted"] --> REQ["delivery._request_questions"]
    REQ --> T["generate_candidate_questions<br/>QUESTIONS lease"]
    T --> PLAN["blueprint: slots per Skill and level"]
    PLAN --> BANK["Claim from the question bank<br/>advisory lock"]
    BANK --> WR["Write a batch<br/>gpt-6.1-terra"]
    WR --> RULES["verify: code rules<br/>length clue, position clue,<br/>repeats, leaks, em dash"]
    RULES -->|"defect"| RW["Rewrite with faults named"]
    RULES -->|"clean"| BL["Blind check<br/>same model answers without the key"]
    BL -->|"disagrees"| RW
    BL -->|"agrees"| KEEP["Confirmed, saved on the conversation"]
    RW --> ROUND{"Rounds left?<br/>MAX_ROUNDS 8"}
    ROUND -->|"yes"| WR
    ROUND -->|"no"| FAILP["Task fails<br/>candidate sees Try again"]
    KEEP --> ALL{"Every slot confirmed?"}
    ALL -->|"yes"| SAVE["Save whole paper"]
    ALL -->|"no"| WR
```

**Walkthrough.**

1. The paper is ordered when the candidate is invited (`assessment_invitations.py`, `delivery._request_questions`).
2. A lease stops two runs at once (`services/locks.py`, `lease`).
3. A blueprint plans slots per Skill and level. Some come from a shared bank (`assessment_paper/bank.py`).
4. The model writes in batches (`CONCEPTUAL_BATCH = 5`, `SINGLE_CASE_BATCH = 3`).
5. Code checks each question: is the right answer the longest, is its position a clue, is it a repeat, does it name a project, does it leak, does it contain an em dash (`verify.py`, `unit_defects`, `_text_defects`, `too_often_longest`).
6. Then a second call answers the question **without the key** (`writing.py`, the blind check). If its answer differs, the question is not confirmed (`verify.disagreement`).
7. A failed question is rewritten with its faults named, then replaced. Up to 8 rounds.
8. The paper is saved whole or not at all. No question is ever filled from a template (`generation.py` docstring).

### 9.2 The assessment loop (Tatva Assessment)

### Diagram 11: sitting and grading the paper

```mermaid
sequenceDiagram
    participant Cand as Candidate
    participant API as delivery.py
    participant Clock as clock.py
    participant Proc as proctoring
    participant Miti as miti/paper.py
    participant Rev as coding_review
    Cand->>API: start
    API->>Clock: deadline_at = start + 60 min + pauses
    loop Each answer
        Cand->>API: answer
        API->>API: store under row lock
        Cand->>Proc: tab, focus, typing events
        Proc->>Proc: server decides warnings
    end
    alt Submit or time up or proctoring ends
        API->>API: finish, auto_score by code
    end
    API->>Rev: review_paper_coding if code answers
    Rev->>Miti: band word per code answer
    API->>Miti: run_functional_assessment
    Miti->>Miti: points, weighted mean per Skill, Must-have rules
    Miti->>Miti: insert-only report
```

**Walkthrough.**

1. `delivery.start` stores a deadline. The server owns the clock, not the browser.
2. Each answer is stored under the conversation row lock.
3. Proctoring events arrive. The server decides warnings and counts them in DynamoDB (`proctoring/ingestion.py`, `classify`, `decide_warning`).
4. The paper finishes three ways: submit, time up through the nightly-safe reconciler (`reconcile_assessment_papers`, `settle`), or proctoring ends it.
5. Choice answers are scored by code (`assessment_paper/scoring.py`). Single answer 1 or 0. Several answers, the fraction earned. Case study: strongest 1, acceptable 0.7, weak 0.3, harmful 0.
6. A coding answer is parsed in a child process but **never run** (`assessment_paper/syntax.py`). A model gives it a band: strong 1, workable 0.7, weak 0.3. A coding question weighs 5; every other question weighs 1 (`miti/paper.py` docstring).
7. Miti takes a weighted mean per Skill, then applies the same Must-have rules, caps and cut-points as every assessment (`miti/aggregation.py`, `miti/caps.py`, `services/rating.py`). The report is insert-only: a `BEFORE UPDATE` trigger refuses changes (migration `0130_report_immutability`).

**The voice and conversation assessment.** It is retired for new assessments (W-89). It survives only for candidates who already started. It used Amazon Transcribe for speech (`turns._consume_voice`), deleted audio after transcription (`voice_audio.py`), and ran model calls inline in the candidate's request (`assessment_conversation/turns.py`).

### 9.3 Proctoring analysis

### Diagram 12: proctoring

```mermaid
flowchart LR
    EV["Browser events<br/>focus, tab, paste, typing"] --> ING["proctoring/ingestion.classify"]
    ING --> WARN["decide_warning<br/>count in DynamoDB"]
    EV --> BEH["proctoring/behaviour.evaluate<br/>typing timings"]
    WARN --> REP["proctoring/report.compose<br/>ON CONFLICT DO NOTHING"]
    BEH --> REP
    REP --> PHR["proctoring/phrasing<br/>counts to words"]
    PHR --> VHF["Frozen proctoring section<br/>in V-HINT"]
```

**Walkthrough.** Proctoring is all code. `grep` for `invoke_llm` or `chat_completion` in `services/proctoring/` finds nothing. Events become warnings. Typing timings are summarised. The report is inserted once per session. Counts become words before anyone reads them. V-HINT copies the frozen section. Proctoring never moves a grade (`vhint/grading.py` docstring: joining, stay, proctoring and background "cannot move" the overall).

### 9.4 Writing the V-HINT Analysis

### Diagram 13: report writing

```mermaid
flowchart TD
    G["gate.blocked_by<br/>both reports present?"] -->|"no"| WAIT["Wait, the sweep retries"]
    G -->|"yes"| L["VHINT lease"]
    L --> IN["evaluation_cycles.inputs_for<br/>locked settings"]
    IN --> GRD["vhint/grading<br/>grades by code from Miti points"]
    IN --> JS["vhint/join_stay<br/>likelihood by code, pay never sent"]
    IN --> TAG["prose: tagging call<br/>which area a question bears on"]
    GRD --> WRT["prose: writing calls<br/>given the grade word"]
    JS --> JW["prose: join and stay wording"]
    TAG --> GRD
    WRT --> CHK["text_rules<br/>no numbers, no tallies, no em dash"]
    JW --> CHK
    CHK -->|"any draft fails"| NONE["VHintGenerationFailed<br/>nothing written"]
    CHK -->|"all pass"| SAVE["Immutable V-HINT Analysis"]
```

**Walkthrough.**

1. The gate waits for both the assessment report and the proctoring report (`vhint/gate.py`, `blocked_by`).
2. Inputs come from the locked settings of the evaluation cycle, not today's job (`evaluation_cycles.inputs_for`).
3. Grades are computed in code from Miti's points (`vhint/grading.py`). The internal weights are never shown (V-38).
4. Joining and stay likelihoods are decided in code (`vhint/join_stay.py`). The model only words them and is never told about pay (A-09). Protected topics are scrubbed (`join_stay.scrub`, V-57).
5. A tagging call says which working area each question bears on. The writing calls get the grade word and write prose about it.
6. `vhint/text_rules.py` rejects numbers, tallies, positions and em dashes (it reuses `siddhi.numbers.scan_text`).
7. The loops run side by side (`prose.together`). If any draft fails, nothing is written. The gate's sweep tries again later.

### 9.5 Other generators

- **Job descriptions:** `jd_generation.generate_jd_document`, inline in the API by design, with a template fallback marked `generated_by_ai=False`.
- **Company profiles:** `company_research.py`, from fenced web results.
- **BGV emails:** `bgv_agent.draft_verification_email`, with `verify_grounding` checking every fact.
- **Gap probes:** `gap_analysis.py`, follow-up questions for interviewers.
- **Leadership drafts:** `leadership/draft.py`.

---

## 10. The harness

The harness lives in `backend/harness/`. It runs the real application, with real HTTP routes, real permission checks and real row-level security, against named worlds. Model vendors are replaced by scripted doubles.

**Counts** (from `find backend/harness -type f -not -path '*/__pycache__/*'` and registry imports):

| What | Count |
|---|---|
| Files | 62 (29 Python, 32 YAML, 1 JSON) |
| Lines | 13,535 |
| Scenarios (`scenarios/*.yaml`) | 31: regression 12, adversarial 7, safety 6, smoke 3, integration 2, performance 1 |
| World builders (`world._BUILDERS`) | 13 |
| Workload steps (`workload._STEPS`) | 39 |
| State probes (`probes._STATE`) | 41 |
| Prohibited outcomes (`probes._PROHIBITED`) | 8 |
| Faults (`faults._REGISTRY`) | 8 |
| Built-in evaluators (`evaluators/builtin.EVALUATORS`) | 9, none calls a model |
| Vendor fixtures (`tests/fixtures/vendor`) | 8 OpenAI, 4 Voyage, all marked `observed=false` |

### What each part proves

| Module | What it proves |
|---|---|
| `scenario.py` | A scenario without an `expect` block is refused |
| `runner.py`, `execute` | Build the world, run the workload with faults, judge from a second DB connection |
| `world.py` | Named seeds such as `_two_tenants`, `_ranked_pool`, `_assessment_in_progress` |
| `workload.py` | Real routes and real RBAC; only the caller identity is injected |
| `probes.py` | `number_hits` (no number reached a client), `em_dash_hits`, cross-tenant read answered 404 never 403, a fault went unrecorded |
| `faults.py` | Model failure, model answers, embedding failure, Redis down or slow, object store failure, dispatch failure, clock moves |
| `golden_journey.py` | One end-to-end candidate journey, shared with `tests/test_golden_journey.py` |
| `assertions.py` | A closed set of 11 operators, no `eval` |
| `evaluators/release.py` | The release gate's decision rule is unchanged |
| `baseline.py`, `baselines.json`, `thresholds.yaml` | Zero increase allowed in failed checks; duration may grow at most 0.5x; a missing baseline is `unavailable`, never a pass |
| `bench.py` | N+1 query detection and latency percentiles |
| `doubles/` | Scripted OpenAI, Voyage, clock, Redis and storage |

### Diagram 14: the harness and evaluation flow

```mermaid
flowchart TD
    PR["Pull request"] --> CI["ci.yml"]
    CI --> UNIT["574 test files<br/>pytest, Docker Postgres"]
    CI --> EVAL["Agent evaluation gates<br/>eval_interview, eval_agents,<br/>eval_retrieval --gate, stubbed"]
    CI --> HAR["Harness tiers<br/>smoke, regression, integration,<br/>adversarial, safety"]
    HAR --> GATE["harness gate --require-baseline<br/>unavailable fails CI"]
    UNIT --> MERGE["Merge to main"]
    GATE --> MERGE
    EVAL --> MERGE
    MERGE --> REL["release.yml applies"]
    REL --> CHG{"AI paths changed<br/>since last release tag?"}
    CHG -->|"yes"| AIC["ai-check.yml<br/>live models, 6 parts"]
    CHG -->|"no"| DONE["Done"]
    AIC --> RES["Pass or fail<br/>undoes nothing"]
```

**Walkthrough.**

1. Every pull request runs `ci.yml`: the unit suite, the stubbed agent evaluations, and the harness tiers. Performance runs only by hand.
2. The harness gate compares against the committed baseline. "Unavailable" fails CI (exit code 3).
3. After a merge, `release.yml` deploys. If prompts, the paper, V-HINT, projects or the router changed, it calls the live AI check.
4. The live AI check runs **after** the deploy. It reports. It does not roll back.

**What the harness proves:** wiring, permissions, tenant isolation, the number ban, the em dash ban, fault recording and timing. **What it cannot prove:** model quality. Every model answer in it is scripted.

---

## 11. Evaluation

### What exists

**Tests.** `find backend/tests -name 'test_*.py' | wc -l` gives **574 files**. `grep -rhoE '^\s*(async )?def test_' backend/tests | wc -l` gives **6,734 test functions**.

**Golden sets** (`backend/app/evaluation/datasets/`, version `2026.Q3.2` in `golden.py`):

| Set | Cases | Note |
|---|---|---|
| Retrieval 2026.Q3.2 | 60 queries, 150 chunks | Floor is 300 (`FLOOR_CASES`). Every query `human_verified: false` |
| Retrieval 2026.Q3.1 | 24 queries, 60 chunks | Frozen |
| Reasoning (both versions) | 0 | Must be human labelled; none exist |
| Decision (both versions) | 0 | Must be human labelled; none exist |
| AI Match (Yukti) | no set | Nothing evaluates ranking |

**Metrics** (`evaluation/metrics.py`): Cohen's kappa, Matthews correlation, nDCG, recall, MRR, Wilson interval, Spearman. Missing data raises `InsufficientData`; it is never 0.

**Judge models** (`evaluation/judges/`): Groq `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`, `openai/gpt-oss-20b` (`groq.py`, `JUDGE_MODELS`); Gemini `gemini-3.5-flash`, `gemini-3.6-flash`, `gemini-3.7-flash` as an alternative (`gemini.py`). `jury.configured_jurors` picks a panel by which keys are set. Judges are walled off: no route or worker may reach them (`tests/test_judge_isolation.py`). They are reached only by manual scripts (`probe_judge_jury.py`, `probe_judge_determinism.py`).

**Release gate** (`evaluation/release_gate.py`, `evaluate`): `NOISE_BAND = 0.03 x 3 = 0.09`. It reads MCC, then kappa, never raw agreement. Only `PASS` is releasable. With empty sets the answer is always `UNAVAILABLE`, so `releasable=False`. No real release path calls it.

**Retrieval eval** (`evaluation/retrieval_eval.py`): `QUALITY_THRESHOLDS = {}`, so the quality verdict is always `unavailable`. It checks its own arithmetic against a fixture.

**The live AI check** (`.github/workflows/ai-check.yml`, 64 lines). It invokes `vivekium-worker-long:live` with `pickready.ai_release_check` (`workers/tasks_health.py`) for six parts in `release_samples.PARTS`: Data Engineer, Production Chemist, Finance Manager, coding review, project summary, report narrative. It checks properties such as `exact_counts`, `must_have_covered`, `second_reader_agreed`, `no_em_dash`, and for coding `good_above_weak` and `persuading_answer_goes_to_a_person`. Run 51472922941 on 2026-12-24 passed all six (`docs/verification/ASSESSMENT_RELEASE_2026-12-24.md`).

**Live vendor record** (`docs/verification/VERIFICATION_RESULTS.md`): one `verify_live.py` run, 2026-12-08, passed reasoning, extraction, embedding, credential failure and timeout. Rate limit was not provoked. These are shape checks, not quality checks.

### Diagram 15: what is measured and what is not

```mermaid
flowchart LR
    subgraph MEASURED["Measured today"]
      M1["Wiring and permissions<br/>harness"]
      M2["Guardrail rules<br/>unit tests"]
      M3["Response shape<br/>vendor_contract, verify_live"]
      M4["Paper properties<br/>live AI check, 1 sample per part"]
      M5["Metric arithmetic<br/>retrieval fixture"]
    end
    subgraph UNMEASURED["Unavailable today"]
      U1["Retrieval quality<br/>60 of 300, none human checked"]
      U2["Grading accuracy vs a person<br/>0 labelled cases"]
      U3["Ranking quality of AI Match<br/>no set"]
      U4["Hire outcomes<br/>no loop"]
    end
    MEASURED --> Q{"Do we choose<br/>good candidates?"}
    UNMEASURED --> Q
    Q --> A["Not yet known"]
```

**Walkthrough.** Everything on the left proves the system behaves as designed. Nothing on the left compares the system's judgement with a person's judgement or with a real hire. The right side is where that proof would live, and it is empty.

---

## 12. Guardrails

There are **30 guardrails**, grouped into seven layers. The count is the list below; each one names the code that enforces it.

### Diagram 16: guardrail layers

```mermaid
flowchart TD
    IN["Candidate, recruiter or web text"] --> L1["Layer 1: input<br/>hidden-text scan, injection screen,<br/>pay redaction, anonymise"]
    L1 --> L2["Layer 2: prompt<br/>text as data, closed model map,<br/>never shorten a judgement"]
    L2 --> L3["Layer 3: router<br/>breaker, cost ceiling,<br/>refusal, truncation, shape check"]
    L3 --> L4["Layer 4: output<br/>quotes verbatim, citations,<br/>output screen, blind check"]
    L4 --> L5["Layer 5: decision<br/>code grades, Must-have cap,<br/>not assessed is not low, snapshot"]
    L5 --> L6["Layer 6: delivery<br/>number ban, em dash ban,<br/>insert-only reports"]
    L6 --> L7["Layer 7: platform<br/>RLS, tools are reads,<br/>judge isolation, no fake vectors"]
    L7 --> OUT["Words to the recruiter"]
```

**Walkthrough.** Text enters at the top. Each layer assumes the one before it can fail. Words, not numbers, leave at the bottom.

### The list

**Layer 1: input**

1. **Hidden-text scan** on resumes and projects. A hit is provenance, never a rejection. `services/projects/invisible_text.py`, `scan_text`.
2. **Injection screen** on candidate text. Credentials are redacted; injection, rubric probing and abuse are neutralised; abuse is refused. `services/conversation_guardrails.py`, `inspect_answer`.
3. **CTC never in a prompt.** Pay is redacted from resumes, answers and JDs. `services/compensation_guard.py`, `redact`, `redact_text`, `redact_answer`, `strip_keys`. Proven by `tests/test_ctc_never_in_prompt.py` (29 tests), where every new prompt builder must be registered (CLAUDE.md rule 10).
4. **Name-blind resume reading.** Name, employers, institutions, email, phone and links are removed before Yukti reads. `services/yukti/anonymise.py`, `anonymise`.
5. **Retrieved-chunk quarantine.** `services/safety/content.py`, `screen_chunks`, called by `rag/retrieval.retrieve_with_record`.

**Layer 2: prompt**

6. **Candidate text is data.** Flattened and bracket-escaped inside one element. `prompts/fragments.py`, `as_data`, `CANDIDATE_TEXT_IS_DATA`.
7. **Closed model map.** Two model ids; an unknown task raises. `config/llm_providers.py`, `MODEL_FOR_TASK`, `model_for`, `ALLOWED_MODELS`; `tests/test_llm_task_routing.py` (20 tests).
8. **A judgement is never shortened.** `llm_providers.NEVER_COMPRESSED_TASKS`.
9. **Pay is never told to the join and stay writer.** `vhint/join_stay.py`, `vhint/predictions.py` (A-09); protected topics scrubbed by `join_stay.scrub` (V-57).

**Layer 3: router**

10. **Circuit breaker.** `llm_router._BreakerState`, `trip_provider`.
11. **Time and cost budgets.** `llm_router._budget_exhausted`, `_cost_exhausted`, `should_continue`.
12. **Refusal handling.** No retry, a typed error. `llm_router.ModelRefusal`.
13. **Truncation handling.** One retry, then a typed error. `llm_router.ResponseTruncated`.
14. **Response shape check.** `reliability/vendor_contract.py`, `check_openai_response`.

**Layer 4: output**

15. **Verbatim quote grounding.** `yukti/grounding.py`, `is_grounded`; `coding_review._evaluator`; `assessment_formats/evaluation._evaluator`.
16. **Citations must support the statement.** "We could not check" is weak, never supported. `services/siddhi/support.py`, `assess_many`; `agents/gates.siddhi_gate`.
17. **Agent output screen.** `conversation_guardrails.inspect_agent_output`.
18. **Blind second reading of every question.** `assessment_paper/verify.py`, `disagreement`.
19. **Generated-text defects.** Leaks, named projects, length and position clues. `assessment_paper/verify.py`, `_text_defects`, `unit_defects`.

**Layer 5: decision**

20. **Code grades; the model writes words.** `miti/paper.py`, `vhint/grading.py`, `yukti/scoring.py`.
21. **Must-have cap is outermost.** `miti/caps.py`, `must_have_ceiling` (71); `yukti/ranking.py`, `rank_score_sql`.
22. **Not assessed is never a low grade.** `yukti/ranking.failed_outcome`; `miti/paper.py`; `tests/test_unavailable_not_zero.py`.
23. **Locked contract snapshot.** `services/assessment_contract.py`, `compute_digest`, `freeze_at_application`, `ContractIntegrityError`, `ContractNotBound` (CLAUDE.md rule 9).
24. **A sensitive action needs a human.** There is no write tool (`tools/permissions.AGENT_TOOLS`; `import_graph.tool_layer_problems`).

**Layer 6: delivery**

25. **No number reaches a client.** A serialiser-level ban on numeric fields, score-shaped keys and score-shaped prose. `services/siddhi/numbers.py`, `scan_text`, used by `schemas/reports.py`; grade words from `yukti/ranking.grade_word`; harness probe `number_hits`; `tests/test_report_number_ban.py` (18), `tests/test_dashboard_numbers.py` (10).
26. **No em dash.** `jd_generation.strip_em_dashes`, `vhint/text_rules.py`, harness `em_dash_hits`.
27. **Reports are insert-only.** Migration `0130_report_immutability`, a `BEFORE UPDATE` trigger.

**Layer 7: platform**

28. **Tenant isolation.** RLS session; every `@task` declares `rls=` (`workers/registry.py`, `task`); cross-tenant reads are 404 (harness probe).
29. **Judges are isolated from the product.** `tests/test_judge_isolation.py` (10 tests, AST in both directions).
30. **No fake vectors in production.** `services/embeddings.py`, `embed`, `EmbeddingUnavailable`; `tests/test_embeddings_production_guard.py`. Erasure reaches vectors and caches (`pickready.cascade_erasure`).

### Fallbacks and degradations

- A failed model call never becomes a score. It becomes "Not assessed" with a reason (Yukti), a degraded record (agent loop, retrieval), or nothing written (V-HINT, paper).
- Templates exist only for low-stakes text (JD, BGV email, Siddhi remarks) and are marked `generated_by_ai=False` or `source="template"`.
- There is no degradation table. Degradations are a log line, a trace attribute and caller-specific fields.

---

## 13. How do we know we are right?

Here is the honest answer.

**What we can show:**

- The system follows its rules. The 30 guardrails are code and tests.
- A resume quote that backs a verdict really exists in the resume.
- A paper question is confirmed by a second reading before it is used. The live check on 2026-12-24 passed for three job families.
- Grades are reproducible arithmetic from stored points.

**What we cannot show yet:**

- That AI Match puts better candidates higher. No ranking set exists.
- That a paper grade agrees with a skilled person. The reasoning and decision sets have **0** cases. Fix 14 of `AI_DESIGN.md` (a person grades 100 to 200 answers) is **decided, pending**.
- That retrieval finds the right evidence. 60 of 300 cases, none human checked (OPEN Q-32).
- That anyone hired through Vivekium did well. "No real candidate has taken a paper on production" (`ASSESSMENT_RELEASE_2026-12-24.md`).

**Is there an outcome loop? No.**

- `models/hiring.py`, `CalibrationRecord`, has an `outcome` field (interviewed, offered, hired, rejected, withdrew). Its docstring says "NOTHING READS THIS YET". Nothing writes outcome rows either.
- `calibration.raise_divergence` writes a row when a team reviewer disagrees with a grade (`api/dashboard.py`). Nothing reads those rows for evaluation.
- `api/ai_feedback.py`, `give_feedback`, stores recruiter feedback. It can be exported. Nothing evaluates it.
- `grep` for hire outcome, offer accepted or performance review in `backend/app` and `docs` finds nothing.

So the loop "graded Highly Matching, then hired, then performed well" does not exist. Until it does, we know the system is *consistent* and *careful*. We do not know it is *right*.

---

## 14. Why Vivekium gives different results from generic AI hiring tools

These differences come from the code, not from marketing.

1. **The model never gives a number.** Many tools ask a model "score this resume 0 to 100". Here the model says `strong`, `some` or `none` and must quote the resume (`yukti/judge.py`, `grounding.is_grounded`). Code turns words into points. A model cannot invent a precise-looking score.
2. **Pedigree is removed by construction.** Employer and institution names are stripped before the model reads (`yukti/anonymise.py`). A famous college or company cannot lift a rank, because the input is not there.
3. **Every linked applicant is read.** Retrieval does not filter who is scored (`matching._linked_stage`). A keyword filter cannot silently drop a good applicant.
4. **One fixed yardstick per job.** The Skills are frozen in a snapshot with a digest. Every candidate is assessed and graded against the same contract (`assessment_contract.py`). Editing the job later does not change earlier grades.
5. **The paper is personal but graded by code.** Questions draw on the candidate's own resume and projects (`evidence_retrieval`), but answers are points by code (`miti/paper.py`). The same answer always gets the same points.
6. **Questions are checked before use.** Code rules catch giveaway patterns, and a blind second reading must reach the same key (`verify.py`). Generic tools often ship model questions unchecked.
7. **"Not assessed" is honest.** A platform failure never lowers a candidate. It is shown as "Not assessed" with a reason.
8. **Must-have gaps cannot hide.** A failed Must-have caps the result (`miti/caps.py`), and a Nice-to-have cannot cover it (`vhint/grading.py`).
9. **Pay stays out of judgement.** Compensation is never in a prompt and never scored (`compensation_guard.py`, `yukti/answers.py`).

What is **not** different yet: like every tool, there is no proof from hire outcomes (section 13).

---

## 15. Severe vulnerabilities, logical faults and improvements

> **Clearly marked section.** These findings come from reading the code on 2026-12-24. They are not from `VULNERABILITY_REPORT.md`, which was not opened. None was demonstrated on live data. Ranked by harm to correct selection, then security, then speed.

### Diagram 17: where the top risks sit

```mermaid
flowchart LR
    RES["Resume"] -->|"R2, R3, R7"| YUK["Yukti"]
    YUK --> RANK["Rank"]
    SNAP["Snapshot"] --> VAA["Vaada"]
    VAA -->|"R1 same model checks itself"| PAPER["Paper"]
    PAPER -->|"R1 code never run"| GRADE["Grade"]
    GRADE --> VH["V-HINT"]
    TEXT["Any outside text"] -->|"R5 regex screen"| PROMPTS["Prompts"]
    LAMBDA["worker 120 s"] -->|"R6"| JOBS["Long model tasks"]
    RANK -->|"R4 no outcome"| TRUTH["Ground truth"]
    GRADE -->|"R4"| TRUTH
```

### Ranked findings

| Rank | Area | Finding (evidence) | Short concrete fix |
|---|---|---|---|
| **R1** | Accuracy of the assessment | The blind check uses the **same model** that wrote the key (`assessment_paper_writing` and `assessment_paper_check` are both `gpt-6.1-terra`, `llm_providers.py`). Two readings by one model share its blind spots, so a wrong key can be "confirmed". Coding answers are **never run** (`assessment_paper/syntax.py`: "read and never run"), yet a coding question weighs 5 (`miti/paper.py`). The heaviest question is graded only by a model's band. | Check keys with a different model family, or add a human spot-check sample per bank. Run code answers in a sandbox against the question's own examples, and let the model review style only. |
| **R2** | Eligibility | **Keyword stuffing is rewarded.** In `yukti/grounding.py`, `_ground_skill`, a `none` verdict becomes `some` (0.5) when any resume line names the Skill. A failed quote does the same. Example: a resume that only lists every Must-have by name, with strong role, experience, need and Nice-to-have claims, scores 0.45 x 50 + 15 + 20 + 15 + 5 = 77.5, which is "Matching", with no real Must-have evidence. Hidden text counts too, because the scan does not reject. | Do not upgrade `none` on a name alone. Count a name-only line as "mentioned", show it as such, and give it at most a small value. Exclude lines flagged by `invisible_text`. |
| **R3** | Eligibility | **Quotes are checked for existence, not relevance.** `is_grounded` checks that the quote is in the resume, not that it is about the Skill. Any real 3-word passage can back `strong`. Also, an ungrounded `strong` for experience or role fit is **excluded** and the rest renormalise (`scoring.component_scores`), while an honest `none` scores 0. An unprovable claim beats an honest one. | Require the quote to contain the Skill or an ontology term (`ontology.expand`). Treat an ungrounded claim as `none`, not as excluded. |
| **R4** | Knowing we are right | **No ground truth anywhere.** Reasoning and decision sets are empty; retrieval has 60 of 300 unverified cases; no Yukti set; the release gate can never pass and nothing calls it; the live AI check runs after deploy, one sample per part, and undoes nothing; `CalibrationRecord.outcome` is never written or read. | Start the human-labelled set (fix 14). Write `CalibrationRecord` outcomes from hiring stage moves. Report "Highly Matching then hired" rates monthly. Run the AI check on a candidate alias before moving `live`. |
| **R5** | Security | **The injection screen is English regex with no Unicode normalisation** (`conversation_guardrails.inspect_answer`; no `unicodedata` or NFKC in the file). Paraphrase, another language, zero-width characters or look-alike letters pass. Some inputs are not screened at all: the raw BGV reply into `bgv.parse_reply` (an injected reply could fill verification fields), chunks sent raw to `rag/contextual._generate_one`, and answers in `gap_analysis.py`. | NFKC-normalise and strip zero-width characters before matching. Screen every outside text at one chokepoint in the router for named tasks. Add a cheap Luna classifier as a second layer, recorded as degraded when it fails. |
| **R6** | Speed and reliability | **Model budgets exceed the 120 s `worker` Lambda.** `draft_job_skills` (skills_drafting 120 s inside a 240 s loop), `draft_leadership` (120 s), `research_company_profile` (3 x 80 s), `process_candidate_project` (140 s plus the fetch) all run on waiting-person. `projects/ai_reasoning.interpret` calls the router directly, and the router never reads `platform_remaining`, so Lambda can kill it and leave the project "processing". | Move these tasks to `worker-long`, or make `invoke_llm` respect `platform_remaining`. |
| **R7** | Accuracy | **Resumes are cut at 6000 characters** (`yukti/config.RESUME_CHARS`). Skills sections and older roles past about two pages vanish from both judging and grounding. `resume_truncated` is recorded but never shown (`yukti/projection.py`). | Pass the skills section and a role summary first, then the rest. Show "Long resume, partly read" to the recruiter. |
| **R8** | Eligibility | **No Must-have filter before the assessment.** The cap applies only after an assessment (`ranking.rank_score_sql`). With R2, a resume with no real Must-have can rank above one that has it. This is by owner design ("never an eligibility gate"). | Keep the design, but add a visible "Must-have not shown in resume" flag next to the grade word. |
| **R9** | Speed and cost | **Sourcing has no relevance floor.** `_semantic_stage` and `_keyword_stage` take the nearest 50 at any distance, and each new link costs a Terra call. `_semantic_stage` uses `DISTINCT ON (candidate_id) ORDER BY candidate_id, dist`, which likely bypasses the HNSW index. Profile vectors are never checked for model or version, so a model change leaves stale vectors (`matching._backfill_missing_embeddings` fills NULLs only). | Add a distance floor and a `ts_rank` floor. Order by distance first in a subquery. Add profiles to `rag/repair.stale_chunks`. |
| **R10** | Fairness | **Ties are broken by arrival order.** Verdicts take three values, so pre scores tie often, and `order_by_sql` then ranks earlier applicants higher. | Break ties by a stable random key per job, recorded in provenance. |
| **R11** | Speed | **BD AI Reach runs inside the request** with the DB session held (`api/bd.py`, `ai_reach_search`; `web_research.SEARCH_BUDGET_SECONDS = 61.0`, though the docstring says 30 s). | Dispatch it as a task and poll, like every other slow job. |
| **R12** | Grade influence | **A model decides which area an answer counts toward.** The V-HINT tagging call routes answers to parameters (`vhint/grading.py` docstring). A wrong tag moves evidence between parameters. | Tag at paper-writing time, when the question's Skill is known, and store it on the question. |
| **R13** | Groundedness of evaluation | **The judge panel shares a publisher with the product** (`openai/gpt-oss-*` in `groq.py`), and the `NOISE_BAND` evidence (W7.2) is not in `docs/verification/`. | Use only independent-publisher judges, and record the noise measurement. |
| **R14** | Rule 5 and 6 (one path, no silent fallback) | Dead or double paths: `services/prompt_cache.py` has no caller in `app/` (prompt caching, fix 8, is **decided, pending**); `triangulation` task has no caller; a second JD generator (`generate_job_description`) returns a template with no `generated_by_ai` flag; `rewrite_team_review` swallows errors with `pass`; `answer_classification.classify` defaults to "substantive" on failure (old engine). | Delete the unused paths. Flag every template as such. |
| **R15** | Robustness | The vendor shape check runs once per model path (`vendor_contract`, the `_checked` memo). A later shape change parses to an empty string. Raw BGV reply text sits in the SQS payload and `background_jobs.payload` for 30 days (`inbound_mail.py`). | Check shape on every response (it is cheap). Pass the inquiry id, not the text. |

### Documents that disagree with the code

| Document says | Code does |
|---|---|
| The brief for this guide and the 2026-11-29 direction: LLMs on Bedrock | OpenAI and Voyage directly (A-32, 2026-12-08); no Bedrock in code |
| `AI_RUNTIME.md`: index sweeps hourly | Terraform: nightly at 02:00 IST |
| `BACKGROUND_WORK.md`: paper writing on `worker` (120 s) | `Queue.SCORING` on `worker-long` |
| `rag/reranker.py` "WHERE IT RUNS": `run_matching` | Matching never calls the reranker |
| `RETRIEVAL.md`: matching is "becoming services/yukti" | It already is |
| `jury.py` docstring: no live judge, empty panel | `configured_jurors` builds a panel when keys are set |
| `evaluation/dataset.py`: `fixtures/evaluation_cases.json` | The file does not exist; `load` treats it as empty |

---

## 16. Where to go next

| You want to | Open |
|---|---|
| Change which model a task uses | `backend/app/config/llm_providers.py`, then `tests/test_llm_task_routing.py` |
| Add a prompt | `backend/app/prompts/`, then register it in `tests/test_ctc_never_in_prompt.py` |
| Understand a model call | `backend/app/services/llm_router.py`, `invoke_llm` |
| Change AI Match | `backend/app/services/yukti/` |
| Change the paper | `backend/app/services/assessment_paper/` |
| Change grading | `backend/app/services/miti/` (talk to the owner first) |
| Change the report | `backend/app/services/vhint/` |
| Run the harness | `./scripts/harness.sh run --tier smoke` |
| Read the rules | [../engineering/ai-runtime.md](../engineering/ai-runtime.md) |
| See what is still open | [../decisions/OPEN.md](../decisions/OPEN.md) |
