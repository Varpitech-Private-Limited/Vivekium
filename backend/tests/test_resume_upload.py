"""Resume storage + candidate self-upload guarantees.

Two layers, matching the repo's convention (see test_seed / test_rls):
- DB-free unit tests on `declare_upload` / `check_upload` (rebuild phase 3,
  task 3.7) and the seed script's `store_resume_bytes`, no network; always run.
- One live integration test proving a candidate `apply` creates a FRESH Profile
  every time (claude.md rule 6). It SKIPS cleanly when no database is reachable
  and runs for real inside the backend container.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.api import candidates as cand_mod
from app.services import object_storage, resume_storage
from tests.application_fixtures import VALIDATION_PAYLOAD as _VALIDATION, complete_profile
from tests.direct_upload_fixtures import FakeUploads
from tests.project_fixtures import pdf_bytes
from tests.support.tenant_cleanup import purge_tenants_sql

PDF = pdf_bytes()


class _FakeSettings:
    def __init__(self, s3_bucket: str) -> None:
        self.s3_bucket = s3_bucket
        self.aws_region = "ap-south-1"
        self.s3_endpoint_url = ""


# ── store_resume_bytes (the seed script's path): URL on success, 503 when not ──

async def test_store_resume_bytes_returns_metadata_on_success(monkeypatch) -> None:
    monkeypatch.setattr(resume_storage, "get_settings",
                        lambda: _FakeSettings("test-private"))
    monkeypatch.setattr(object_storage, "get_settings",
                        lambda: _FakeSettings("test-private"))
    monkeypatch.setattr(
        resume_storage,
        "_upload_or_get_existing",
        lambda data, sha, filename, mime: {
            "object_name": f"resumes/{sha}",
            "size": len(data),
            "etag": "d41d8cd98f00b204e9800998ecf8427e",
            "created_at": datetime.now(timezone.utc),
        },
    )

    asset = await resume_storage.store_resume_bytes(PDF, "cv.pdf")
    assert asset.secure_url.startswith("s3://test-private/resumes/")
    assert asset.original_filename == "cv.pdf"


async def test_store_resume_bytes_rejects_unconfigured_storage(monkeypatch) -> None:
    monkeypatch.setattr(resume_storage, "get_settings", lambda: _FakeSettings(""))
    monkeypatch.setattr(object_storage, "get_settings", lambda: _FakeSettings(""))
    object_storage.reset_client()
    with pytest.raises(cand_mod.HTTPException) as exc:
        await resume_storage.store_resume_bytes(PDF, "cv.pdf")
    assert exc.value.status_code == 503


# ── Validation: before the link (declare) and on arrival (check) ─────────────

def test_upload_rejects_oversized_file() -> None:
    with pytest.raises(cand_mod.HTTPException) as declared:
        resume_storage.declare_upload(
            "huge.pdf", "application/pdf", resume_storage.MAX_RESUME_BYTES + 1
        )
    assert declared.value.status_code == 413
    big = b"%PDF-" + b"x" * resume_storage.MAX_RESUME_BYTES
    with pytest.raises(cand_mod.HTTPException) as arrived:
        resume_storage.check_upload(big, "huge.pdf")
    assert arrived.value.status_code == 413


def test_upload_rejects_wrong_type() -> None:
    with pytest.raises(cand_mod.HTTPException) as exc:
        resume_storage.declare_upload("notes.txt", "text/plain", 5)
    assert exc.value.status_code == 422


def test_upload_rejects_empty_file() -> None:
    with pytest.raises(cand_mod.HTTPException) as exc:
        resume_storage.check_upload(b"", "cv.pdf")
    assert exc.value.status_code == 422


def test_upload_accepts_docx_by_extension() -> None:
    # Some browsers send application/octet-stream for .docx; extension wins.
    filename = resume_storage.declare_upload("resume.docx", "application/octet-stream", 12)
    assert filename == "resume.docx"
    mime_type = resume_storage.check_upload(b"PK\x03\x04 docx", filename)
    assert mime_type.endswith("wordprocessingml.document")


# ── seed identity derivation (DB-free) ───────────────────────────────────────

def test_seed_identity_is_deterministic_and_non_deliverable() -> None:
    from app.scripts.seed_resumes import derive_identity

    ident = derive_identity("Resume_07_Vikramaditya_Verma.docx")
    assert ident["full_name"] == "Vikramaditya Verma"
    assert ident["email"] == "vikramaditya.verma07@candidates.pickready.test"
    assert "example.com" not in ident["email"]
    assert ident["public_id"] == "resume_07_vikramaditya_verma"
    # Stable across calls.
    assert derive_identity("Resume_07_Vikramaditya_Verma.docx") == ident


# ── Live: apply creates a NEW profile every time (rule 6) ────────────────────

async def _factory_or_skip():
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.core.config import get_settings

    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 — no DB reachable
        await engine.dispose()
        pytest.skip("no database reachable — skipping apply integration test")
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def test_apply_creates_a_fresh_profile_each_time(monkeypatch) -> None:
    from datetime import datetime, timezone

    from sqlalchemy import select

    from app.api import portal as portal_mod
    from app.api.deps import CurrentUser
    from app.core.db import superadmin_scope
    from app.core.security import AUDIENCE_CANDIDATE
    from app.models import (
        Candidate, Job, JobCandidateLink, JobStatus, Profile, Role, Tenant, User,
    )
    from app.models.enums import LinkSource, UserStatus

    engine, factory = await _factory_or_skip()

    # Never touch the object store from the test: uploads already checked.
    uploads = FakeUploads().install(monkeypatch)

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    email = f"apply-{uuid.uuid4().hex[:8]}@candidates.pickready.test"
    now = datetime.now(timezone.utc)
    try:
        # ── Fixture: a candidate the tenant has already contacted + 3 jobs ──
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    s.add(Tenant(id=tenant_id, name="ApplyTest", domain=f"{tenant_id}.apply.test"))
                    s.add(User(id=user_id, email=email, role=Role.candidate,
                               tenant_id=None, full_name="Apply Tester",
                               status=UserStatus.active))
                    await s.flush()
                    s.add(Candidate(id=uuid.uuid4(), email=email, user_id=user_id,
                                    full_name="Apply Tester", consent_databank=True))
                    jobs = [uuid.uuid4() for _ in range(3)]
                    for jid in jobs:
                        s.add(Job(id=jid, tenant_id=tenant_id, title="Role", jd_json={},
                                  status=JobStatus.ratified, ratified_at=now))
                    await s.flush()
                    cand = (await s.execute(
                        select(Candidate).where(Candidate.email == email)
                    )).scalar_one()
                    # Pre-existing link => tenant has "contacted" this candidate.
                    s.add(JobCandidateLink(tenant_id=tenant_id, job_id=jobs[0],
                                           candidate_id=cand.id, source=LinkSource.fresh))
        cand_id = cand.id
        await complete_profile(factory, cand_id)
        user = CurrentUser(user_id=user_id, tenant_id=None, role=Role.candidate,
                           audience=AUDIENCE_CANDIDATE)

        # ── Apply to two DIFFERENT jobs; each must mint a new Profile ──
        profile_ids: list[uuid.UUID] = []
        for jid in jobs[1:]:
            async with factory() as s:
                async with s.begin():
                    async with superadmin_scope(s):
                        # Keyword-only after job_id (api/portal.apply_to_job).
                        out = await portal_mod.apply_to_job(
                            jid,
                            resume_upload_id=uuid.UUID(uploads.add("resume", PDF, "cv.pdf")),
                            reuse_previous=False,
                            application_source="direct",
                            user=user, session=s, validation=_VALIDATION,
                        )
                        link = (await s.execute(
                            select(JobCandidateLink).where(
                                JobCandidateLink.id == out.link_id)
                        )).scalar_one()
                        profile_ids.append(link.profile_id)

        assert len(profile_ids) == 2
        assert profile_ids[0] != profile_ids[1], "each application must create a NEW profile"

        # And both are real, distinct Profile rows for this candidate.
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    rows = (await s.execute(
                        select(Profile).where(Profile.candidate_id == cand_id)
                    )).scalars().all()
        assert {str(p) for p in profile_ids} <= {str(r.id) for r in rows}
        assert len(rows) >= 2
        # Fresh resume stored on each (never reused/blank).
        assert all(r.resume_url for r in rows)
    finally:
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    from sqlalchemy import text
                    await s.execute(text(purge_tenants_sql("id = :t")),
                                    {"t": str(tenant_id)})
                    await s.execute(text("DELETE FROM candidates WHERE id = :c"),
                                    {"c": str(cand_id)})
                    await s.execute(text("DELETE FROM users WHERE id = :u"),
                                    {"u": str(user_id)})
        await engine.dispose()
