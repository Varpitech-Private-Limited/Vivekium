# AI design

**Status:** decided, pending (register A-29 to A-32 and I-43). **Reviewed:** 2026-12-23. Section 1 is built (I-55 records the live check of Terra and Luna; Sol and Astra are not called live yet). The model list of section 4 is built (2026-12-26). The rest is not, except where [the project evidence specification](../spec/PROJECT_EVIDENCE_INTELLIGENCE.md) and [the AI rules](../engineering/ai-runtime.md) say so. Today's runtime is [AI_RUNTIME.md](AI_RUNTIME.md).
## 1. Models and vendors (A-32)

Owner decision, 2026-12-08, final: models and embeddings are called directly from OpenAI and Voyage. No Anthropic model is used.

Every model id, tier, ability and dated price is in one data file, [`backend/app/config/model_registry.json`](../../backend/app/config/model_registry.json) (I-43, built 2026-12-26). A task names a tier, never a model id. Sol and Astra were approved by the developer on 2026-12-26 and have not been called live.

| Tier | Use | Model | Key (environment variable) | Vendor |
|---|---|---|---|---|
| Luna | Extraction and classification; short writing behind the writing harness (section 4) | `gpt-6-luna` | `OPENAI_GPT_LUNA` | OpenAI |
| Terra | Judgment and writing | `gpt-6.1-terra` | `OPENAI_GPT_TERRA` | OpenAI |
| Sol | Rubric writing, and a third grade when two Terra grades disagree | `gpt-6.2-sol` | `OPENAI_GPT_SOL` | OpenAI |
| Astra | Offline only: prompt optimisation and draft adjudication; no live product task | `gpt-6.3-astra` | `OPENAI_GPT_ASTRA` | OpenAI |
| | Embeddings, 1024 wide | `voyage-4` (alternatives measured in section 7) | `VOYAGE_CONTEXT_4` (named after `voyage-context-4`, which is not the model in use) | Voyage |
| | Reranking | `rerank-3` by default, `rerank-2.5` selectable until it retires (`RETRIEVAL_RERANK_MODEL`, section 7); production runs the lexical pass (`RETRIEVAL_RERANKER=lexical`) | `VOYAGE_RERANK_2_5` | Voyage |

Open on this section:

- **Task split.** Which tasks run on `gpt-6.1-terra` and which on `gpt-6-luna` is V-43: terra judges and writes; luna extracts and classifies; grading uses a model other than the one that extracted the answer. The rule in `.env.example` that the extraction model must not evaluate is kept.
- **Naming.** The models are `gpt-6.1-terra` and `gpt-6-luna` (V-52, corrected by I-55). The code and `.env.example` use the same names. The Bedrock identifiers are withdrawn with A-32.
- **Where data is processed.** OpenAI and Voyage are outside India. Candidate text sent to them leaves India; the privacy text says so (V-44).

Evaluation judges are a separate panel at an outside service (Groq), used only for evaluation and never on a candidate's answer (see [AI_RUNTIME.md](AI_RUNTIME.md)).

## 2. Approved fixes (A-30)

