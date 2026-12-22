"""Project Evidence Intelligence: intake guards, parser router, evidence
engine, AI validation, and the processing lifecycle.

Everything here runs without a database or a network. The pipeline tests use
a stub session (the pipeline touches only get/flush/delete) and monkeypatch
the object-store and reasoning ATTRIBUTES on their modules -- never
`sys.modules`, which is the trap the Miti harness fell into.
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models.project import (
    STATUS_FAILED_EVIDENCE,
    STATUS_FAILED_EXTRACTION,
    STATUS_FAILED_SECURITY,
    STATUS_PARTIALLY_PROCESSED,
    STATUS_PERSISTED,
    STATUS_PROCESSED,
    CandidateProject,
)
from app.services.projects import (
    ai_reasoning,
    evidence,
    intake,
    parsers,
    pipeline,
    repository,
)
from app.services.projects.limits import ProjectLimits
from tests.project_fixtures import zip_bytes


def small_limits(**overrides) -> ProjectLimits:
    values = dict(
        max_projects_per_candidate=10,
        max_files=20,
        max_file_bytes=5 * 1024 * 1024,
        max_total_bytes=20 * 1024 * 1024,
        max_archive_depth=1,
        max_archive_entries=50,
        max_extracted_bytes=20 * 1024 * 1024,
        max_compression_ratio=120,
        max_text_chars_per_file=20_000,
        max_evidence_units=40,
        max_ai_context_chars=8_000,
        repo_max_files=10,
        repo_max_file_bytes=100_000,
    )
    values.update(overrides)
    return ProjectLimits(**values)


# ── Description: the hard 100-word maximum ───────────────────────────────────


def test_a_100_word_description_is_accepted() -> None:
    text = " ".join(f"word{i}" for i in range(100))
    assert intake.validate_description(text, small_limits()) == text


def test_a_101_word_description_is_refused() -> None:
    text = " ".join(f"word{i}" for i in range(101))
    with pytest.raises(HTTPException) as excinfo:
        intake.validate_description(text, small_limits())
    assert excinfo.value.status_code == 422
    assert "100 words" in str(excinfo.value.detail)


def test_an_empty_description_is_refused() -> None:
    with pytest.raises(HTTPException):
        intake.validate_description("   ", small_limits())


# ── Repository URL validation: public only, providers as a registry ──────────


def test_a_public_github_url_is_accepted_and_normalised() -> None:
    ref = repository.validate_repository_url("https://github.com/owner/proj.git")
    assert (ref.provider, ref.owner, ref.name) == ("github", "owner", "proj")


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/owner/proj",           # not https
        "https://user:token@github.com/o/p",      # embedded credentials
        "https://example.com/owner/proj",         # unsupported host
        "https://github.com/ownerless",           # no repository segment
        "https://github.com/own%2F..er/proj",     # characters outside GitHub names
        "https://github.com/owner/..",            # dot segment
        "https://github.com/../proj",             # dot owner
        "https://github.com/.../proj",            # all-dots owner
        "https://github.com/%2e%2e/proj",         # encoded dot owner
        "https://github.com/a_b/proj",            # owner outside GitHub's charset
        "https://github.com/-owner/proj",         # owner cannot start with a hyphen
        "",
    ],
)
def test_bad_repository_urls_are_refused(url: str) -> None:
    with pytest.raises(repository.RepositoryRejected):
        repository.validate_repository_url(url)


def test_owner_with_a_slash_never_becomes_two_segments() -> None:
    # A slash splits at URL parsing, so "a/b/c" names owner "a", repo "b".
    ref = repository.validate_repository_url("https://github.com/a/b/c")
    assert (ref.owner, ref.name) == ("a", "b")
    assert repository._repo_path(ref) == "a/b"
    forged = repository.RepositoryRef(
        provider="github", host="github.com", owner="a/b", name="..", url="x"
    )
    assert repository._repo_path(forged) == "a%2Fb/.."


# ── Evidence engine ──────────────────────────────────────────────────────────


def _software_artifacts() -> list[parsers.ParsedArtifact]:
    limits = small_limits()
    manifest = json.dumps({"dependencies": {"react": "^18"}})
    return [
        parsers.parse_file("package.json", manifest.encode(), limits),
        parsers.parse_file("src/a.jsx", b"import react from 'react'\n", limits),
        parsers.parse_file("src/b.jsx", b"import react from 'react'\n", limits),
    ]


def test_units_are_deduplicated_across_files() -> None:
    units, _ = evidence.build_units(_software_artifacts(), small_limits())
    react_units = [u for u in units if u.statement == "React in use"]
    assert len(react_units) == 1


def test_units_are_capped_by_the_reduction_limit() -> None:
    limits = small_limits(max_evidence_units=3)
    units, _ = evidence.build_units(_software_artifacts(), limits)
    assert len(units) <= 3


def test_claims_and_observations_stay_separate() -> None:
    artifacts = _software_artifacts()
    units, _ = evidence.build_units(artifacts, small_limits())
    record = evidence.build_evidence_record(
        project_name="Shop",
        candidate_description="Built a scalable microservices platform.",
        artifacts=artifacts,
        units=units,
        submission_kind="files",
        source={},
        limitations=[],
    )
    assert (
        record["candidate_claims"]["description"]
        == "Built a scalable microservices platform."
    )
    # The claim text never leaks into observed evidence.
    for section in ("architecture", "implementation", "testing", "infrastructure"):
        for unit in record[section]:
            assert "microservices platform" not in unit["statement"]


def test_absence_gaps_are_stated_for_source_projects_only() -> None:
    artifacts = _software_artifacts()
    units, _ = evidence.build_units(artifacts, small_limits())
    record = evidence.build_evidence_record(
        project_name="Shop",
        candidate_description="d",
        artifacts=artifacts,
        units=units,
        submission_kind="files",
        source={},
        limitations=[],
    )
    assert any("automated tests" in gap for gap in record["potential_gaps"])

    cad = [parsers.parse_file("part.stl", b"solid p\nendsolid", small_limits())]
    cad_units, _ = evidence.build_units(cad, small_limits())
    cad_record = evidence.build_evidence_record(
        project_name="Part",
        candidate_description="d",
        artifacts=cad,
        units=cad_units,
        submission_kind="files",
        source={},
        limitations=[],
    )
    assert not any("automated tests" in gap for gap in cad_record["potential_gaps"])


def test_every_unit_carries_provenance() -> None:
    units, _ = evidence.build_units(_software_artifacts(), small_limits())
    assert units
    for unit in units:
        assert unit.source_path


def test_the_evidence_pack_respects_the_context_ceiling() -> None:
    limits = small_limits(max_ai_context_chars=600)
    artifacts = _software_artifacts()
    units, _ = evidence.build_units(artifacts, small_limits())
    record = evidence.build_evidence_record(
        project_name="Shop",
        candidate_description="Built things.",
        artifacts=artifacts,
        units=units,
        submission_kind="files",
        source={},
        limitations=[],
    )
    pack = evidence.build_evidence_pack(record, units, limits)
    assert len(pack) <= 600
    assert "PROJECT EVIDENCE PACK" in pack


# ── AI interpretation validation ─────────────────────────────────────────────


def _valid_interpretation() -> dict:
    return {
        "claim_assessments": [
            {
                "claim": "Implemented JWT authentication",
                "supporting_evidence": ["Authentication or authorization logic"],
                "limiting_evidence": [],
                "assessment": "strongly supported",
            }
        ],
        "synthesis": "The project demonstrates working full-stack implementation.",
        "meaningful_gaps": ["No deployment evidence."],
        "validation_areas": ["Ask how sessions are invalidated."],
        "evidence_strength": "Moderate",
    }


def test_a_valid_interpretation_passes() -> None:
    result = ai_reasoning.validate_interpretation(_valid_interpretation())
    assert result["evidence_strength"] == "Moderate"


def test_a_capability_must_cite_evidence_that_exists() -> None:
    payload = _valid_interpretation() | {
        "what_it_does": "Takes orders \u2014 and bills them.",
        "capabilities": [
            {"capability": "Order handling", "evidence": ["E1", "E99"]},
            {"capability": "Invented", "evidence": ["E99"]},
        ],
    }
    result = ai_reasoning.validate_interpretation(payload, frozenset({"E1"}))
    assert result["capabilities"] == [{"capability": "Order handling", "evidence": ["E1"]}]
    assert result["what_it_does"] == "Takes orders, and bills them."


def test_a_strength_outside_the_vocabulary_is_refused() -> None:
    payload = _valid_interpretation()
    payload["evidence_strength"] = "Excellent"
    with pytest.raises(ai_reasoning.ProjectReasoningError):
        ai_reasoning.validate_interpretation(payload)


def test_a_careless_assessment_label_is_refused() -> None:
    payload = _valid_interpretation()
    payload["claim_assessments"][0]["assessment"] = "candidate lied"
    with pytest.raises(ai_reasoning.ProjectReasoningError):
        ai_reasoning.validate_interpretation(payload)


def test_a_rating_shaped_number_is_refused() -> None:
    payload = _valid_interpretation()
    payload["synthesis"] = "A solid 8/10 project overall."
    with pytest.raises(ai_reasoning.ProjectReasoningError):
        ai_reasoning.validate_interpretation(payload)


def test_the_strength_vocabulary_matches_the_database_check() -> None:
    # The migration's CHECK enumerates these words; a drift here would let the
    # service write a row the database refuses.
    assert ai_reasoning.STRENGTH_VOCABULARY == {
        "Strong",
        "Moderate",
        "Limited",
        "Insufficient",
    }


# ── The pipeline lifecycle ───────────────────────────────────────────────────


class FakeSession:
    """The pipeline touches exactly get/flush/commit/execute (the read-back)/add
    (the audit row)/delete; nothing else exists to touch, so a stub is honest."""

    def __init__(self, project: CandidateProject) -> None:
        self.project = project
        self.deleted: list[object] = []
        self.added: list[object] = []
        self.saved: list[object] = [None, None]

    async def get(self, model, pk):
        return self.project if pk == self.project.id else None

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        # What a second reader would find: the row as it was last committed.
        self.saved = json.loads(json.dumps(
            [self.project.evidence_json, self.project.evidence_units_json]
        ))

    async def execute(self, _statement):
        return SimpleNamespace(one_or_none=lambda: tuple(self.saved))

    def add(self, row) -> None:
        self.added.append(row)

    async def delete(self, obj) -> None:
        self.deleted.append(obj)


class FakeStore:
    """In-memory object store patched over the real transport's attributes."""

    def __init__(self, objects: dict[str, bytes], *, refuse_delete: bool = False) -> None:
        self.objects = dict(objects)
        self.refuse_delete = refuse_delete

    def get_bytes(self, key: str) -> bytes:
        from app.services.object_storage import ObjectStorageError

        if key not in self.objects:
            raise ObjectStorageError("missing")
        return self.objects[key]

    def delete(self, key: str) -> None:
        if not self.refuse_delete:
            self.objects.pop(key, None)

    def exists(self, key: str) -> bool:
        return key in self.objects


