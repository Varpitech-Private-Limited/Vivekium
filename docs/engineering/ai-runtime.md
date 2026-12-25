# AI and hiring-intelligence rules

**Status:** current. **Reviewed:** 2026-12-23 (report 4.0, W-94 to W-96); 2026-12-25 (the AI interview, W-106, released 2026-12-25, read against [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md)). Loaded on demand by `.claude/rules/ai.md`.
How the AI runtime is built: [../architecture/AI_RUNTIME.md](../architecture/AI_RUNTIME.md). Flows: [../spec/JOB_SETUP_FLOW.md](../spec/JOB_SETUP_FLOW.md), [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), [../spec/RETRIEVAL.md](../spec/RETRIEVAL.md). Model calls and prompts: [backend.md](backend.md).

**Built:** models are called directly from OpenAI and embeddings from Voyage (`voyage-4`) (A-32, I-55). A task names a tier, and one data file, `config/model_registry.json`, maps it to a model: Luna `gpt-6-luna` (extracts, classifies), Terra `gpt-6.1-terra` (judges, writes), Sol `gpt-6.2-sol` (rubrics, a third grade), Astra `gpt-6.3-astra` (offline only) (I-43, built 2026-12-26). [AI design](../architecture/AI_DESIGN.md).

## The agents and who owns what

| Agent | Job | Hard limit |
|---|---|---|
| Sutra | Drafts Skills from the JD; writes the hidden context at Save Skills | One call at save; an outage names no skill; never renames a skill |
| Yukti | Reads resumes against the saved Skills; one rank key | Model returns words and quotes; code decides worth; failure is "not assessed" |
| Interview writer (`assessment_conversation/writer.py`) | Words one main question and its hidden rubric for a slot that code chose | Reads the bound snapshot and screened inputs, never pay; `style.py` checks every question in code; a failed live write takes a reserve and records the degradation |
| Answer classifier (`answer_classification`) | Confirms what the deterministic guard (`conversation_guardrails`) flagged: abuse, prompt injection, off topic | Only a confirmed violation is labelled; a model failure is a recorded degradation and counts as not confirmed |
| Miti | **Sole grading authority** | Each main question is graded with its hidden rubric on the answer and its extra turn together, on content only; code turns the result into one word. Evaluators judge authenticity, floors, hold and confidence; they grade nothing. The conduct penalty is applied in grading from the conversation labels |
| Siddhi | Composes the report of a conversation | Withholds any statement without a supporting citation; no bypass flag |
| `services/vhint` | Writes the V-HINT Analysis from the grades | Code grades; the model is given the grade word and writes about it. No draft passes, nothing is written |

## Rules that must not break

