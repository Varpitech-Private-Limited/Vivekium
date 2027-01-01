"""The golden end-to-end journey (CONTRACT v4 item 1), driven once, used twice.

ONE DRIVER, TWO JUDGES
-----------------------
`tests/test_golden_journey.py` and the harness scenario
`integration_golden_journey.yaml` drive THIS sequence. Two copies of a forty
step journey would disagree within a release, and the disagreement would
surface as one of them passing a path the other no longer takes. What differs
is who is calling and who judges:

* the pytest module calls as REAL sessions (the production cookie minting path,
  no dependency override) and judges each gate from a SECOND CONNECTION the
  moment the gate is reached;
* the harness calls through its `Application` (the principal injected, as every
  harness step does) and judges the end state through its probes.

WHAT IS FAKE, AND ONLY THAT
-----------------------------
The model, at the router (`harness.doubles.golden_model`). Object storage is the
harness's in-memory S3, because it is infrastructure the CI job does not run,
like the database it does.
Everything else is the product: the routes, `require_capability`, RLS, the
proctoring gate, the dispatcher (on its `record` backend), the task bodies
(run through `runtime.run_task`, the one path to a task body), Miti, Siddhi,
Yukti and the proctoring report.

THE DEPLOYMENT IT RUNS AS (`deployment`)
-----------------------------------------
The bucket is DEPLOYMENT DATA: set for the duration of the journey, then
restored.

TWO ENDINGS
-----------
The candidate answers the last question, or leaves it and the clock ends the interview
(`expire`): the browser is gone, so the sweep the start scheduled closes it.
Everything after that is one path.

A DISPATCHED TASK IS RUN BY NAME, NEVER BY DRAINING
-----------------------------------------------------
`_run_dispatched(name)` runs every recorded dispatch of exactly that name that
has not yet run, and refuses when there is none. Draining the whole record
would run the mail worker against real SES and would hide a missing
dispatch behind whatever else happened to be queued. Each gate names the work
it expects to have been asked for.
"""
from __future__ import annotations

import io
import json
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Protocol

from app.services.vhint.join_stay import DRIVER_KEYS
from app.workers import dispatch as dispatch_mod

__all__ = [
    "GATES",
    "Client",
    "JourneyError",
    "JourneyState",
    "deployment",
    "digest_lines",
    "drive",
]

V1 = "/api/v1"
V2 = "/api/v2"
ASSESS = f"{V2}/assessments"

JD_MARKDOWN = (
    "## About the role\n"
    "Own the settlement platform end to end: reconciliation, ledgers and the "
    "services that move money between twelve partner banks.\n\n"
    "## Responsibilities\n"
    "- Design and run the reconciliation services in Python.\n"
    "- Tune PostgreSQL for the settlement ledger.\n\n"
    "## Required skills\n"
    "- Python\n- PostgreSQL\n- Payments reconciliation\n"
)

#: What the company's leaders saved before the job was created (Leadership
#: Intelligence, W-54): three fields each, in the save route's own keys.
#: Observable, job-related lines, so the compiler keeps them and they reach the
#: ranking, the questions, the scoring and the report.
LEADERSHIP_CEO = (
    "We need people who have led the response to a production incident and "
    "written the review that changed how their team worked."
)
LEADERSHIP_HEAD = (
    "Settlement engineers here have reconciled a multi bank settlement break "
    "and fixed the ledger before the next posting run."
)
CEO_FIELDS = {
    "goals": "We have to deliver settlement for two new partner banks within the year.",
    "requirements": LEADERSHIP_CEO,
    "ideal_person": "They have explained a production failure to a customer in plain words.",
}
HEAD_FIELDS = {
    "goals": "The team has to deliver a closed ledger by the first working day of each month.",
    "requirements": LEADERSHIP_HEAD,
    "ideal_person": "They have written a runbook that another engineer used during an incident.",
}
#: The department the job and its Functional Head belong to, seeded by the
#: world (a department row is what onboarding leaves behind).
DEPARTMENT = "Settlements"