def _files_project() -> CandidateProject:
    project = CandidateProject(
        candidate_id=uuid.uuid4(),
        name="Garage System",
        description="Built a Django garage management system with tests.",
        submission_kind="files",
        status="submitted",
        intake_objects_json=[{"key": "project-intake/p/000-abc", "filename": "app.py"}],
        files_json=[{"filename": "app.py"}],
    )
    project.id = uuid.uuid4()
    project.deletion_attempts = 0
    return project


def _patch_store(monkeypatch: pytest.MonkeyPatch, store: FakeStore) -> None:
    from app.services import object_storage

    monkeypatch.setattr(object_storage, "get_bytes", store.get_bytes)
    monkeypatch.setattr(object_storage, "delete", store.delete)
    monkeypatch.setattr(object_storage, "exists", store.exists)


def _patch_ai(monkeypatch: pytest.MonkeyPatch, *, fail: bool = False) -> None:
    async def fake_interpret(pack: str, refs: frozenset[str]) -> dict:
        if fail:
            raise ai_reasoning.ProjectReasoningError("no")
        assert "PROJECT EVIDENCE PACK" in pack
        return ai_reasoning.validate_interpretation(_valid_interpretation(), refs)

    monkeypatch.setattr(ai_reasoning, "interpret", fake_interpret)


