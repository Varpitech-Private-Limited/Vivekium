"""Siddhi on the LIVE path: citation enforcement and grounded gaps.

    spec-doc6 §4.5: "Citation enforcement is architectural. The generator
    physically cannot emit a statement without a citation to an evidence node.
    The existing test that tries to emit an uncited statement and confirms it is
    blocked must now run against the live generation path."

`tests/test_siddhi_citations.py` proves the chokepoint works when a caller uses
it directly. That is a property of the module. THIS file proves the generator
the product actually runs goes through it, which is a property of the wiring,
and the wiring is the half that was missing: before this phase the only
non-test importer of the whole Siddhi package was a worked example.

THE LIVE PATH, NAMED
----------------------
    assessment_pipeline.composition               (the orchestrator calls this)
      -> gap_analysis.build_gap_groups            the gaps and their probes
      -> siddhi.report.compose_vhint              THE ONE COMPOSER
        -> citations.Report.render_collect        render the cited, withhold the rest

Every test below runs those two halves in that order (`_composed`). None of them constructs a
`citations.Report` by hand, because a test that did would be testing the module
again rather than the path. Since the Vivekium release an uncited statement is
WITHHELD and the report goes to review, rather than the task failing.
"""
from __future__ import annotations

from app.services.llm_router import LLMUnavailableError

import json
import re

import pytest

from app.schemas.assessments import GapAnalysisOut
from app.services import gap_analysis, ppi
from app.services.siddhi import evidence, support, synthesis
from app.services.siddhi import report as siddhi_report


def _boom(monkeypatch) -> None:
    """No provider. Every test here is about structure, not about prose."""

    async def _fail(*args, **kwargs):
        raise LLMUnavailableError("no providers")

    monkeypatch.setattr(gap_analysis.llm_router, "chat_completion", _fail)


async def _composed(dimensions, evidence_by_item, **report) -> dict:
    """The two halves `assessment_pipeline.composition` runs, and the row's shape."""
    section = await gap_analysis.build_gap_groups(
        None, dimensions, evidence_by_item, provenance=None
    )
    composed = await siddhi_report.compose_vhint(
        dimensions=dimensions,
        evidence_by_item=evidence_by_item,
        gap_groups=section["groups"],
        focus_summary=section["focus_summary"],
        embed=support.semantic_embedder(),
        **report,
    )
    return {**section, "siddhi": composed.siddhi_namespace()}


def _dimensions() -> list[dict]:
    return [
        {
            "category": ppi.CATEGORY_MUST_HAVE,
            "name": "Distributed Systems",
            "score": 88,
            "required_level": 90,
            "ordinal": 1,
            "remark": "Owned the migration end to end and named the rollback.",
        },
        {
            "category": ppi.CATEGORY_MUST_HAVE,
            "name": "Kafka",
            "score": 30,
            "required_level": 90,
            "ordinal": 2,
            "remark": "No owned example of partition rebalancing was offered.",
        },
        {
            "category": ppi.CATEGORY_NICE_TO_HAVE,
            "name": "Observability",
            "score": 65,
            "required_level": 70,
            "ordinal": 1,
            "remark": "Named the dashboards but not what they changed because of one.",
        },
        {
            "category": ppi.CATEGORY_BEHAVIOURAL,
            "name": "Judgement under pressure",
            "score": 92,
            "required_level": 80,
            "ordinal": 1,
            "remark": "Described the call they made first during the outage.",
        },
    ]


def _exchanges() -> dict[str, list[dict[str, str]]]:
    return {
        "Distributed Systems": [
            {
                "question": "Walk me through a migration you owned.",
                "answer": "I moved the orders service onto the new cluster over two sprints.",
            }
        ],
        "Observability": [
            {
                "question": "How do you know a deploy is healthy?",
                "answer": "I watch the error rate dashboard for the first ten minutes.",
            }
        ],
    }


# ── THE ACCEPTANCE CRITERION, ON THE LIVE PATH ───────────────────────────────


@pytest.mark.asyncio
async def test_the_live_generator_renders_through_the_one_composer(
    monkeypatch,
) -> None:
    """The wiring itself, asserted before anything about its behaviour.

    `compose_vhint` is the only thing that turns a rated row into delivered
    text, and it is what the scoring orchestrator calls. If
    this stops being true, every other test in this file is testing a path the
    product no longer runs.
    """
    _boom(monkeypatch)
    seen: dict[str, object] = {}
    real = siddhi_report.compose_vhint

    async def _spy(**kwargs):
        seen.update(kwargs)
        return await real(**kwargs)

    monkeypatch.setattr(siddhi_report, "compose_vhint", _spy)
    await _composed(_dimensions(), _exchanges())
    assert seen["dimensions"] == _dimensions()
    assert seen["gap_groups"]
    # The composer is told whether a semantic tier exists; it is never left to
    # assume one.
    assert "embed" in seen