#: What a run asks for beyond the skills and the leaders' input: the company's
#: facts and the locked V-HINT settings.
COMPANY_FACTS = {
    "company_name": "Harness Settlements", "headquarters": "Pune", "industry": "Fintech",
    "employee_band": "51 to 200",
}
VHINT_SETTINGS = {
    "job_grade": "Entry Level",
    # The five agreed results the company confirmed before publishing.
    "outcomes": [
        {"text": text, "definition": "What the settlement team counts as done.",
         "how_checked": "From the monthly operations report.", "result_type": kind,
         "target": target, "importance": "High"}
        for text, kind, target in (
            ("Settlement ledger closed on time each month", "Date", "First working day"),
            ("Every partner bank reconciled before the next run", "Quality level", "No open breaks"),
            ("Incident runbook usable by another engineer", "Quality level", "Used without help"),
            ("New partner banks live on the settlement platform", "Date", "Both by March"),
            ("Review written after each production incident", "Time", "Within the week"),
        )
    ],
    "results_confirmed": True,
    "grades_agreed": True,
    "pay_min_inr": 1800000,
    "pay_max_inr": 2600000,
    "join_stay": {
        "stay_horizon_years": 3,
        "needed_by_date": "2027-03-01",
        "max_notice_days": 60,
        "notice_buyout_allowed": False,
        "decision_days_after_final_round": 5,
        "role_offer": {key: {"level": "Offered"} for key in DRIVER_KEYS},
    },
}

#: The ordered gates. The pytest module judges state at every one of these,
#: the harness records each as a trajectory stage. The leaders save first
#: (2026-09-29); then CONTRACT v10's order: the JD, the skills drafted from it,
#: Save Skills,
#: the Final Job Posting preview, and publish, which LOCKS the JD and skills;
#: the start binds the snapshot publication took.
GATES = (
    "leadership_saved",
    "job_created",
    "jd_saved",
    "skills_drafted",
    "skills_saved",
    "posting_previewed",
    "job_published",
    "applied",
    "inputs_completed",
    "matched",
    "invited",
    "questions_written",
    "proctoring_opened",
    "started",
    "answered",
    "completed",
    "graded",
    "reported",
    "proctoring_reported",
    "analysis_written",
    "reranked",
    "profile_read",
)

RESUME_LINES = (
    "Meera Iyer",
    "Settlement engineer with six years on multi-bank payment switches.",
    "Built the Python reconciliation service that matches settlement files "
    "from twelve partner banks against the internal ledger.",
    "Tuned the PostgreSQL settlement ledger: partitioned the entries table and "
    "added covering indexes for the nightly reconciliation queries.",
    "Owned the rollback when a malformed settlement file broke reconciliation "
    "in production, and wrote the incident review.",
    "Introduced idempotency keys on every inbound settlement file so a "
    "redelivered file can never post twice.",
    "Led the migration of the reconciliation jobs from cron scripts to a "
    "queue based worker with retries and alerting.",
    "Mentored two engineers through their first on-call rotation on the "
    "payments platform.",
)
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
RESUME_FILENAME = "meera-iyer-resume.docx"

#: The rival applicant's resume. It opens with `golden_model.RIVAL_MARKER`,
#: which is what the scripted Yukti reading keys on.
RIVAL_RESUME_LINES = (
    "Arjun Rao",
    "Payments operations analyst with five years at a card issuer.",
    "Ran the daily reconciliation reports in Python and escalated breaks to the "
    "settlement team.",
    "Maintained the PostgreSQL queries behind the finance dashboards.",
)
RIVAL_RESUME_FILENAME = "arjun-rao-resume.docx"

#: The interview takes desktop Chrome, or Safari on a Mac; this is the browser the
#: journey's client says it is.
DESKTOP_CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
#: The per-job answer an application posts (owner 2026-12-21).
VALIDATION = {
    "role_interest": (
        "The role pairs settlement engineering with direct ownership of the "
        "reconciliation platform, which is the work I want to do next."
    ),
}

#: A complete My Profile (owner 2026-12-21: applying needs one).
PROFILE_FORM = {
    "answers": {
        "current_city": "Bengaluru",
        "total_experience": "6 Years",
        "current_ctc": "18,00,000",
        "expected_ctc": "24,00,000",
        "notice_period": "30 days",
        "joining_date": "2026-11-03",
        "documents_available": ["Aadhaar card", "PAN card", "Provident Fund account number or UAN"],
        "declaration_accepted": True,
        "declaration_full_name": "Journey Candidate",
    },
    "consent_keys": ["profile_retention", "media_and_records_access"],
}