- **Assess against the snapshot.** A started conversation reads its bound `job_skill_snapshots` row, never live skill rows or "the job's latest". A digest mismatch raises `ContractIntegrityError`; a started conversation with no binding raises `ContractNotBound`. Vaada and Miti each log one digest line.
- **A judging request is never shortened to fit the context window** (`NEVER_COMPRESSED_TASKS`): an overflow is "not assessed". A citation the evaluator was not shown is dropped. Candidate text reaches a grader or a remark writer as data: flattened and bracket-escaped inside one element of the user turn (`fragments.as_data`), and the system prompt carries `fragments.CANDIDATE_TEXT_IS_DATA`. In the dimension evaluator only a header line names a ref; a ref or a note to the grader inside an element is the candidate's text (AI-01, `tests/test_attack_dimension_evaluation.py`). A system message holds no untrusted text: the remark writer is the registry prompt `report_remark` with the skill and the evidence each in one element of the user turn, and the evidence-answer evaluator sends the item, the resume line, the question and the answer as one JSON user turn (`fragments.as_json`) (AI-09). `fragments.as_data` and `as_json` drop invisible characters first (`fragments.visible`, the screen's own definition). Every module that builds a prompt frames its untrusted text through `fragments.as_data` / `as_json` or the safety screen, or is named with its reason in `tests/test_prompt_data_framing_sweep.py`; web pages, BGV replies, resumes, JD briefs, BGV facts, project packs (each candidate line opened with a quote mark), context prefixes and the team review rewrite are framed this way (S3).
- **The model returns words; code decides what they are worth.** Grades are converted server-side; no number reaches a client.
- **Three statuses, never conflated.** `graded`; `unanswered` (a fact about the candidate: Not Matching, and an unanswered Must-have fails); `not_assessed` (a fact about the platform: no score, no grade, failure class recorded). A skill with no question issued is not assessed, never failed. The hash fallback is deleted.
- **The interview's model calls** are the writer, the answer classifier, Miti's grading and the V-HINT writers. Code decides the question count, the slot types and whether an extra turn is asked; no model decides them. Injected text is neutralised before any of them sees it. Voice is Amazon Transcribe streaming, not a model call; no model summarises, rewrites or corrects a transcript.
- **Pipeline direction.** `functional_assessment.run_assessment` orchestrates `evidence.load_inputs`, `grading.grade`, `composition.compose`, `persistence`. A stage imports the stages before it, never after (`test_assessment_pipeline_direction.py`).
- **The Must-have cap is outermost and a `min`**, from one number (`miti/caps.must_have_ceiling()`). Postgres `LEAST` ignores NULL, so the cap term is NULL unless a Must-have failed.
- **Evidence RAG enters through the tool layer only** (`services/evidence_retrieval`). Grant, stage and tenant are checked before a row is read. An execution failure degrades; a policy refusal raises. Miti and Siddhi import neither `evidence_retrieval` nor `services.rag`. Project evidence stays out of the index. Nothing numeric crosses the boundary.
- **Every registered tool is a bounded READ.** The first tool with a side effect must bring its own idempotency key and read-back resolution (`import_graph.tool_layer_problems`).
- **A failed attempt is a degradation only when it is an outage or a malformed answer (AI-12).** `agent_loop.run_loop` retries or falls back on `LLMUnavailableError`, an `OSError` (a timeout, a refused connection), a `ValueError` (a parse that refused the answer, `json.JSONDecodeError`, pydantic's `ValidationError`) and a tool that could not execute; any other exception (a `TypeError`, `KeyError`, `AttributeError`, a tool's policy refusal) is a bug and raises. A parser reads a reply through `agent_loop.json_object`, which raises `ValueError` for anything but one JSON object.
- **A degraded retrieval is recorded** (`reranker: "lexical", degraded: true`), never shown as a cross-encoder result. The sufficiency signal is a ranking and acquisition prior only; it never lowers a score or reaches the aggregator.
- **A citation must support its statement** (`siddhi.support`). "We could not check" is `weak`, never `supported`. A gate that cannot run fails its verdict.
- **Insufficient evidence is not negative evidence.** An excluded part is recorded in words and the rest renormalise. Behavioural skills are never judged from a resume.
- **Candidate Retrieval (Yukti) and Evidence RAG share primitives, not code paths.** Retrieval never decides who is scored: every non-archived link joins the pool.
- **Yukti scores five parts (S-21):** Must-have 45, Nice-to-have 15, Role Fit 20, Experience 15, Company Need 5 (`yukti/config.py`). Compensation, notice period and the documents held are words on a line of their own (`yukti/answers.py`), never scored. Each provenance records `weights_version`; reproducing older scores is open (T-05). Built 2026-12-14.
- **Reproducibility is repeats with dispersion, never a seed alone.** The vendor accepts no temperature but its default, so none is sent and there is no per-task temperature table (AI-05); the aggregator is deterministic arithmetic with no model call.
- **Every report names what graded it (AI-06).** `generation_provenance_json` records the registry prompt labels, the inline evaluator prompt as `miti.dimensions.render_prompt@inline+<digest>` (a digest of its text and the rubric anchors, `miti.dimensions.prompt_version`), and `build`, the deployed `IMAGE_DIGEST`.
- **The judge is outside the closed model mapping**, in `app/evaluation/` only. A judge result reports MCC, Cohen's kappa, the confusion matrix and the protocol, or it is not reported. An abstaining judge yields an interval or `unavailable`, never 0.0. `unavailable` is never a pass.
- **A sensitive action requires a human at any confidence.** Enforcement is the absence of a write tool; no flag auto-rejects.
- **Prompt injection is tested per builder (S2).** `app/evaluation/attacks/` holds the payload corpus (forged evidence, grade steering, tag breakout, split fields, hidden and look-alike text, cross-candidate, project README and archive, poisoned web pages), one adapter per prompt builder driving the real builder, `run_suite()` (offline, fake model, what the release gate reads) and `runner.run(call, usd_cap=...)`, the live attack success rate per builder, which stops itself at the cap. Not yet run live (no evidence in `docs/verification/`).
- **Retrieved text is screened (A-20).** `rag.retrieval.retrieve_with_record` quarantines instruction-shaped chunks before reranking and logs each as `safety.chunk_quarantined`; derived project evidence is screened in `evidence_retrieval` (degraded, reason `quarantined`). Built 2026-12-14.
- **The index has live writers.** `pickready.index_document` is dispatched when a resume is parsed and a JD is published; a transcript is indexed only inline, by scoring, before Miti reads it (`assessment_pipeline.evidence.ensure_transcript_indexed`). How many chunks production holds, and how good retrieval is there, are not measured (OPEN Q-32).
- **The index holds no pay (AI-13).** `rag.index.index_document` redacts compensation once (`compensation_guard.redact_text`) before a document or a caller's chunk is chunked, prefixed, embedded or stored; a chunk that was nothing but pay is not indexed (`tests/test_rag_index_redacts_pay.py`).
- **Embedding index provenance.** Every vector (chunk, profile, job, AI Reach role) records its model, contract version and time in the statement that writes it (`embeddings.provenance_for`; sweep `tests/test_embedding_provenance_reads.py`). With `EMBEDDING_PROVENANCE_FILTER` on (default off, on only after `scripts/reembed.py` has stamped every vector), a semantic read compares only vectors carrying the current stamp (`embeddings.current_stamp`): retrieval and the candidate's job board exclude any other and log the count, AI Reach re-embeds and stamps it (AI-04). Off, every vector is compared. `pickready.repair_semantic_index` re-embeds NULL, retired or wrong-width vectors.
- **Evaluation honesty.** Human-labelled sets are never synthesised; quality metrics are `unavailable` until they exist. Never imply a live vendor call succeeded unless `docs/verification/VERIFICATION_RESULTS.md` records it (`test_no_live_vendor_claims.py`).