@pytest.mark.asyncio
async def test_an_uncited_statement_is_withheld_on_the_live_path_and_sent_to_review(
    monkeypatch, caplog
) -> None:
    """THE ACCEPTANCE CRITERION, REVISED (P5-D8). Produce uncited statements
    through the real generator: the report is still produced, nothing uncited
    is in it, and it goes to a person with an alert.

    The uncitable condition is simulated the way it actually arises: an
    evaluation whose evidence set came back empty. Before this release that
    raised out of the scoring task and the candidate got no report at all.
    """
    _boom(monkeypatch)
    monkeypatch.setattr(
        synthesis.EvidenceIndex, "build", classmethod(lambda cls, **kw: cls())
    )
    with caplog.at_level("ERROR"):
        section = await _composed(_dimensions(), _exchanges())
    trail = section["siddhi"]["citations"]
    # Nothing uncited reached the trail: the rated lines whose evidence
    # vanished are absent, and every statement that did render is cited.
    assert not [
        statement
        for statement in trail["statements"]
        if statement["section"] in synthesis.RATED_SECTIONS
    ]
    assert all(statement["evidence_refs"] for statement in trail["statements"])
    assert {held["section"] for held in trail["withheld"]} >= {"must_have"}
    for held in trail["withheld"]:
        assert set(held) == {"section", "kind", "item", "problem"}
    review = section["siddhi"]["review"]
    assert review["needs_human_review"] is True
    issues = {finding["issue"] for finding in review["findings"]}
    assert "uncited_statement" in issues
    # Findings name a place and never a sentence: the withheld line must not
    # reach a reader through the finding either.
    for finding in review["findings"]:
        assert set(finding) == {"severity", "issue", "location", "recommendation"}
        assert "rollback" not in json.dumps(finding)
    assert any(
        record.getMessage().startswith(siddhi_report.WITHHELD_LOG_EVENT)
        for record in caplog.records
    )


@pytest.mark.asyncio
async def test_a_fabricated_citation_is_withheld_on_the_live_path_and_named_apart(
    monkeypatch,
) -> None:
    """An empty citation list is a generator that forgot; an unknown ref is a
    generator that INVENTED one. The second is worse because it reads as
    provenance, so it is reported under its own finding, on the live path too."""
    _boom(monkeypatch)

    class _Fabricating(evidence.EvidenceIndex):
        def grounding(self, item: str) -> tuple[str, ...]:
            return ("answer:not-in-this-evaluation:0",)

    monkeypatch.setattr(
        synthesis,
        "EvidenceIndex",
        type(
            "Patched",
            (_Fabricating,),
            {
                "build": classmethod(
                    lambda cls, **kw: cls(
                        nodes=evidence.EvidenceIndex.build(**kw).nodes
                    )
                )
            },
        ),
    )
    section = await _composed(_dimensions(), _exchanges())
    review = section["siddhi"]["review"]
    assert "fabricated_citation" in {finding["issue"] for finding in review["findings"]}
    trail = section["siddhi"]["citations"]
    for statement in trail["statements"]:
        assert "answer:not-in-this-evaluation:0" not in statement["evidence_refs"]


@pytest.mark.asyncio
async def test_the_live_generator_has_no_bypass_to_reach_for(monkeypatch) -> None:
    """`compose_vhint` takes no `force`, no `strict`, no `allow_uncited`. A
    bypass parameter is a bypass that will be used, in a hotfix, at the end of
    a release, and the way it gets added is somebody hitting this failure once."""
    import inspect

    parameters = set(inspect.signature(siddhi_report.compose_vhint).parameters)
    for forbidden in ("force", "strict", "allow_uncited", "skip_checks", "degraded"):
        assert forbidden not in parameters


@pytest.mark.asyncio
async def test_the_live_generator_renders_only_in_the_collecting_mode() -> None:
    """Asserted against the SOURCE. The composer renders with `render_collect`
    and never catches a chokepoint error to render around it: a `try` around
    the raising mode would be a second, silent way to ship an uncited line."""
    import pathlib

    for module in (synthesis, gap_analysis, siddhi_report):
        source = pathlib.Path(module.__file__).read_text(encoding="utf-8")
        assert "except citations." not in source
    report_source = pathlib.Path(siddhi_report.__file__).read_text(encoding="utf-8")
    assert "render_collect()" in report_source
    assert ".render()" not in report_source