#: A system check every browser passed.
PROCTORING_SESSION = {
    "consent": True,
    "device_context": {
        "user_agent": DESKTOP_CHROME,
        "platform": "Win32",
        "screen_count": 1,
    },
    "system_check": {
        "microphone": True,
        "browser_supported": True,
        "fullscreen_supported": True,
    },
}

#: One paste attempt. It is a note, never a warning, and must reach the
#: Conversation notes, in words.
PROCTORING_EVENT = "BLOCKED_ACTION_ATTEMPTED"

#: A ceiling on turns, never the loop condition: the SERVER's status ends the
#: loop, and a follow-up or re-ask legitimately adds turns.
MAX_TURNS = 40


def resume_docx(lines: tuple[str, ...] = RESUME_LINES) -> bytes:
    """A real DOCX, so the upload validator and the text extractor both run
    on the bytes a candidate's browser would send."""
    import docx  # noqa: PLC0415

    document = docx.Document()
    for line in lines:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@contextmanager
def _settings(**values: Any) -> Iterator[None]:
    from app.core.config import get_settings  # noqa: PLC0415

    settings = get_settings()
    prior = {name: getattr(settings, name) for name in values}
    for name, value in values.items():
        setattr(settings, name, value)
    try:
        yield
    finally:
        for name, value in prior.items():
            setattr(settings, name, value)


@contextmanager
def _swap(module: Any, name: str, value: Any) -> Iterator[None]:
    prior = getattr(module, name)
    setattr(module, name, value)
    try:
        yield
    finally:
        setattr(module, name, prior)


@contextmanager
def deployment() -> Iterator[None]:
    """Install the journey's doubles and deployment data, and restore every
    one of them on the way out, whatever happened inside."""
    from app.services import object_storage  # noqa: PLC0415
    from harness.doubles.storage import InMemoryObjectStore  # noqa: PLC0415

    with (
        _settings(s3_bucket="golden-journey-private"),
        _swap(object_storage, "_client", InMemoryObjectStore()),
    ):
        yield


@contextmanager
def digest_lines() -> Iterator[list[tuple[str, str, str]]]:
    """Every contract digest line the journey writes, as (stage, conversation,
    digest). Observed at the one function that writes the line, because the
    application's lifespan reconfigures logging when the client starts it; the
    line's FORMAT is pinned by `tests/test_assessment_contract.py`."""
    from app.services import assessment_contract  # noqa: PLC0415

    lines: list[tuple[str, str, str]] = []
    real = assessment_contract.log_digest

    def _record(stage: str, conversation_id: Any, contract: Any) -> None:
        lines.append((stage, str(conversation_id), contract.digest))
        real(stage, conversation_id, contract)

    with _swap(assessment_contract, "log_digest", _record):
        yield lines


class JourneyError(AssertionError):
    """A step answered something the journey cannot continue past."""


class Client(Protocol):
    def as_staff(self) -> None: ...

    def as_candidate(self, who: str = "candidate") -> None:
        """Act as a candidate the world seeded: `candidate` (assessed) or
        `rival` (applies and is never invited)."""

    def as_leader(self, who: str) -> None:
        """Act as a leader the world seeded: `ceo` or `functional_head`."""

    def call(self, step: str, method: str, path: str, **kwargs: Any) -> tuple[int, Any]: ...


@dataclass
class JourneyState:
    """The ids the journey created, and what each response said."""

    tenant: uuid.UUID
    staff: uuid.UUID
    candidate: uuid.UUID
    rival: uuid.UUID
    #: The seeded department the job is created in, when the world has one.
    department: uuid.UUID | None = None
    job: uuid.UUID | None = None
    link: uuid.UUID | None = None
    rival_link: uuid.UUID | None = None
    conversation: uuid.UUID | None = None
    proctoring_session: uuid.UUID | None = None
    responses: dict[str, Any] = field(default_factory=dict)
    #: Every main question's recorded answer, by its position: the words
    #: chosen (None for a blank, the program for code) and the result the
    #: report must state for it.
    answered: dict[int, tuple[str | None, str | None]] = field(default_factory=dict)
    ran: set[str] = field(default_factory=set)
    tasks_run: list[str] = field(default_factory=list)


Gate = Callable[[str, JourneyState], None]


def _expect(step: str, status: int, body: Any, *allowed: int) -> Any:
    if status not in allowed:
        raise JourneyError(
            f"{step} answered {status}, expected {allowed}: "
            f"{json.dumps(body, default=str)[:800]}"
        )
    return body