@pytest.mark.asyncio
async def test_happy_path_persists_evidence_then_deletes_the_original(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    store = FakeStore(
        {"project-intake/p/000-abc": b"import django\nfrom django.db import models\n"}
    )
    _patch_store(monkeypatch, store)
    _patch_ai(monkeypatch)
    session = FakeSession(project)

    result = await pipeline.process_project(session, project.id, limits=small_limits())

    assert result.status == STATUS_PROCESSED
    assert result.evidence_json is not None
    assert result.evidence_units_json
    assert result.ai_interpretation_json is not None
    assert result.evidence_strength == "Moderate"
    assert result.original_deleted_at is not None
    assert result.intake_objects_json == []
    assert store.objects == {}, "the temporary original must actually be gone"
    telemetry = result.telemetry_json
    assert telemetry["ai_status"] == "completed"
    assert telemetry["file_count"] == 1
    assert telemetry["ai_context_chars"] > 0


@pytest.mark.asyncio
async def test_a_failed_deletion_is_recorded_and_retryable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    store = FakeStore(
        {"project-intake/p/000-abc": b"import django\n"}, refuse_delete=True
    )
    _patch_store(monkeypatch, store)
    _patch_ai(monkeypatch)
    session = FakeSession(project)

    result = await pipeline.process_project(session, project.id, limits=small_limits())

    # Evidence is durable, deletion is NOT claimed.
    assert result.status == STATUS_PERSISTED
    assert result.original_deleted_at is None
    assert result.deletion_attempts == 1
    assert result.intake_objects_json

    # The sweeper's retry succeeds once the store cooperates.
    store.refuse_delete = False
    done = await pipeline.delete_intake_objects(session, result)
    assert done is True
    assert result.status == STATUS_PROCESSED
    assert result.original_deleted_at is not None


@pytest.mark.asyncio
async def test_ai_failure_keeps_deterministic_evidence_as_partial_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    store = FakeStore({"project-intake/p/000-abc": b"import django\n"})
    _patch_store(monkeypatch, store)
    _patch_ai(monkeypatch, fail=True)
    session = FakeSession(project)

    result = await pipeline.process_project(session, project.id, limits=small_limits())

    assert result.status == STATUS_PARTIALLY_PROCESSED
    assert result.evidence_json is not None
    assert result.ai_interpretation_json is None
    assert result.evidence_strength is None
    # Deterministic evidence is durable, so the original still goes.
    assert result.original_deleted_at is not None


@pytest.mark.asyncio
async def test_a_partial_project_completes_via_the_ai_only_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    store = FakeStore({"project-intake/p/000-abc": b"import django\n"})
    _patch_store(monkeypatch, store)
    _patch_ai(monkeypatch, fail=True)
    session = FakeSession(project)
    await pipeline.process_project(session, project.id, limits=small_limits())
    assert project.status == STATUS_PARTIALLY_PROCESSED

    # Second run: originals are gone, so only the interpretation reruns.
    _patch_ai(monkeypatch, fail=False)

    def must_not_fetch(key: str) -> bytes:
        raise AssertionError("the AI-only path must not touch storage")

    from app.services import object_storage

    monkeypatch.setattr(object_storage, "get_bytes", must_not_fetch)
    result = await pipeline.process_project(session, project.id, limits=small_limits())
    assert result.status == STATUS_PROCESSED
    assert result.ai_interpretation_json is not None


@pytest.mark.asyncio
async def test_a_hostile_archive_fails_security_and_keeps_the_staged_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    project.intake_objects_json = [
        {"key": "project-intake/p/000-abc", "filename": "proj.zip"}
    ]
    hostile = zip_bytes({"../escape.txt": b"x"})
    store = FakeStore({"project-intake/p/000-abc": hostile})
    _patch_store(monkeypatch, store)
    session = FakeSession(project)

    result = await pipeline.process_project(session, project.id, limits=small_limits())

    assert result.status == STATUS_FAILED_SECURITY
    assert result.failure_code == "archive_rejected"
    assert result.evidence_json is None
    # Nothing was persisted, so nothing may be deleted: the staged copy stays
    # for the retry the candidate is offered.
    assert store.objects


@pytest.mark.asyncio
async def test_an_original_that_cannot_be_fetched_is_an_outage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    _patch_store(monkeypatch, FakeStore({}))  # storage does not answer
    with pytest.raises(pipeline.SourceUnavailable):
        await pipeline.process_project(FakeSession(project), project.id, limits=small_limits())


@pytest.mark.asyncio
async def test_a_record_that_does_not_read_back_keeps_the_original(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C5: nothing is deleted for a record that was not saved."""
    project = _files_project()
    store = FakeStore({"project-intake/p/000-abc": b"import django\n"})
    _patch_store(monkeypatch, store)
    _patch_ai(monkeypatch)

    class Lossy(FakeSession):
        async def execute(self, _statement):
            return SimpleNamespace(one_or_none=lambda: ({"half": "a record"}, []))

    session = Lossy(project)
    result = await pipeline.process_project(session, project.id, limits=small_limits())
    assert result.status == STATUS_FAILED_EVIDENCE and result.record_verified_at is None
    assert result.evidence_json is None and result.processed_at is None
    assert store.objects, "the only copy must still be there"
    assert await pipeline.delete_intake_objects(session, result) is False
    assert store.objects


@pytest.mark.asyncio
async def test_the_record_says_exactly_what_was_read_and_the_deletion_is_audited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import hashlib

    data = b"import django\n"
    project = _files_project()
    _patch_store(monkeypatch, FakeStore({"project-intake/p/000-abc": data}))
    _patch_ai(monkeypatch)
    session = FakeSession(project)
    result = await pipeline.process_project(session, project.id, limits=small_limits())
    assert result.source_revision == hashlib.sha256(data).hexdigest()
    assert result.record_verified_at is not None
    assert result.record_verified_at <= result.original_deleted_at
    provenance = result.evidence_json["provenance"]
    assert provenance["parser"] == parsers.PARSER_VERSION
    assert provenance["source"]["uploads"][0]["sha256"] == result.source_revision
    assert result.contribution_json["finding"] == "no_history"
    assert [row.action for row in session.added] == ["project.original_deleted"]


@pytest.mark.asyncio
async def test_the_record_is_ready_before_the_model_is_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A slow model must not hold the assessment, or cost the reading."""
    project = _files_project()
    store = FakeStore({"project-intake/p/000-abc": b"import django\n"})
    _patch_store(monkeypatch, store)

    async def look(_pack: str, _refs: frozenset[str]) -> dict:
        assert project.status == STATUS_PARTIALLY_PROCESSED
        assert project.processed_at is not None and store.objects == {}
        raise ai_reasoning.ProjectReasoningError("no")

    monkeypatch.setattr(ai_reasoning, "interpret", look)
    await pipeline.process_project(FakeSession(project), project.id, limits=small_limits())
    assert project.telemetry_json["ai_status"].startswith("unavailable")


@pytest.mark.asyncio
async def test_an_unreadable_submission_is_failed_extraction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    project.intake_objects_json = [{"key": "project-intake/p/000-abc", "filename": "p.zip"}]
    store = FakeStore({"project-intake/p/000-abc": zip_bytes({"a.png": b"x", "b.png": b"y"})})
    _patch_store(monkeypatch, store)
    session = FakeSession(project)

    result = await pipeline.process_project(session, project.id, limits=small_limits())
    assert result.status == STATUS_FAILED_EXTRACTION
    assert result.failure_code == "nothing_extractable"
    assert "Pictures" in result.status_detail, "the candidate is told why"


@pytest.mark.asyncio
async def test_reprocessing_a_completed_project_is_a_no_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    store = FakeStore({"project-intake/p/000-abc": b"import django\n"})
    _patch_store(monkeypatch, store)
    _patch_ai(monkeypatch)
    session = FakeSession(project)
    first = await pipeline.process_project(session, project.id, limits=small_limits())
    snapshot = dict(first.telemetry_json)

    second = await pipeline.process_project(session, project.id, limits=small_limits())
    assert second.status == STATUS_PROCESSED
    assert second.telemetry_json == snapshot, "a rerun of a completed project does nothing"


@pytest.mark.asyncio
async def test_discard_removes_row_and_staged_objects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = _files_project()
    store = FakeStore({"project-intake/p/000-abc": b"data"})
    _patch_store(monkeypatch, store)
    session = FakeSession(project)

    await pipeline.discard_project(session, project)
    assert session.deleted == [project]
    assert store.objects == {}


# ── The recruiter shape: words, never numbers ────────────────────────────────


def test_recruiter_view_reports_strength_as_a_word() -> None:
    from app.services.projects import context

    project = _files_project()
    project.status = STATUS_PROCESSED
    project.evidence_json = {
        "project_identity": {"domains": ["Software engineering"]},
        "technology_stack": {"technologies": ["Django"], "languages": {"Python": 3}},
        "potential_gaps": ["No automated tests were found in the files that were read."],
        "coverage": {"sentence": "Every file in the project was read."},
    }
    project.evidence_units_json = [
        {"unit_type": "implementation", "statement": "Database queries",
         "source_path": "app.py", "source_detail": "line 3"},
    ]
    project.ai_interpretation_json = ai_reasoning.validate_interpretation(
        _valid_interpretation()
    )
    project.evidence_strength = "Moderate"

    view = context.recruiter_view(project)
    assert view["evidence_strength"] == "Moderate"
    assert view["candidate_description"] == project.description
    assert view["findings"] == [{
        "kind": "implementation", "statement": "Database queries", "names": [],
        "path": "app.py", "location": "line 3",
    }]
    assert view["coverage"] == "Every file in the project was read."
    # No rating-shaped value anywhere in the recruiter payload.
    assert not any(
        isinstance(value, (int, float)) for value in view.values()
    ), "no bare number crosses the recruiter boundary"


def test_the_task_type_is_registered_on_the_reasoning_tier() -> None:
    from app.config import llm_providers

    assert llm_providers.model_for("project_evidence") == llm_providers.MODEL_TERRA

