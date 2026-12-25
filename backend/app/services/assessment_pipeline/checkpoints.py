"""Stage checkpoints: a scoring run resumes after its paid work (Humalligence T2).

    evidence (1)  ->  grading (2)  ->  composition (3)  ->  [CHECKPOINT]  ->  persistence (4)

The paid half of a scoring run is Miti's grading and Siddhi's composition.
Everything after it is database writes, which can still fail: a connection
the cluster closed, a commit that did not land, a defect in a writer. Before
this module such a failure re-ran the whole paid chain on the retry.

With `durable_scoring_pipeline` on, the orchestrator stores the composed
report and Miti's working (both plain JSON, the values the writers insert)
as ONE row per (application, stage) and COMMITS it before persistence starts.
A rerun whose inputs are unchanged reads the row and goes straight to the
writes; no model is called again. The row is deleted in the transaction that
writes the report, so it exists only between a failure and the rerun, and the
job-closure purge removes any left behind.

IDEMPOTENT PER STAGE. The row is keyed on (application, stage) and carries a
digest of the inputs it was made from: a rerun over different inputs (another
conversation, other answers) ignores it and composes again, and the new row
replaces the old one. A payload that is not plain JSON is not stored and the
run says so in the log (`scoring_checkpoint.not_saved`), then carries on
exactly as it would with the setting off.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from typing import Any, Mapping

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.assessment_pipeline.types import AssessmentInputs

logger = logging.getLogger(__name__)

__all__ = ["STAGE_COMPOSED", "clear", "digest", "load", "save_and_commit"]

#: Grading and composition are done; only the writes remain.
STAGE_COMPOSED = "composed"


def digest(inputs: AssessmentInputs) -> str:
    """What the stored stage was made from: the conversation, the questions,
    the answers graded and the conduct steps."""
    material = {
        "conversation": str(inputs.conversation.id),
        "questions": sorted(str(question.id) for question in inputs.questions),
        "answers": {key: list(value) for key, value in sorted(inputs.answers.items())},
        "conduct_steps": inputs.conduct_steps,
    }
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()


async def load(
    session: AsyncSession, link_id: uuid.UUID, stage: str, input_digest: str
) -> dict[str, Any] | None:
    """The stored stage, or None when there is none for these inputs."""
    row = (
        await session.execute(
            text(
                "SELECT input_digest, payload FROM scoring_checkpoints "
                "WHERE job_candidate_link_id = :lid AND stage = :stage"
            ),
            {"lid": str(link_id), "stage": stage},
        )
    ).first()
    if row is None:
        return None
    if row[0] != input_digest:
        logger.info("scoring_checkpoint.stale link_id=%s stage=%s", link_id, stage)
        return None
    return dict(row[1])


def _plain(payload: Mapping[str, Any]) -> str | None:
    """The payload as JSON, or None when it would not come back the same."""
    try:
        encoded = json.dumps(payload)
    except (TypeError, ValueError):
        return None
    return encoded if json.loads(encoded) == payload else None


async def save_and_commit(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    stage: str,
    input_digest: str,
    payload: Mapping[str, Any],
) -> bool:
    """Store the stage and COMMIT, so a later failure cannot take it back.

    False, with the reason logged, when the payload is not plain JSON: the run
    then continues without a checkpoint, as it does with the setting off.
    """
    encoded = _plain(payload)
    if encoded is None:
        logger.warning(
            "scoring_checkpoint.not_saved link_id=%s stage=%s reason=not_plain_json",
            link_id, stage,
        )
        return False
    await session.execute(
        text(
            "INSERT INTO scoring_checkpoints "
            "(tenant_id, job_candidate_link_id, stage, input_digest, payload) "
            "VALUES (:tid, :lid, :stage, :digest, CAST(:payload AS jsonb)) "
            "ON CONFLICT (job_candidate_link_id, stage) DO UPDATE SET "
            "input_digest = EXCLUDED.input_digest, payload = EXCLUDED.payload, created_at = now()"
        ),
        {
            "tid": str(tenant_id), "lid": str(link_id), "stage": stage,
            "digest": input_digest, "payload": encoded,
        },
    )
    await session.commit()
    logger.info("scoring_checkpoint.saved link_id=%s stage=%s", link_id, stage)
    return True


async def clear(session: AsyncSession, link_id: uuid.UUID) -> None:
    """Remove the application's stages. Called in the report's own transaction."""
    await session.execute(
        text("DELETE FROM scoring_checkpoints WHERE job_candidate_link_id = :lid"),
        {"lid": str(link_id)},
    )