def _run_dispatched(state: JourneyState, name: str, *, at_least: int = 1) -> int:
    """Run every recorded, not yet run dispatch of `name` through the one path
    to a task body, and refuse when fewer than `at_least` were asked for."""
    from app.workers import runtime  # noqa: PLC0415
    from app.workers.registry import resolve  # noqa: PLC0415

    pending = [
        item
        for item in dispatch_mod.recorded()
        if item.name == name and item.id not in state.ran
    ]
    if len(pending) < at_least:
        raise JourneyError(
            f"expected {at_least} dispatch of {name}, found {len(pending)}; "
            f"recorded: {dispatch_mod.recorded_names()}"
        )
    spec = resolve(name)
    for item in pending:
        state.ran.add(item.id)
        runtime.run_task(dispatch_mod.payload_for(item.id, spec, item.args, item.kwargs))
        state.tasks_run.append(name)
    return len(pending)


def _browser_put(link: dict[str, Any], data: bytes) -> str:
    """Play the browser's PUT on a signed link, into the installed store.
    Returns the object key the link was signed for."""
    from urllib.parse import urlsplit  # noqa: PLC0415

    from app.core.config import get_settings  # noqa: PLC0415
    from app.services import object_storage  # noqa: PLC0415

    key = urlsplit(link["url"]).path.lstrip("/")
    object_storage.client().put_object(
        Bucket=get_settings().s3_bucket,
        Key=key,
        Body=data,
        ContentType=link["headers"]["Content-Type"],
        ServerSideEncryption=link["headers"]["x-amz-server-side-encryption"],
    )
    return key


def _upload_resume(client: Client, who: str, data: bytes, filename: str) -> str:
    """Sign, PUT, then run the check with the wire format the object-created
    rule sends (`infra/modules/storage`). Returns the upload id."""
    from app.workers import runtime  # noqa: PLC0415

    status, link = client.call(
        f"sign_resume_{who}",
        "POST",
        f"{V1}/uploads/resume",
        json={"filename": filename, "content_type": DOCX_TYPE, "size_bytes": len(data)},
    )
    _expect(f"sign_resume_{who}", status, link, 201)
    key = _browser_put(link, data)
    runtime.run_task({"task": "pickready.verify_direct_upload", "kwargs": {"key": key}})
    return link["upload_id"]


def _apply(
    client: Client, state: JourneyState, who: str, lines: tuple[str, ...], filename: str
) -> uuid.UUID:
    """One candidate replaces their main resume with a real DOCX and applies
    with it. The application's own profile is a snapshot of the main resume,
    parsed on its own: an application is an immutable copy of what was sent."""
    client.as_candidate(who)
    upload_id = _upload_resume(client, who, resume_docx(lines), filename)
    status, body = client.call(
        f"upload_resume_{who}",
        "PUT",
        f"{V1}/portal/me/resume",
        data={"resume_upload_id": upload_id},
    )
    _expect(f"upload_resume_{who}", status, body, 200)
    _run_dispatched(state, "pickready.parse_resume")
    status, body = client.call(
        f"complete_profile_{who}", "PUT", f"{V1}/portal/me/profile-form", json=PROFILE_FORM
    )
    _expect(f"complete_profile_{who}", status, body, 200)
    status, body = client.call(
        f"apply_{who}",
        "POST",
        f"{V1}/portal/jobs/{state.job}/apply",
        data={
            "reuse_previous": "true",
            "validation": json.dumps(VALIDATION),
            "application_source": "direct",
        },
    )
    _expect(f"apply_{who}", status, body, 201)
    _run_dispatched(state, "pickready.parse_resume")
    return uuid.UUID(str(body["link_id"]))


# ── The interview ───────────────────────────────────────────────────────────

#: Every main answer is long enough to cover what it was asked; the questions
#: here get one short answer first, so each is followed up once.
FOLLOWED_UP = (2, 3)
SHORT_ANSWER = "I am not sure."


def _answer_for(number: int) -> str:
    return (
        f"For question {number} I reconciled the settlement files against the ledger "
        "myself, found the breaks between the partner bank totals and our entries, "
        "fixed the matching rule that dropped late files, added an alert for the next "
        "run, and the open breaks fell to none within the week."
    )


#: On the clock's ending, the candidate answers this many questions and leaves
#: the rest to the clock (past the follow-ups, short of closing the coverage).
ANSWERED_BEFORE_THE_CLOCK = max(FOLLOWED_UP) + 1


