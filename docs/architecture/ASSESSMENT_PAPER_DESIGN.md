# Assessment paper, evaluation cycles and V-HINT report 4.0: the design

**Status:** current; decided 2026-12-23, released 2026-12-24. **What to build:** [the owner's checklist](../spec/ASSESSMENT_PAPER_CHECKLIST.md). **This page:** the shared contracts. A change here is made here first, then in the code on both sides.

## 1. The chain and its gates

| Step | May start only when |
|---|---|
| Run AI Matching | `evaluation_readiness.check(job)` has nothing missing. A successful run freezes one evaluation cycle. |
| Generate the paper | The application has a cycle, and every project the candidate submitted is read (or removed). |
| Start the paper | Consent is recorded, the paper is generated and checked, and the proctoring checks passed. |
| Grade | The paper is submitted (by the candidate, by the clock, or because the session ended). |
| Proctoring report | The paper is submitted. It does not wait for grading. |
| V-HINT Analysis | The graded report and the proctoring report both exist. |
| Show or download the report | The V-HINT Analysis exists. No other gate, apart from access rights, a candidate's recorded refusal or withdrawal of consent, and removal after closure. |

Each gate is a server check with a test for both outcomes. A step that fails is repaired by the reconciler; it is never skipped.

## 2. The paper

Blueprint, fixed in code (`services/assessment_paper/blueprint.py`):

| Job | Conceptual | Case study | Coding | Focus |
|---|---|---|---|---|
| Entry Level, Junior, IT | 15 | 13 | 2 | The department's technical thinking |
| Entry Level, Junior, other | 15 | 15 | 0 | The department's technical thinking |
| Managerial | 10 | 20 | 0 | Strategic thinking: delegation, priorities, planning, own and team delivery |
| Leadership | 10 | 20 | 0 | Strategic thinking: design at scale, people, trade-offs across teams |
| CXO | 10 | 20 | 0 | Strategic thinking: direction, capital, risk, market, governance |

- IT means `role_classification` is STEM and `stem_classification.is_computing_occupation(title)` is true.
- Every Must-have skill gets at least two questions when the paper has room, and never fewer than one. The skill plan is a function of the contract and the level, so everybody on a job gets the same skills, section counts and weights.
- One coding question weighs 5. Every other question weighs 1.
- Points, 0 to 1, internal: single correct 1 or 0; multiple correct as `scoring.py` computes it (part marks, wrong ticks cancel right ones, never below 0); case study strongest 1, acceptable 0.7, weak 0.3, harmful 0; coding the reviewer's banded judgement; blank 0.
- The clock is 60 minutes on the server. A proctoring pause moves `deadline_at` by the length of the pause.
- `composition_json` records the blueprint, the skill plan, the bank and personal split, the checks and every degradation.

Tables: `assessment_conversations` (mode `paper`), `assessment_cases`, `candidate_questions`, `assessment_answers`, `question_bank_items` (migration 0165). Payloads: `assessment_formats/types.py`.

### Candidate API (`api/assessment_paper.py`)

`GET /assessments/papers/{link_id}` and every write below answer with `PaperView`:

```ts
type PaperView = {
  state: "waiting_projects" | "preparing" | "failed" | "ready" | "in_progress" | "finished";
  message: string | null;               // a sentence shown as written
  job_title: string; level: string;
  minutes: 60;
  server_now: string; deadline_at: string | null; remaining_seconds: number | null; paused: boolean;
  sections: { key: "conceptual" | "case_study" | "coding"; label: string; count: number }[];
  items: {                               // the navigator, in paper order
    id: string; number: number; section: string;
    case_id: string | null; case_part: number | null;
    status: "current" | "unseen" | "marked" | "submitted" | "locked";
  }[];
  question: null | {                     // the one question on screen
    id: string; number: number; section: string;
    type: "mcq_single" | "mcq_multi" | "case_single" | "coding";
    prompt: string; payload: object;     // types.candidate_view, never a key
    case: null | { id: string; title: string; situation: string; part: number; parts: number };
    saved_answer: object | null; status: "current" | "marked";
  };
  marked_count: number; submitted_count: number;
  submit_reason: "candidate" | "time_up" | "session_ended" | null;
};
```

| Call | Body | Does |
|---|---|---|
| `POST /papers/{link_id}/start` | none | Starts the clock once. A second call returns the running paper. |
| `GET /papers/{link_id}/questions/{question_id}` | none | Opens a marked question. 409 for a submitted, unseen or locked one. |
| `PUT /papers/{link_id}/questions/{question_id}` | `{answer: object \| null, action: "submit" \| "mark" \| "save"}` | `submit` is final and needs an answer. `mark` keeps the choice for later and moves on; in a linked case it marks the whole case. `save` keeps a draft on the current or marked question. Moves to the next open question. |
| `POST /papers/{link_id}/submit` | `{confirm: true}` | Ends the paper. Marked questions with a saved choice are counted. |

The old conversation routes stay only for a conversation already started before the release.

## 3. Evaluation cycles

`job_evaluation_cycles` (migration 0166): id, tenant_id, job_id, version, content_json, digest, inputs_changed_at, created_by, created_at, task_id. The content never changes after insert. `job_candidate_links.evaluation_cycle_id` binds an application at its first matching.

`GET /jobs/{job_id}/evaluation-readiness`:

```ts
type Readiness = {
  ready: boolean; checked_at: string;
  groups: { key: "company" | "people" | "leadership" | "hiring_team" | "job" | "skills" | "report";
    label: string; complete: boolean;
    items: { key: string; label: string; complete: boolean; detail: string | null;
      owner: string | null; owner_role: string | null; href: string | null;
      completed_by: string | null; on_behalf_of: string | null }[] }[];
  cycle: { version: number; created_at: string } | null;
  inputs_changed: boolean; changed: string[];
};
```

`POST /matching/jobs/{job_id}/run` repeats the check under a lock and answers 409 with `{detail, readiness}` when something is missing. The body may carry `{new_cycle: true}` when `inputs_changed`.

## 4. V-HINT report 4.0

One payload feeds the screen, the server PDF and the demo PDF: `GET /vhint/links/{link_id}` returns `VHintReport`. Older reports are turned into the same shape on read (`services/vhint/legacy.py`) from their recorded findings.

```ts
type Match = "Highly Matching" | "Matching" | "Partly Matching" | "Not Matching" | "Not assessed";
type Confidence = "Strong evidence" | "Moderate evidence" | "Limited evidence";
type Evidence = { source: "Resume" | "Assessment" | "Coding" | "Project" | "Employer input" | "Candidate input" | "Document";
  status: "Verified" | "Candidate-reported" | "Employer-reported" | "Document-supported" | "Observed in assessment" | "Pending" | "Contradictory";
  text: string };
type Line = { name: string; grade: Match; finding: string; evidence: Evidence[] };
type VHintReport = {
  report_version: "4.0"; from_earlier_assessment: boolean;
  header: { title: string; subtitle: string; company: string; legal_name: string;
    confidentiality: string; report_date: string; candidate_reference: string; job_reference: string };
  candidate: { name: string; headline: string | null; facts: { label: string; value: string }[] };
  job: { employer: string; title: string; level: string; location: string | null; reporting_line: string | null;
    compensation: string | null; joining_requirement: string | null };
  scale: { grade: Match; meaning: string }[];
  overall: { grade: Match; recommendation: string; narrative: string; confidence: Confidence;
    radar: { key: string; label: string; grade: Match }[];
    strengths: string[]; gaps: string[]; focus: string[]; must_have_note: string | null };
  parameters: {                          // exactly four, in this order
    key: "job_requirements" | "functional_alignment" | "business_match" | "performance_outcomes";
    label: string; purpose: string; grade: Match; confidence: Confidence; coverage: string;
    chart: { label: string; grade: Match }[];
    groups: { key: string; label: string; grade: Match; remarks: string; lines: Line[] }[];
    aligned: string[]; partial: string[]; gaps: string[]; contradictions: string[]; assumptions: string[];
    remarks: string; probes: string[] }[];
  joining: Prediction; stay: Prediction;
  proctoring: { status: "No flags observed" | "Flagged for review" | "Not captured" | "Not enabled";
    summary: string; checks: { label: string; status: string }[];
    events: { at: string; label: string; detail: string }[]; review_note: string | null };
  background: { status: string; employers: { employer: string; response: string; period: string; title: string;
    compensation: string; education: string; address: string; identity: string }[] };
  transcript: { note: string; sections: { key: string; label: string; items: {
    number: number; kind: string; case_title: string | null; situation: string | null; question: string;
    code: { language: string; text: string } | null; answer: string; answer_code: { language: string; text: string } | null;
    result: "Right" | "Partly right" | "Wrong" | "Strongest choice" | "Acceptable choice" | "Weak choice" | "Harmful choice"
      | "Strong solution" | "Workable solution" | "Weak solution" | "No response recorded" | null;
    correct_answer: string | null; explanation: string | null }[] }[] };
};
type Prediction = { grade: Match; likelihood: "Very High" | "High" | "Medium" | "Low" | "Not assessed"; statement: string;
  rationale: string; signals: { label: string; reading: string }[]; unknowns: string[]; probes: string[]; limits: string };
```

- `grade` appears on the overall section, each parameter, each group, each line and both predictions.
- Job-based Requirements has the groups Must-have, Nice-to-have and Capabilities, with one line for every skill of the locked contract. A skill never disappears because it has no evidence: it reads Not assessed.
- A Must-have that was not shown limits Job-based Requirements, and the overall grade, to Partly Matching. One that could not be assessed limits both to Matching, and the report names it (`services/vhint/grading.py`).
- A project explains a grade and never moves one: having none, or a weak one, lowers nothing.
- The overall grade is computed in code from the four parameters and the job level's emphasis. Joining, stay, proctoring and background never move it.
- Analysis text never names a question number or an option letter. The writer is given what each choice shows, not its letter. `text_rules` refuses a draft that breaks this.
- Compensation in the job brief is shown to the hiring team as supplied. It never enters a prompt.
- `GET /vhint/links/{link_id}/pdf` is the one download. File name `Vivekium_VHINT_<Candidate>_<JobRef>_<YYYYMMDD>.pdf`.

## 5. Hosts

| Host | Serves |
|---|---|
| vivekium.com | The public site and the sign-in page: Company, Candidate |
| app.vivekium.com | The company and candidate workspaces. `/admin` and `/bd` answer 404. |
| admin.vivekium.com | Staff sign-in, `/admin` and `/bd`, and nothing else. `noindex` on every answer. |
| demo.vivekium.com | The product's own company and candidate pages on invented data. `/admin`, `/bd` and staff sign-in answer 404. |

## 6. Quality of the paper

Held in code and checked by `backend/harness`: exact counts for every level and field; every answer key confirmed by a second model call that never sees it; every case question judged by that same reader to be work of the paper's own level, and written again when it is not (Entry Level and Junior count as one level here, and neighbours above them overlap); no two questions of one paper alike; options of similar length, so length never gives the answer away; the strongest option not in a fixed place; no question names the candidate's project; no bank item holds anything from a resume; the reading load fits the hour; levels above Junior are asked about strategy, levels below about their department's work.
