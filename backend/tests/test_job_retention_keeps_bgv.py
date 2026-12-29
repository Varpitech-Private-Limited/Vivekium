"""The thirty day job-closure purge deletes only what B1 lists (owner, 2026-12-29).

Deleted thirty days after the job closes: the V-HINT report, the questions,
answers and transcript, and the results shown in the job's candidate list
columns. Kept until the candidate deletes the account: the profile and resume,
the compensation details, and the background verification. Account deletion
still removes the background verification with everything else.
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from tests.recording_world import World, cleanup, factory_or_skip, seed


def _stub_media(monkeypatch) -> None:
    """No stored media on this job; the store is not the question here."""
    from app.services import assessment_media_retention as media_retention

    async def _keys(session, job_id):
        return []

    monkeypatch.setattr(media_retention, "object_keys_for_job", _keys)
    monkeypatch.setattr(
        media_retention,
        "delete_objects",
        lambda found: media_retention.MediaDeletion(deleted=0, remaining=()),
    )


async def _seed_everything(factory, w: World) -> uuid.UUID:
    """A job closed 31 days ago, with every record B1 names on it."""
    from app.core.db import superadmin_scope

    now = datetime.now(timezone.utc)
    await seed(factory, w, job_purge_due_at=now - timedelta(days=1))
    profile = uuid.uuid4()
    p = {"t": str(w.tenant_id), "j": str(w.job_id), "l": str(w.link_id),
         "c": str(w.cand_id), "conv": str(w.conv_id), "p": str(profile),
         "rep": str(uuid.uuid4())}
    statements = [
        "UPDATE jobs SET closed_at = now() - interval '31 days' WHERE id = :j",
        # Profile and resume.
        "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text, resume_url) "
        "VALUES (:p, :c, :t, 'Kafka and Postgres', 'resumes/one.pdf')",
        # Compensation on the application, and the AI Match reading.
        "UPDATE job_candidate_links SET profile_id = :p, "
        "validation_json = CAST(:v AS jsonb), yukti_status = 'scored', "
        "yukti_pre_score = 81, yukti_scored_at = now(), "
        "evidence_tags_json = CAST(:tags AS jsonb) WHERE id = :l",
        # Transcript, answers and questions.
        "INSERT INTO assessment_messages (id, tenant_id, conversation_id, ordinal, "
        "speaker, domain, content, evidence_gap) VALUES (gen_random_uuid(), :t, :conv, "
        "0, 'candidate', 'technical', 'I built the pipeline.', false)",
        "INSERT INTO assessment_cases (id, tenant_id, job_candidate_link_id, ordinal, "
        "title, situation) VALUES (gen_random_uuid(), :t, :l, 1, 'Case', 'Situation')",
        "INSERT INTO join_stay_answers (id, tenant_id, job_id, job_candidate_link_id, "
        "answers_json, finished_at) VALUES (gen_random_uuid(), :t, :j, :l, "
        "'{\"growth\": \"Yes\"}'::jsonb, now())",
        # The V-HINT report, and the analysis behind the V-HINT and Join columns.
        "INSERT INTO functional_skills_reports (id, tenant_id, job_id, "
        "job_candidate_link_id, grade, overall_summary, synthesized_at) VALUES "
        "(:rep, :t, :j, :l, 'non_managerial', 'A summary.', now())",
        # Written from its report, as `vhint.generation` writes every one; it
        # is insert-only and leaves by cascade from the report.
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, "
        "source_report_id, report_version, settings_version, overall_phrase, "
        "recommendation, content_json) VALUES (gen_random_uuid(), :t, :j, :l, :rep, "
        "'4.0', 1, 'Matching', 'Proceed', '{}'::jsonb)",
        # Background verification: the candidate's own records and the job's run.
        "INSERT INTO bgv_inquiries (id, candidate_id, employer_name, departmental_email, "
        "domain_match_result, status, reply_token) VALUES (gen_random_uuid(), :c, "
        "'Prior Corp', 'hr@prior.example', 'matched', 'collected', :tok)",
        "INSERT INTO candidate_bgv_documents (id, candidate_id, document_type, object_key, "
        "original_filename, mime_type, size_bytes, sha256, uploaded_at, created_at) "
        "VALUES (gen_random_uuid(), :c, 'address_proof', 'bgv/one.png', 'one.png', "
        "'image/png', 10, :sha, now(), now())",
    ]
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                for sql in statements:
                    await s.execute(text(sql), p | {
                        "v": json.dumps({"current_ctc": "12 LPA", "expected_ctc": "15 LPA"}),
                        "tags": json.dumps([{"text": "Kafka", "polarity": "positive"}]),
                        "tok": uuid.uuid4().hex,
                        "sha": uuid.uuid4().hex + uuid.uuid4().hex,
                    })
                employment = uuid.uuid4()
                await s.execute(text(
                    "INSERT INTO candidate_employments (id, candidate_id, employer_name, "
                    "designation, started_on, ended_on, hr_name, hr_email, created_at) "
                    "VALUES (:e, :c, 'Alpha', 'Engineer', :s, DATE '2022-01-01', 'HR', "
                    "'hr@alpha.test', now())"
                ), {"e": str(employment), "c": p["c"], "s": date(2019, 1, 1)})
                run = uuid.uuid4()
                await s.execute(text(
                    "INSERT INTO bgv_runs (id, tenant_id, job_candidate_link_id, job_id, "
                    "candidate_id, day0_at, window_ends_at) VALUES (:r, :t, :l, :j, :c, "
                    "now() - interval '40 days', now() - interval '33 days')"
                ), p | {"r": str(run)})
                await s.execute(text(
                    "INSERT INTO bgv_verifications (id, tenant_id, candidate_id, "
                    "candidate_employment_id, bgv_run_id, status) VALUES "
                    "(gen_random_uuid(), :t, :c, :e, :r, 'pending')"
                ), p | {"e": str(employment), "r": str(run)})
                await s.execute(text(
                    "INSERT INTO email_log (id, tenant_id, job_id, candidate_id, email_type, "
                    "recipient_email, subject, body) VALUES (gen_random_uuid(), :t, :j, :c, "
                    "'bgv_verification', 'hr@alpha.test', 'Verification', 'Please confirm')"
                ), p)
    return profile


_COUNTS = text(
    "SELECT "
    "(SELECT count(*) FROM functional_skills_reports WHERE job_id = :j) AS reports, "
    "(SELECT count(*) FROM vhint_analyses WHERE job_id = :j) AS analyses, "
    "(SELECT count(*) FROM assessment_conversations WHERE job_id = :j) AS conversations, "
    "(SELECT count(*) FROM assessment_messages WHERE conversation_id = :conv) AS transcript, "
    "(SELECT count(*) FROM assessment_cases WHERE job_candidate_link_id = :l) AS questions, "
    "(SELECT count(*) FROM join_stay_answers WHERE job_id = :j) AS answers, "
    "(SELECT count(*) FROM profiles WHERE candidate_id = :c AND resume_url IS NOT NULL) "
    "  AS resumes, "
    "(SELECT count(*) FROM job_candidate_links WHERE id = :l "
    "  AND validation_json ->> 'expected_ctc' = '15 LPA') AS compensation, "
    "(SELECT count(*) FROM job_candidate_links WHERE id = :l "
    "  AND yukti_pre_score IS NOT NULL) AS ai_match, "
    "(SELECT count(*) FROM bgv_runs WHERE job_id = :j) AS bgv_runs, "
    "(SELECT count(*) FROM bgv_verifications WHERE candidate_id = :c) AS verifications, "
    "(SELECT count(*) FROM bgv_inquiries WHERE candidate_id = :c) AS inquiries, "
    "(SELECT count(*) FROM candidate_bgv_documents WHERE candidate_id = :c) AS documents, "
    "(SELECT count(*) FROM candidate_employments WHERE candidate_id = :c) AS employments, "
    "(SELECT count(*) FROM email_log WHERE job_id = :j "
    "  AND email_type = 'bgv_verification') AS bgv_mail"
)

_BGV = ("bgv_runs", "verifications", "inquiries", "documents", "employments", "bgv_mail")
_KEPT = ("resumes", "compensation", *_BGV)
_DELETED = ("reports", "analyses", "conversations", "transcript", "questions",
            "answers", "ai_match")


def _ids(w: World) -> dict[str, str]:
    return {"j": str(w.job_id), "l": str(w.link_id), "c": str(w.cand_id),
            "conv": str(w.conv_id)}


@pytest.mark.asyncio
async def test_the_sweep_keeps_bgv_profile_resume_and_compensation(monkeypatch) -> None:
    from app.api.bgv import _history_out
    from app.core.db import superadmin_scope
    from app.services import job_assessment_retention as retention

    _stub_media(monkeypatch)
    engine, factory = await factory_or_skip()
    w = World()
    try:
        await _seed_everything(factory, w)
        async with factory() as s:
            async with superadmin_scope(s):
                before = dict((await s.execute(_COUNTS, _ids(w))).mappings().one())
        assert all(before[name] > 0 for name in (*_KEPT, *_DELETED)), before

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    due = [job for job in await retention.jobs_due_for_purge(s, limit=10_000)
                           if job.id == w.job_id]
                    assert due, "a job closed 31 days ago is due"
                    outcome = await retention.purge_job(s, due[0])
        assert outcome.completed is True

        # Read back from a second connection.
        async with factory() as s:
            async with superadmin_scope(s):
                after = dict((await s.execute(_COUNTS, _ids(w))).mappings().one())
                # The candidate's account still shows the employment history.
                history = await _history_out(s, w.cand_id)
                link = (await s.execute(text(
                    "SELECT yukti_status, evidence_tags_json FROM job_candidate_links "
                    "WHERE id = :l"), _ids(w))).one()
        assert {name: after[name] for name in _DELETED} == dict.fromkeys(_DELETED, 0)
        assert {name: after[name] for name in _KEPT} == {name: before[name] for name in _KEPT}
        assert [e.employer_name for e in history.employments] == ["Alpha"]
        assert tuple(link) == ("pending", [])
    finally:
        await cleanup(factory, w)
        await engine.dispose()


@pytest.mark.asyncio
async def test_account_deletion_still_removes_the_bgv() -> None:
    from app.core.db import superadmin_scope
    from app.services import erasure

    engine, factory = await factory_or_skip()
    w = World()
    try:
        await _seed_everything(factory, w)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await erasure.cascade_erasure(s, w.cand_id)
        async with factory() as s:
            async with superadmin_scope(s):
                after = dict((await s.execute(_COUNTS, _ids(w))).mappings().one())
                mail = (await s.execute(text(
                    "SELECT recipient_email, body FROM email_log WHERE job_id = :j "
                    "AND email_type = 'bgv_verification'"), _ids(w))).all()
        rows = [name for name in _BGV if name != "bgv_mail"]
        assert {name: after[name] for name in rows} == dict.fromkeys(rows, 0)
        # The BGV mail row stays for the delivery record, its content scrubbed.
        assert [tuple(m) for m in mail] == [("[erased]", "[erased]")]
    finally:
        await cleanup(factory, w)
        await engine.dispose()