def _ready(client: Client, view: dict[str, Any]) -> dict[str, Any]:
    """Press Ready when the turn on screen waits for it: the question opens and
    its time starts (build document section 5)."""
    if not view.get("awaiting_ready"):
        return view
    status, opened = client.call(
        "ready", "POST", f"{ASSESS}/conversations/{view['conversation_id']}/ready",
        json={"turn_seq": view["turn_seq"]},
    )
    _expect("ready", status, opened, 200)
    return opened


def _interview(client: Client, state: JourneyState, view: dict[str, Any], *, finish: bool) -> None:
    """Answer the interview in order until the coverage closes it (there is no
    fixed number of questions). `finish=False` answers
    `ANSWERED_BEFORE_THE_CLOCK` and leaves the rest, so the clock ends it."""
    url = f"{ASSESS}/conversations/{view['conversation_id']}/respond"
    number = 0
    while view["status"] == "active":
        if view["waiting"]:
            # The question was not written yet: the worker writes it, and the
            # browser's poll of the start shows it.
            _run_dispatched(state, "pickready.write_interview_question")
            status, view = client.call(
                "poll", "POST", f"{ASSESS}/conversations/links/{state.link}/start"
            )
            _expect("poll", status, view, 200)
            continue
        if not finish and number == ANSWERED_BEFORE_THE_CLOCK:
            return
        number += 1
        if view["question_number"] != number or view["turn_kind"] != "main":
            raise JourneyError(f"question {number} is not on screen: {view['progress_label']}")
        if number in FOLLOWED_UP:
            view = _ready(client, view)
            status, view = client.call(
                "answer", "POST", url, json={"turn_seq": view["turn_seq"], "answer": SHORT_ANSWER},
            )
            _expect("answer", status, view, 200)
            if view["turn_kind"] != "follow_up":
                raise JourneyError(f"a short answer to question {number} was not followed up")
        answer = _answer_for(number)
        view = _ready(client, view)
        status, view = client.call(
            "answer", "POST", url, json={"turn_seq": view["turn_seq"], "answer": answer},
        )
        _expect("answer", status, view, 200)
        state.answered[number] = (answer, None)
    if finish and view["status"] != "completed":
        raise JourneyError(f"the interview did not end when the coverage closed: {view['status']}")
    if finish and len(state.answered) <= max(FOLLOWED_UP):
        raise JourneyError(f"the interview ended after {len(state.answered)} questions")