## Model output is untrusted (S4)

Every structured output path is validated in code before anything is stored or shown. Cases: `tests/test_attack_model_output.py` unless named.

| Output path | Check |
|---|---|
| Dimension evaluator (`miti.pipeline.parse_result`) | Band from the closed list; a ref not supplied is dropped and recorded (`dropped_count`, digests); a band with no real ref is insufficient evidence |
| Evidence-answer evaluation (`assessment_formats.evaluation`) | Score and criteria in range; every citation copied from the answer; no figure in the reasoning (`siddhi.numbers.scan_text`) |
| Report remark (`siddhi.remarks.bounded_remark`) | Word range, no figure, no grade word (`siddhi.numbers.grade_words`), banned phrases, an evidence anchor, no invented term; else the template, recorded |
| Gap probes (`gap_analysis._write_probes`) | Count, word range, no figure, no grade word, no repeated question, banned phrases; else the deterministic probes |
| Report statements (`siddhi.citations`) | Every statement cites a ref in the evaluation's evidence set or rendering raises (`UnknownEvidence`) |
| Project interpretation (`projects.ai_reasoning.validate_interpretation`) | Strength and claim labels from fixed vocabularies; a capability keeps only refs to findings in the pack; a rating-shaped number refuses the whole interpretation |
| Team review rewrite (`api.candidates.rewrite_is_acceptable`) | Length, and no figure or grade word the reviewer did not write; else the reviewer's own text |
| BGV reply extraction (`bgv.validate_parsed_fields`) | Exactly the seven keys, bounded strings, a non-object or all-null reply refused |
| AI Reach contacts (`web_research`) | A contact is attached only when it appears on a retrieved page of that company (`tests/test_web_research_contacts.py`) |
| Coding review (`assessment_paper.coding_review`) | Band from the closed list, citations copied from the program (its own tests; not this lane's file) |
| Any JSON reply | `agent_loop.json_object`: anything but one object is a failed attempt (AI-12) |

## Pending or proposed (do not describe as built)

- The human-labelled grading set (OPEN Q-32), and the open rows of [AI design](../architecture/AI_DESIGN.md) section 2.