# ── EVERY STATEMENT CARRIES ITS EVIDENCE ─────────────────────────────────────


@pytest.mark.asyncio
async def test_every_delivered_statement_traces_to_an_evidence_node(
    monkeypatch,
) -> None:
    _boom(monkeypatch)
    section = await _composed(
        _dimensions(),
        _exchanges(),
        overall_summary="Consistent ownership across the platform surface.",
        overall_grade="Matching",
    )
    trail = section["siddhi"]["citations"]
    known = {node["ref"] for node in trail["evidence_nodes"]}
    assert trail["statements"]
    for statement in trail["statements"]:
        assert statement["evidence_refs"], statement
        # The trail's node list is the WHOLE citable set, aspect records
        # included. A ref that is citable but absent from the persisted nodes
        # would be provenance nobody could resolve later.
        assert set(statement["evidence_refs"]) <= known, statement


@pytest.mark.asyncio
async def test_a_gap_statement_carries_the_evidence_that_was_searched(
    monkeypatch,
) -> None:
    """THE ENTRY WORTH DEFENDING.

    Kafka has no exchange recorded against it, so there is no answer to point
    at. The gap is still stated and still cited, to the record that the
    criterion was assessed. That is the whole difference between "we asked about
    this and none of what they said addressed it" and "we never asked", and the
    second is a gap in the assessment being reported as a gap in the candidate.
    """
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    statements = section["siddhi"]["citations"]["statements"]
    kafka = [s for s in statements if "Kafka" in s["text"] or "partition" in s["text"]]
    assert kafka, statements
    for statement in kafka:
        assert statement["evidence_refs"]
        assert any(
            ref.startswith(f"{evidence.KIND_SEARCHED}:")
            for ref in statement["evidence_refs"]
        ), statement


@pytest.mark.asyncio
async def test_a_gap_on_an_answered_item_cites_the_answer_not_the_search_record(
    monkeypatch,
) -> None:
    """A weaker citation must not be used where a stronger one exists, or the
    two kinds of node stop meaning different things."""
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    statements = section["siddhi"]["citations"]["statements"]
    observability = [s for s in statements if "dashboards" in s["text"]]
    assert observability
    assert all(
        any(ref.startswith(f"{evidence.KIND_ANSWER}:") for ref in s["evidence_refs"])
        for s in observability
    )


@pytest.mark.asyncio
async def test_an_empty_aspect_states_its_absence_of_gaps_and_cites_the_aspect(
    monkeypatch,
) -> None:
    """"No Must-have gaps identified" is a claim about a candidate, not a
    layout decision, and it is a claim that stays true only while somebody
    actually looked at that aspect."""
    _boom(monkeypatch)
    clean = [
        {"category": category, "name": f"Item {index}", "score": 95,
         "required_level": 90, "ordinal": 1, "remark": "Strong evidence throughout."}
        for index, category in enumerate(ppi.CATEGORIES, 1)
    ]
    section = await _composed(clean, {})
    statements = section["siddhi"]["citations"]["statements"]
    no_gaps = [s for s in statements if s["text"].startswith("No ")]
    assert no_gaps
    for statement in no_gaps:
        assert statement["evidence_refs"]
        assert all(
            ref.startswith("searched:aspect:") for ref in statement["evidence_refs"]
        )


@pytest.mark.asyncio
async def test_the_verbatim_validation_section_needs_no_citation(monkeypatch) -> None:
    """The candidate's own unrated submission is not a claim about the candidate
    derived from evidence. Requiring a citation would produce a fake one."""
    _boom(monkeypatch)
    section = await _composed(
        _dimensions(),
        _exchanges(),
        validation={
            "fields": [{"label": "Notice period", "value": "Sixty days"}],
        },
    )
    texts = [s["text"] for s in section["siddhi"]["citations"]["statements"]]
    assert not any("Notice period" in text for text in texts)


# ── THE CITATION TRAIL IS AUDIT, NOT PRODUCT ─────────────────────────────────


@pytest.mark.asyncio
async def test_the_citation_trail_never_crosses_the_api_boundary(
    monkeypatch,
) -> None:
    """A ref identifies a row and authorises nothing, and it is stored so a
    grade can be traced later. It is not something a browser needs."""
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    assert "siddhi" in section
    delivered = GapAnalysisOut.model_validate(section).model_dump()
    assert "siddhi" not in delivered
    assert set(delivered) == {"focus_summary", "must_have_cap_applied", "groups"}