def drive(
    client: Client, state: JourneyState, gate: Gate, *,
    expire: Callable[[JourneyState], None] | None = None,
) -> JourneyState:
    """The journey, from an empty funded tenant to the recruiter reading words.

    `expire` moves the interview past its deadline: given, the candidate
    answers a few questions, leaves the rest, and the clock ends it."""
    # ── Leadership Intelligence: the CEO and the department's head save ───
    client.as_leader("ceo")
    status, body = client.call(
        "leadership_ceo", "PUT", f"{V1}/leadership/me",
        json=CEO_FIELDS,
    )
    _expect("leadership_ceo", status, body, 200)
    client.as_leader("functional_head")
    status, body = client.call(
        "leadership_head", "PUT", f"{V1}/leadership/me",
        json=HEAD_FIELDS,
    )
    _expect("leadership_head", status, body, 200)
    state.responses["leadership_head"] = body
    gate("leadership_saved", state)

    # ── Job setup ─────────────────────────────────────────────────────────
    client.as_staff()
    status, body = client.call(
        "create_job",
        "POST",
        f"{V1}/jobs",
        json={
            "title": "Settlement Platform Engineer",
            "grade": "Entry Level",
            "jd_markdown": JD_MARKDOWN,
            "experience_min_years": 4,
            "experience_max_years": 8,
            **({"department_id": str(state.department)} if state.department else {}),
        },
    )
    _expect("create_job", status, body, 201)
    state.job = uuid.UUID(str(body["id"]))
    gate("job_created", state)

    status, body = client.call(
        "save_jd", "PATCH", f"{V1}/jobs/{state.job}/jd", json={"jd_markdown": JD_MARKDOWN}
    )
    _expect("save_jd", status, body, 200)
    gate("jd_saved", state)

    # Create asked Sutra for a draft from the JD, after its commit; the JD save
    # found it already running and asked for nothing more.
    _run_dispatched(state, "pickready.draft_job_skills")
    status, body = client.call("read_skills", "GET", f"{ASSESS}/jobs/{state.job}/skills")
    _expect("read_skills", status, body, 200)
    if body.get("draft_status") != "drafted":
        raise JourneyError(f"the skills draft did not land: {body}")
    state.responses["skills_drafted"] = body
    gate("skills_drafted", state)

    status, body = client.call("save_skills", "POST", f"{ASSESS}/jobs/{state.job}/skills/save")
    _expect("save_skills", status, body, 200)
    state.responses["skills_saved"] = body
    gate("skills_saved", state)

    # Publish waits for the five agreed results the company confirmed.
    status, body = client.call(
        "agreed_results", "PUT", f"{V2}/vhint/jobs/{state.job}/settings",
        json={key: VHINT_SETTINGS[key] for key in ("outcomes", "results_confirmed")},
    )
    _expect("agreed_results", status, body, 200)

    status, body = client.call(
        "posting_preview", "GET", f"{ASSESS}/jobs/{state.job}/posting-preview"
    )
    _expect("posting_preview", status, body, 200)
    if not body.get("skills_saved") or body.get("publish_blocked_reason") is not None:
        raise JourneyError(f"the Final Job Posting is not ready to publish: {body}")
    state.responses["posting_preview"] = body
    gate("posting_previewed", state)

    status, body = client.call("publish", "POST", f"{V1}/jobs/{state.job}/publish")
    _expect("publish", status, body, 200)
    state.responses["published"] = body
    gate("job_published", state)

    # ── Two candidates upload a resume and apply ──────────────────────────
    state.link = _apply(client, state, "candidate", RESUME_LINES, RESUME_FILENAME)
    state.rival_link = _apply(client, state, "rival", RIVAL_RESUME_LINES, RIVAL_RESUME_FILENAME)
    # Publication locked the JD and the skills (build document section 9);
    # the applications added nothing. The team sees it.
    client.as_staff()
    status, body = client.call("setup_after_apply", "GET", f"{ASSESS}/jobs/{state.job}/setup")
    _expect("setup_after_apply", status, body, 200)
    if not body.get("frozen") or not body.get("frozen_reason"):
        raise JourneyError(f"the published job is not locked: {body}")
    state.responses["frozen_setup"] = body
    gate("applied", state)

    # ── What AI Matching asks for. Nobody waited for it until here ────────
    refused, body = client.call("run_too_early", "POST", f"{V1}/matching/jobs/{state.job}/run")
    _expect("run_too_early", refused, body, 409)
    if body["readiness"]["ready"]:
        raise JourneyError(f"a run was refused with nothing missing: {body}")
    status, body = client.call("company_facts", "PUT", f"{V1}/companies/me/profile/facts",
                               json=COMPANY_FACTS)
    _expect("company_facts", status, body, 200)
    # Nobody is this job's Hiring Manager, so the administrator stands in.
    settings_path = f"{V2}/vhint/jobs/{state.job}/settings"
    status, body = client.call("vhint_settings", "PUT", settings_path, json=VHINT_SETTINGS)
    _expect("vhint_settings", status, body, 200)
    status, body = client.call("vhint_lock", "POST", f"{settings_path}/lock")
    _expect("vhint_lock", status, body, 200)
    gate("inputs_completed", state)

    # ── AI Matching (Yukti, the resume stage) ─────────────────────────────
    status, body = client.call("run_matching", "POST", f"{V1}/matching/jobs/{state.job}/run")
    _expect("run_matching", status, body, 202)
    _run_dispatched(state, "pickready.run_matching")
    status, body = client.call("ranked_before", "GET", f"{V1}/jobs/{state.job}/candidates")
    _expect("ranked_before", status, body, 200)
    state.responses["ranked_before"] = body
    gate("matched", state)

    # ── The invitation: one credit question for the batch ────────────────
    status, body = client.call(
        "invite",
        "POST",
        f"{V1}/pipeline/jobs/{state.job}/select-candidates",
        json={"link_ids": [str(state.link)]},
    )
    _expect("invite", status, body, 202)
    if body.get("invited") != 1:
        raise JourneyError(f"the invitation invited nobody: {body}")
    gate("invited", state)
    _run_dispatched(state, "pickready.generate_candidate_questions")
    gate("questions_written", state)

    # ── The candidate opens the proctored assessment ─────────────────────
    client.as_candidate()
    status, body = client.call(
        "proctoring_session",
        "POST",
        f"{V2}/proctoring/links/{state.link}/session",
        json=PROCTORING_SESSION,
    )
    _expect("proctoring_session", status, body, 200)
    state.proctoring_session = uuid.UUID(str(body["session_id"]))
    status, body = client.call(
        "read_consent", "GET", f"{ASSESS}/conversations/links/{state.link}/consent"
    )
    _expect("read_consent", status, body, 200)
    # One agreement to the Terms and the Privacy Policy (owner, 2026-12-21, W-60),
    # for the version of the words just read.
    status, body = client.call(
        "accept_consent",
        "POST",
        f"{ASSESS}/conversations/links/{state.link}/consent",
        json={"agreed": True, "consent_version": body["consent"]["consent_version"]},
    )
    _expect("accept_consent", status, body, 200)
    gate("proctoring_opened", state)

    # Join and Stay comes first, in its own step (build document section 6):
    # the first option of every question, so its checks are asked.
    join_stay_url = f"{ASSESS}/conversations/links/{state.link}/join-stay"
    status, body = client.call("join_stay", "GET", join_stay_url)
    _expect("join_stay", status, body, 200)
    for question in body["questions"]:
        status, saved = client.call(
            "join_stay_answer", "PUT", join_stay_url,
            json={"key": question["key"], "answer": {"choices": [question["options"][0]]}},
        )
        _expect("join_stay_answer", status, saved, 200)
    status, body = client.call("join_stay_finish", "POST", f"{join_stay_url}/finish")
    _expect("join_stay_finish", status, body, 200)

    status, opened = client.call(
        "start", "POST", f"{ASSESS}/conversations/links/{state.link}/start"
    )
    _expect("start", status, opened, 200)
    if opened["status"] != "active" or opened["question_number"] != 1:
        raise JourneyError(f"the start did not open the interview: {opened['progress_label']}")
    gate("started", state)

    status, body = client.call(
        "proctoring_event",
        "POST",
        f"{V2}/proctoring/sessions/{state.proctoring_session}/events",
        json={
            "events": [
                {
                    "event_type": PROCTORING_EVENT,
                    "occurred_at": _now_iso(),
                    "metadata": {"action": "paste"},
                }
            ]
        },
    )
    _expect("proctoring_event", status, body, 200)

    _interview(client, state, opened, finish=expire is None)
    gate("answered", state)
    if expire is not None:
        from app.services.assessment_conversation import clock  # noqa: PLC0415
        from app.workers import runtime  # noqa: PLC0415

        expire(state)
        runtime.run_task({"task": clock.SWEEP_TASK, "kwargs": {}})
    gate("completed", state)

    _run_dispatched(state, "pickready.run_functional_assessment")
    gate("graded", state)
    gate("reported", state)
    _run_dispatched(state, "pickready.generate_proctoring_report")

    # ── The recruiter reads what was written, in words ────────────────────
    client.as_staff()
    status, body = client.call(
        "proctoring_report", "GET", f"{V2}/proctoring/links/{state.link}/report"
    )
    _expect("proctoring_report", status, body, 200)
    state.responses["proctoring_report"] = body
    gate("proctoring_reported", state)
    # Both reports exist now, and each of them ordered the V-HINT Analysis (D9).
    _run_dispatched(state, "pickready.generate_vhint_analysis", at_least=2)
    status, body = client.call("vhint_report", "GET", f"{V2}/vhint/links/{state.link}")
    _expect("vhint_report", status, body, 200)
    state.responses["vhint_report"] = body
    gate("analysis_written", state)

    status, body = client.call("ranked_after", "GET", f"{V1}/jobs/{state.job}/candidates")
    _expect("ranked_after", status, body, 200)
    state.responses["ranked_after"] = body
    gate("reranked", state)

    status, body = client.call("executive_profile", "GET", f"{ASSESS}/reports/links/{state.link}")
    _expect("executive_profile", status, body, 200)
    state.responses["executive_profile"] = body
    status, body = client.call("transcript", "GET", f"{ASSESS}/transcripts/links/{state.link}")
    _expect("transcript", status, body, 200)
    state.responses["transcript"] = body
    gate("profile_read", state)
    return state


def _now_iso() -> str:
    from datetime import datetime, timezone  # noqa: PLC0415

    return datetime.now(timezone.utc).isoformat()
