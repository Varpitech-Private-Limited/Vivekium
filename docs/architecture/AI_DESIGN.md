# AI design

**Status:** decided, pending (register A-26 to A-31 and I-43, approved 2026-11-30). **Reviewed:** 2026-11-30 (problems read from code; model facts read from vendor documentation). Nothing here is built and no model was called. Today's runtime is [AI_RUNTIME.md](AI_RUNTIME.md).

## 1. Models (A-26, A-28)

All through Amazon Bedrock, from Mumbai by global routing.

| Use | Model | Tasks |
|---|---|---|
| Deeper thinking | GPT-6 Luna (`global.openai.gpt-6-luna`) | `question_generation`, `format_composition`, `coding_question_generation`, `assessment_context`, `answer_evaluation`, `dimension_evaluation`, `triangulation`, `behavioral_assessment`, `coding_quality_review`, `report_synthesis`, `project_evidence` |
| Most tasks | Claude Haiku 5.5 (`global.anthropic.claude-haiku-5-5`) | Every other task |
| Embeddings | Amazon Titan Text Embeddings V2 | All vectors, 1024 wide |

Facts that shape the build (vendor documentation, 2026-11-30):

| Fact | GPT-6 Luna | Haiku 5.5 |
|---|---|---|
| Price per million tokens, input and output | 0.10 and 0.50 USD (doubles above 272,000 input tokens) | 0.10 and 0.50 USD on Anthropic's list up to 100,000 tokens, higher beyond; Bedrock price not read |
| Unified Bedrock conversation API | Yes | Yes |
| Answers in a fixed shape | Yes, not while streaming | Yes |
| Thinking effort | none to max, default medium | low to max, default medium; thinking counts toward the answer limit |
| Temperature | Not stated | Non-default values refused |
| Prompt caching | At least 1,024 tokens; automatic through the unified API | At least 512 tokens, up to four marked points |
| Rate quota | Each output token counts as ten | Not stated |

The vendors describe GPT-6 Luna as built for repeatable work at scale (summaries, extraction, focused questions) and GPT-6 Sol as built for demanding work, at twenty times the price. The owner chose Luna for deeper thinking. Deep tasks therefore run at high effort, and the tests of fix 14 show whether quality holds.

## 2. Approved fixes (A-30)

| # | Problem today | Fix |
|---|---|---|
| 1 | The model connector is built around one vendor's settings and answer format | The model layer of section 4; answers requested in a fixed shape |
| 2 | Thinking uses the answer limit; some limits are 256 | Effort set per task, none or low for small tasks, larger limits, a cut-off answer is a failure |
| 3 | Time and cost limits fit older models | Measure and reset |
| 4 | Search depends on Voyage | Titan embeddings; a small open-source re-ranker chosen by testing (non-commercial licences excluded) |
| 5 | Skills are graded one after another (`miti/items.evaluate_skills`) | Read evidence first, grade several skills at once under a limit, save one at a time |
| 6 | One answer can cause two or more model calls in a row | One combined call for the turn; the next question prepared while the candidate types. Grading stays separate |
| 7 | The candidate waits for the whole reply | Stream it, after the output safety check |
| 8 | No prompt caching designed for these models | Stable text first, candidate text last, caching on |
| 9 | Speech becomes text only after recording | Streaming transcription with a technical vocabulary |
| 10 | Questions ask for details "only a participant would know" | Ask why, trade-offs, failure and scaling, and tool fundamentals (S-31) |
| 11 | Nothing checks question quality | A second cheap check rejects file, line, function and bug questions |
| 12 | Project reading is shallow | Map code structure, rank the important parts, build a summary of stack, data, design and deployment (S-32) |
| 13 | Grading rewards remembered detail | Grade understanding, one criterion at a time |
| 14 | No human-checked examples | A person grades 100 to 200 sample answers; a model or prompt change must agree with them before release |
| 15 | Judge models run at an outside service | A different model family on Bedrock |
| 16 | The injection filter exists and nothing calls it | Apply it to resumes and projects; hidden text goes to a person (A-20) |
| 17 | AI cost is recorded only for assessments | Record every call (A-31) |
| 18 | A refused answer has no clear handling | Retry once, then "not assessed" for a person; never an invented score |
| 19 | Bulk work can use up the model quota | Waiting candidates go first |
| 20 | Heavy libraries slow start-up | Replace with plain code where measurement shows a gain |

The agent orchestration, retrieval system and test harness stay.

## 3. Principle (I-43)

Amazon Bedrock is the vendor and stays. The model behind a task is replaceable: OpenAI, Anthropic, Google or another model, always through Bedrock. Application code is not tied to a model or a framework.

## 4. Model layer

| Part | Rule |
|---|---|
| Tasks | Ask for a tier (deep or fast), never a model name |
| Model list | One data file: Bedrock model id, abilities (effort levels, temperature, fixed-shape answers, caching, limits) and prices with their date |
| Connector | Bedrock only, through its unified conversation API where a model supports what the task needs |
| Request and answer | One neutral shape, with token counts and finish reason normalised; a setting a model cannot take is dropped and recorded |
| Other services | Embeddings, re-ranking, speech, storage, queues, short-term store, mail, sign-in, payments and web search each sit behind a connector module |
| Guard | A test fails when a vendor library or a model name appears outside its connector or the list file |
| Changing a model | Edit the list file; it ships only after agreeing with the human-checked samples (fix 14) |

Limits: changing the embedding model means re-indexing every document.

Today (read from code, 2026-11-30): the AWS library is imported in 11 files, Redis directly in 6, LangGraph or LangChain in 3, and model names appear in 17 files outside the configuration file.

## 5. Tracking every token and cost (A-31)

| Need | Where |
|---|---|
| Each call: task, model, input, output, cached and thinking tokens, cost, time, result, company and job. No candidate text | Recorded by the model layer, extending `services/cost_telemetry.py` and the OpenTelemetry instrumentation |
| Engineer dashboard and alerts | CloudWatch, defined in Terraform |
| AWS bill by model tier | Cost Explorer with tagged Bedrock inference profiles |
| Owner's monthly AI cost | The existing provider portal |
| Accuracy | Recorded cost compared with the AWS bill monthly; the difference raises an alert |

Per-company figures come from the database, not from per-company metrics, which would be costly. Bedrock logging of full conversations stays off: it would store candidates' answers.

## 6. Account requirement

Third-party models on Bedrock need an AWS Marketplace subscription, which the Free plan excludes, so the account must be on the Paid plan with a valid payment method; Anthropic models also ask for a one-time use-case form (vendor and secondary documentation, 2026-11-30; verify in the console).