@pytest.mark.asyncio
async def test_the_trail_records_the_locator_and_never_the_transcript(
    monkeypatch,
) -> None:
    """The trail is read from far more places than the report is. A trail
    carrying answer text would make every reader of the provenance a reader of
    the candidate's conversation."""
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    serialised = json.dumps(section["siddhi"]["citations"]["evidence_nodes"])
    assert "orders service onto the new cluster" not in serialised
    assert "excerpt" not in serialised


def test_the_same_refs_are_available_to_a_caller_outside_a_section_render() -> None:
    """Siddhi's quality gate reads `claims` as records carrying `evidence_refs`,
    and it is not inside a render. The refs it needs come from the same index
    the generator uses, so a claim can never be grounded in the report and
    ungrounded in the gate that checks the report."""
    refs = synthesis.evidence_refs_for(_dimensions(), _exchanges())
    assert set(refs) == {row["name"] for row in _dimensions()}
    for name, item_refs in refs.items():
        assert item_refs, name
    assert any(
        ref.startswith(f"{evidence.KIND_ANSWER}:")
        for ref in refs["Distributed Systems"]
    )
    # Nothing was answered about Kafka, so its claim rests on the search record.
    assert all(
        ref.startswith(f"{evidence.KIND_SEARCHED}:") for ref in refs["Kafka"]
    )


def test_two_criteria_that_slug_alike_do_not_share_an_evidence_set() -> None:
    """A locator collision would silently file one competency's answers under
    another, and the report would cite provenance belonging to a different
    criterion while every citation check passed."""
    index = evidence.EvidenceIndex.build(
        items=["Kafka / Streaming", "Kafka Streaming"],
        exchanges={
            "Kafka / Streaming": [{"question": "q1", "answer": "a1"}],
            "Kafka Streaming": [{"question": "q2", "answer": "a2"}],
        },
    )
    first = set(index.refs_for("Kafka / Streaming"))
    second = set(index.refs_for("Kafka Streaming"))
    assert first and second
    assert not (first & second)


# ── GENERIC ADVICE, THE BANNED-PHRASE CORPUS ─────────────────────────────────


@pytest.mark.asyncio
async def test_no_generic_advice_reaches_the_gap_section(monkeypatch) -> None:
    """spec-doc6 §4.5. Every probe is grounded in the candidate's own words, and
    the negative form of that rule is that a probe which could have been written
    before the interview never appears.

    Run on the DEGRADED path deliberately: the deterministic fallback is where
    generic advice would come from if it came from anywhere, because a model is
    at least looking at the transcript.
    """
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    probes = [
        probe
        for group in section["groups"]
        for item in group["items"]
        for probe in item["probes"]
    ]
    assert probes
    haystack = " ".join(probes).casefold()
    for phrase in synthesis.GENERIC_ADVICE_PHRASES:
        assert phrase not in haystack, phrase


@pytest.mark.asyncio
async def test_the_whole_rendered_section_is_free_of_the_banned_corpus(
    monkeypatch,
) -> None:
    """Not only the probes. A focus summary, a cap statement or a reused remark
    could carry the same emptiness."""
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    delivered = json.dumps(GapAnalysisOut.model_validate(section).model_dump()).casefold()
    for phrase in synthesis.GENERIC_ADVICE_PHRASES:
        assert phrase not in delivered, phrase


@pytest.mark.asyncio
async def test_a_generated_probe_that_is_generic_advice_is_rejected_and_rewritten(
    monkeypatch,
) -> None:
    """The corpus is not only a test assertion; it is a rejection reason fed
    back to the generator verbatim, so the model is told and writes it again.
    A corpus checked only in CI would let the defect ship and fail afterwards.
    """
    attempts: list[list[dict]] = []
    grounded = (
        "You mentioned watching the error rate dashboard, so tell me about the "
        "one deploy where that signal was misleading and what you did next after."
    )

    async def _chat(task_type, messages, **kwargs):
        attempts.append(messages)
        payload = (
            {"probes": [
                "This candidate should consider taking a course and work on "
                "your confidence before the next interview round begins in "
                "earnest, then improve your communication skills."
            ]}
            if len(attempts) == 1
            else {"probes": [grounded]}
        )
        return json.dumps(payload)

    monkeypatch.setattr(gap_analysis.llm_router, "chat_completion", _chat)
    section = await _composed(
        [{"category": ppi.CATEGORY_NICE_TO_HAVE, "name": "Observability",
          "score": 65, "ordinal": 1, "remark": "Named the dashboards only."}],
        _exchanges(),
    )
    assert section["groups"][1]["items"][0]["probes"] == [grounded]
    assert len(attempts) == 2
    correction = attempts[1][-1]["content"].casefold()
    assert "banned" in correction or "phrase" in correction