| # | Problem today | Fix |
|---|---|---|
| 1 | The model connector is built around one vendor's settings and answer format | The model layer of section 4; answers requested in a fixed shape |
| 2 | Thinking uses the answer limit; some limits are 256 | Effort set per task, none or low for small tasks, larger limits, a cut-off answer is a failure |
| 3 | Time and cost limits fit older models | Measure and reset |
| 4 | Search depends on a single embedding model | Voyage embeddings (A-32); the reranker is checked by testing |
| 5 | Skills are graded one after another (`miti/items.evaluate_skills`) | Read evidence first, grade several skills at once under a limit, save one at a time |
| 6 | One answer can cause two or more model calls in a row | Closed 2026-12-23 for the paper (W-89). With the AI interview (W-106, released 2026-12-25) an answer the guard flags is confirmed by one model call, and the next question is written ahead by a dispatched task, not in the answer's request |
| 7 | The candidate waits for the whole reply | Stream it, after the output safety check |
| 8 | No prompt caching designed for these models | Stable text first, candidate text last, caching on |
| 9 | Speech becomes text only after recording | Closed: since W-106 (released 2026-12-25) speech is streamed to text as the candidate speaks, and nothing is recorded |
| 10 | Questions ask for details "only a participant would know" | Ask why, trade-offs, failure and scaling, and tool fundamentals (S-31) |
| 11 | Nothing checks question quality | Released 2026-12-24: code rules and a second model call that answers without the key (W-90) |
| 12 | Project reading is shallow | Map code structure, rank the important parts, build a summary of stack, data, design and deployment (S-32) |
| 13 | Grading rewards remembered detail | Grade understanding, one criterion at a time |
| 14 | No human-checked examples | A person grades 100 to 200 sample answers; a model or prompt change must agree with them before release |
| 15 | Judge models run at an outside service | A different model from the one being judged; the judge panel is evaluation-only |
| 16 | The injection filter exists and nothing calls it | Apply it to resumes and projects; hidden text goes to a person (A-20) |
| 17 | AI cost is recorded only for assessments | Record every call (A-31) |
| 18 | A refused answer has no clear handling | Retry once, then "not assessed" for a person; never an invented score |
| 19 | Bulk work can use up the model quota | Waiting candidates go first |
| 20 | Heavy libraries slow start-up | Replace with plain code where measurement shows a gain |

The agent orchestration, retrieval system and test harness stay (A-32).

## 3. Principle (I-43)

Vendors are OpenAI for models and Voyage for embeddings and reranking, called directly (A-32, 2026-12-08). The model behind a task is replaceable within the connector layer. Application code is not tied to a model or a framework.

## 4. Model layer

| Part | Rule |
|---|---|
| Tasks | Ask for a tier (luna, terra, sol, astra), never a model name. Code picks the tier, never a model's confidence |
| Model list | One data file, `config/model_registry.json`: per model the tier, key, accepted effort levels, fixed-shape answers, caching, batch, and prices dated 2026-12-26 with their source; per task the tier, effort, completion limit and whether a person waits |
| Effort | Each task's `reasoning_effort` is in the registry and is sent when `LLM_REASONING_EFFORT` is on (default on, verified live 2026-12-26 in [the smoke record](../verification/HUMALLIGENCE_LIVE_SMOKE_2026-12-26.md)); a value the model rejects is never sent (Luna and Terra reject `minimal`; Sol and Astra are listed without `none` and `minimal`, unverified). A task above `none` effort has a completion limit of at least 2048, because thinking tokens count against it (fix 2) |
| Prompt caching | Stable instruction text first, candidate text last; a correction on retry goes after the candidate turn (`tests/test_llm_prompt_prefix.py`). Cached input is priced at the registry's cached rate in every estimate, and the owner's cost summary reports the saving at each record's snapshotted rates (fix 8) |
| Batch | `services/llm_batch.py` (built 2026-12-26, M6): one JSONL file per model built with the router's own payload, submitted to the Batch API, polled, applied by `custom_id`, each answer traced at the registry's batch price. Opt-in `run_batch` helper only; intended callers (bulk rescoring, context prefixes, evaluation runs) are later changes |
| Connector | One module per vendor: OpenAI for models, Voyage for embeddings and reranking |
| Request and answer | One neutral shape, with token counts and finish reason normalised; a setting a model cannot take is dropped and recorded. Fixed-shape answers: every JSON call has a schema in `config/output_schemas.py` (a task with several shapes names its schema at the call), sent as a strict `json_schema` when `LLM_STRICT_JSON_SCHEMA` is on (default on, verified live 2026-12-26). `tests/test_llm_output_schemas.py` reads every `response_format_json=True` call from the source and fails one that resolves no schema. Four per-call-keyed shapes (Miti per-competency bands, V-HINT tagging, writing, join and stay) are sent as non-strict schemas. The callers' validators still decide meaning |
| Other services | Speech, storage, queues, short-term store, mail, sign-in, payments and web search each sit behind a connector module |
| Guard | A test fails when a vendor library or a model name appears outside its connector or the list file |
| Changing a model | Edit the list file; it ships only after agreeing with the human-checked samples (fix 14) |