def test_the_banned_corpus_is_a_corpus_and_not_a_token_list() -> None:
    """Every entry is a PHRASE. A single word is never evidence that generic
    advice is present; it is evidence that English was used, and a one-word
    entry would reject almost every real probe."""
    assert len(synthesis.GENERIC_ADVICE_PHRASES) >= 20
    for phrase in synthesis.GENERIC_ADVICE_PHRASES:
        assert len(phrase.split()) >= 3, phrase
        assert phrase == phrase.casefold()


# ── THE DASHBOARD'S READY PICK NOTE ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_the_ready_pick_note_is_one_line_derived_from_the_report(
    monkeypatch,
) -> None:
    """spec-doc6 §4.5: one line, plain language, client-facing, derived from the
    "why this candidate" material. Deriving it is what stops the dashboard and
    the report saying different things about the same person."""
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    note = section["siddhi"]["ready_pick_note"]
    sentence = note["sentence"]
    assert sentence.count("\n") == 0
    # Judgement under pressure is the strongest assessed item in the fixture.
    assert "Judgement under pressure" in sentence
    assert chr(8212) not in sentence
    assert not re.search(r"\d", sentence)


@pytest.mark.asyncio
async def test_the_ready_pick_note_carries_its_citations_internally(
    monkeypatch,
) -> None:
    """The dashboard renders the sentence alone. The refs travel anyway, because
    a note whose provenance was dropped at the border between the report and the
    candidate list would be a claim nobody could trace, on the one surface a
    recruiter triages from."""
    _boom(monkeypatch)
    section = await _composed(_dimensions(), _exchanges())
    note = section["siddhi"]["ready_pick_note"]
    assert note["evidence_refs"]
    known = {
        node["ref"] for node in section["siddhi"]["citations"]["evidence_nodes"]
    }
    assert set(note["evidence_refs"]) <= known


def test_the_note_is_deterministic_across_runs() -> None:
    """A triage line that changed wording between two loads of the same list
    would make a recruiter distrust the list. It calls no model, so it cannot."""
    index = evidence.EvidenceIndex.build(
        items=[row["name"] for row in _dimensions()], exchanges=_exchanges()
    )
    first = synthesis.ready_pick_note(_dimensions(), index)
    for _ in range(5):
        assert synthesis.ready_pick_note(_dimensions(), index) == first


def test_siddhi_and_the_dashboard_agree_on_the_key_the_note_is_read_from() -> None:
    """Both halves are read out of their own source rather than restated here.

    The dashboard reads column 5 from `evaluations.aggregate_json` under its
    own constant, and Siddhi is the agent that writes it. A key that drifted on
    one side would not fail: the dashboard would simply render its pending text
    forever, on every candidate, which reads exactly like an assessment that has
    not finished yet.
    """
    from app.services import dashboard

    assert synthesis.READY_PICK_NOTE_KEY == dashboard.READY_PICK_NOTE_KEY


def test_the_note_prefers_the_top_weighted_item_when_weights_are_supplied() -> None:
    """Runbook §43.1 asks for the top-WEIGHTED competency. A delivered report
    row carries no weight, so a caller holding the frozen matrix passes them and
    a caller that does not gets the best-evidenced item instead. Nothing is
    invented to stand in for a weight."""
    index = evidence.EvidenceIndex.build(
        items=[row["name"] for row in _dimensions()], exchanges=_exchanges()
    )
    weighted = synthesis.ready_pick_note(
        _dimensions(), index, priority={"Distributed Systems": 2.0}
    )
    assert "Distributed Systems" in weighted.sentence
    unweighted = synthesis.ready_pick_note(_dimensions(), index)
    assert "Judgement under pressure" in unweighted.sentence


def test_the_note_says_so_rather_than_inventing_one_when_nothing_is_assessed() -> None:
    note = synthesis.ready_pick_note([], evidence.EvidenceIndex())
    assert "nothing to summarise" in note.sentence
    assert note.evidence_refs == ()


def test_there_is_no_auto_cleared_disposition() -> None:
    """A review is a person's decision: the pipeline can never record one."""
    from app.services.hiring import gates

    assert "auto_cleared" not in gates.DISPOSITIONS
    assert not any("auto" in value for value in gates.DISPOSITIONS)


def test_the_frozen_matrix_reader_is_gone_from_siddhi() -> None:
    """G1 runs against the locked skills contract in Miti. Siddhi's own
    frozen-matrix reader had no caller on the live path and was deleted."""
    assert not hasattr(synthesis, "require_frozen_matrix")
    assert not hasattr(synthesis, "ScorecardUnavailable")
    assert not hasattr(synthesis, "compose")