Routing (built 2026-12-26; the full table is the registry, transcribed in `tests/test_llm_task_routing.py`):

| Tier | Tasks |
|---|---|
| Luna | extraction, BGV reply extraction, context prefix; JD writing (`jd_generation`) and the BGV verification email (`email_composition`) behind the writing harness below |
| Terra | skills, assessment context, leadership draft, Yukti matching, the interview turn and its questions, answer, dimension and coding evaluation, triangulation, project evidence, the report, remarks, gap probes, company research, BD reach |
| Sol | `rubric_writing` and `answer_adjudication` (a third grade when two Terra grades disagree, sit on a band edge, or a must-have is about to fail). Registered; their callers are another lane's |
| Astra | offline only: `prompt_optimisation`, `draft_adjudication` |

**The writing harness (built 2026-12-26).** A writing task runs on Luna only inside it: code fixes the layout and fills every fact slot (names, dates, employer, titles, skills, years, the reporting line, the subject line); the model writes only the prose slots under a strict schema (`jd_document_prose`, `bgv_verification_email_body`); `generation_sufficiency` decides before the call which slots are backed, and nothing backed means no call; after it `services/writing_harness` checks every slot (no em or en dash, house banned phrases, length, no heading, no number the facts lack, no email or web address) and each caller checks its required facts are present. One corrective retry through `agent_loop`, then the template, labelled as the template (`generated_by_ai = False`, the JD's `TEMPLATE_NOTICE`). No "small form filling" task exists in the registry; the nearest, `leadership_draft` (three fields drafted from the Company Profile), stays on Terra. Details: [AI rules](../engineering/ai-runtime.md), "Model output is untrusted".

`invoke_llm(..., tier_override=...)` is refused unless the call is inside `llm_router.evaluation_run()`, which only `app/evaluation/` may enter: the comparison runner puts Luna, Terra and Sol on the same cases.

Limits: changing the embedding model means re-indexing every document.

Measured on 2026-11-30 (before A-32, so the figures describe the code as it was): the AWS library was imported in 11 files, Redis directly in 6, LangGraph or LangChain in 3, and model names appeared in 17 files outside the configuration file. These are re-measured in the build.

## 5. Tracking every token and cost (A-31)

| Need | Where |
|---|---|
| Each call: task, model, input, output, cached and thinking tokens, cost, time, result, company and job. No candidate text | Built 2026-12-26 (O1): `llm_router.invoke_llm` and `embeddings.embed` trace every call once it ends, success or failure. Always one `ai.call task= tier= model= outcome= in= cached_in= out= effort= retries= cost_usd= tenant=` log line (CloudWatch metric filters match that prefix); with `AI_CALL_TRACES` on (default off) also one `agent_execution_traces` row (`agent_type` `model_call`, migration 0171) written in the background in its own short session (never inside the caller's deadline; the worker drains pending writes before its loop closes), a failed write logged and never fatal; a call its caller cancelled is traced as `cancelled`. The company comes from `core.db.tenant_scope`, the worker's tenant session, a tracked job's own row, and the candidate interview route; the application (`link_id`) from a job on one application. Thinking tokens are inside the output count |
| A company's daily AI budget | Built 2026-12-26 (S5) inside the W-34 caps, `services/ai_caps.py`: `AI_DAILY_BUDGET_USD_PER_COMPANY` (default 20, 0 disables) against today's model-call traces (India day), so it needs `AI_CALL_TRACES` on. `admit` defers a capped job over it to midnight like the item cap; the router checks every other call against its worst case and raises `SpendCapDeferred`, which the worker runtime turns into the same deferral for a tracked job. A candidate's live turn and the scoring of a finished assessment are never refused: they log `ai.spend_cap_exceeded_live tenant=...`. Voyage calls are unpriced in the registry, so they count nothing yet |
| Engineer dashboard and alerts | CloudWatch, defined in Terraform |
| AWS bill | Cost Explorer, for the AWS services only |
| Vendor bills (OpenAI and Voyage) | Reconciled monthly against the recorded cost; a difference raises an alert |
| Owner's monthly AI cost | The existing provider portal |

Per-company figures come from the database, not from per-company metrics, which would be costly. Storing full model conversations stays off: it would keep candidates' answers. Each vendor's retention setting is recorded in `docs/verification/`, with zero retention where the vendor offers it (V-44).

## 6. Keys and accounts

- The owner creates the OpenAI and Voyage keys. They are never written into a file in the repository (repository rule) and are never pasted into chat.
- Local development reads them from the user's environment variables (`OPENAI_GPT_TERRA`, `OPENAI_GPT_LUNA`) and from `.env` (gitignored) for the Voyage key.
- Production: Secrets Manager entries are planned (suggested names `vivekium/openai-api-key` and `vivekium/voyage-api-key`). The names are not confirmed by the owner and are not wired to any service yet.

## 7. Retrieval and reranking

**Status:** current, as built in `services/matching.py` and `services/rag/`. Reviewed 2026-12-26.

- **One vector space.** AI Matching's semantic stage reads only profile vectors stamped with `EMBEDDING_MODEL` and `EMBEDDING_CONTRACT_VERSION` (AI-04). A vector from another model, another contract or with no stamp is excluded and the count logged (`matching.semantic_stale_excluded`); `scripts/reembed.py` re-embeds them. A linked candidate is read by Yukti whatever their vector says.
- **Fusion.** AI Matching fuses its semantic and keyword candidates with the one Reciprocal Rank Fusion, `rag.retrieval.fuse` (k=60), so a person both stages found leads; before 2026-12-26 it kept union order. Every live application joins the pool after the fused list; retrieval never decides who is read.
- **Reranker model.** `RETRIEVAL_RERANKER=voyage` calls the model named by `RETRIEVAL_RERANK_MODEL`: `rerank-3` (default; Active since 2026-09-29) or `rerank-2.5` (Legacy, deprecated 2027-06-01, retired 2027-09-01). Measured live on 2026-12-26 by `app/scripts/compare_rerankers.py` on the 60-query synthetic retrieval golden set ([record](../verification/HUMALLIGENCE_BUILD_2026-12-26.md)): nDCG@10 lexical 0.475, rerank-2.5 0.728, rerank-3 0.722; recall@5 0.461, 0.708, 0.750. The two cross-encoders tie and both far beat the lexical pass, so the default model is the Active one. Production still runs `RETRIEVAL_RERANKER=lexical` (the code default; Terraform does not set it): turning the cross-encoder on is the next step, once the `VOYAGE_RERANK_2_5` key is confirmed in Parameter Store. The rerank API has no instruction field, so a caller's instruction (a skill's evidence line) is prefixed to the query (`reranker.instructed_query`); the lexical pass never reads it.
- **Alternative embeddings (decided, pending).** `services/embedding_variants` embeds documents and queries by a variant of three settings (`EMBEDDING_DOCUMENT_MODEL`, `EMBEDDING_QUERY_MODEL`, `EMBEDDING_CONTEXTUALIZED`; defaults voyage-4, voyage-4, false, which is today). Two candidates, both Active at the vendor (checked 2026-12-26): `voyage-4-large` documents with `voyage-4` queries (one shared space), and `voyage-context-4`, served by `/v1/contextualizedembeddings` rather than `/v1/embeddings` (which is the likely reason the 2026-08-31 call to `/v1/embeddings` was refused; not re-verified). `app/scripts/compare_embeddings.py` scores them on the golden set; the live run is pending. Nothing writes vectors through the module: switching needs the index writer to call it grouped by source document, the provenance stamp and the read filters to name the model, an entry in `config/llm_providers`, and a full re-embed.
