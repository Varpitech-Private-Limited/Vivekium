"""The two-stage, per-item consent catalogue (vivekium feature 6).

THE ITEMS ARE DATA, AND THE SERVER IS THEIR ONLY AUTHOR. Seven items: the
brief's six and feature 4's statutory-identifier tick (PAN / PF / ESI: consent
only, NO numbers collected, NO numbers stored). Change request 23's optional
cross-employer evidence reuse was RETIRED on 2026-09-25 with the feature it
authorised (`RETIRED_KEYS`). Each is recorded
individually with its own timestamp in `candidate_consents` (migration 0101),
which is the ONE table behind the brief's "three destinations": the candidate
record (portal), the BGV record (the recruiter's BGV response) and the
candidate page in the Executive Profile all READ this table, so one write is
all three destinations by construction rather than by three writes that could
disagree.

A NEW PURPOSE GETS A NEW ITEM, NEVER A WIDER READING OF AN OLD ONE. That is
what the catalogue is for: `profile_retention` says a profile "may be
CONSIDERED by employer clients registered on the platform", and evidence
gathered while hiring for one employer being reused to GRADE the candidate
for another is a different act that sentence does not describe. An item may
also be OPTIONAL (`required=False`): the stage says when it is asked, and
`required` says what declining costs. `STAGE_A_REQUIRED_KEYS` is what the
profile gate refuses over, so an optional consent can never become a
condition of having a profile.

Stage A is asked at registration. Stage B, the per-item list once asked before
the assessment, was RETIRED on 2026-12-21 (owner, walkthrough line 1246): the
assessment now asks one agreement to the Terms of Service and Privacy Policy
(`assessment_consent.record_consent`), with what the tick covers stated beside
it (the terms in `assessment_consent.terms_for`; `RETIRED_KEYS`).

THE WORDING RULES, both enforced by `tests/test_platform_audit.py`: no em
dash anywhere, and never the forbidden relationship terms; the sanctioned
phrase is "employer clients registered on the platform". The brief's own
templates carry both violations and are reproduced here for their SUBSTANCE,
re-set to comply.

A RE-AFFIRMATION MOVES THE TIMESTAMP. UNIQUE (candidate, item): the standing
row answers "does this consent stand, since when", which is the question the
renewal cycle (feature 8) and an erasure receipt both ask.

AND EVERY ACT IS ALSO APPENDED, which is migration 0117 and supersedes 0101's
"the audit log is where the history of acts lives". It cannot be: `audit_log`
rows deliberately SURVIVE `erasure.cascade_erasure` (no foreign key, on
purpose), while feature 7 deletes a candidate's consent records WITH their
profile. Two opposite retention rules cannot share one table, so
`candidate_consent_events` carries the history under the cascade the subject
is owed. Read 0117's docstring before changing any of this.

THE WORDING IS VERSIONED, AND A VERSION IS HALF A CHANGE. Editing an item's
`text` without bumping its `version` silently re-describes every consent
already given under the old words; `tests/test_consent_catalog.py` pins each
(key, version) to the digest of its text and fails on exactly that edit. Every
act stores the version, the digest AND the verbatim sentence, because a digest
proves a stored sentence was not altered and cannot reconstruct one that no
longer exists in the source.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

STAGE_REGISTRATION = "A"
#: Asked on the assessment's start screen, once per assessment (Final Build
#: Document section 5). Not a registration item: the profile gate never asks it.
STAGE_ASSESSMENT = "B"

#: How a consent arrived, recorded so a dispute can say which screen asked.
SOURCE_REGISTRATION = "registration"
SOURCE_PORTAL = "portal"
SOURCE_ASSESSMENT = "assessment"

#: What an act decided (migration 0155). Every act before it was an acceptance.
DECISION_ACCEPTED = "accepted"
DECISION_REJECTED = "rejected"


@dataclass(frozen=True)
class ConsentItem:
    """One tickable consent, and the version of the words it was ticked under.

    `version` starts at 1 and is bumped by hand whenever `text` changes, the
    same discipline `app/prompts` follows for its `# version:` header. It is
    not derived from the digest: a version is a decision that the new wording
    is a NEW thing to consent to, and deriving it from the bytes would bump it
    for a corrected comma as readily as for a changed meaning.
    """

    key: str
    stage: str
    text: str
    version: int = 1
    #: Whether refusing it stops the candidate. The STAGE says when an item is
    #: asked; this says what declining costs. The brief's own items are all
    #: mandatory; an item covering a purpose the candidate can live without
    #: must not be able to hold their profile hostage, and an optional item
    #: that blocked would be a mandatory item with softer wording.
    required: bool = True


def text_digest(item: ConsentItem) -> str:
    """The digest stamped beside a consent, so a later edit is detectable.

    Over the text alone: the key and the stage identify the slot, the text is
    the thing consented to, and mixing them would change the digest of words
    that did not change the day an item moved stage.
    """
    return hashlib.sha256(item.text.encode("utf-8")).hexdigest()


#: The catalogue. Keys are permanent identifiers: they land in rows, so
#: renaming one orphans every consent already given under it.
CONSENT_ITEMS: tuple[ConsentItem, ...] = (
    ConsentItem(
        key="profile_retention",
        stage=STAGE_REGISTRATION,
        text=(
            "My profile and verified information will be retained and may be "
            "considered by employer clients registered on the platform who "
            "post openings."
        ),
    ),
    ConsentItem(
        key="media_and_records_access",
        stage=STAGE_REGISTRATION,
        text=(
            "My photos and background verification records will be stored "
            "and may be accessed by employer clients registered on the "
            "platform for current and future hiring decisions."
        ),
        # 2: "assessment videos" removed, no video is recorded (owner, 2026-12-28).
        version=2,
    ),
    # Optional, so it never holds a profile hostage; required by the BGV
    # routes, which answer 409 until it stands (owner, 2026-12-21).
    ConsentItem(
        key="hr_contact_dpdp",
        stage=STAGE_REGISTRATION,
        required=False,
        text=(
            "I consent to the platform contacting my previous employers' HR "
            "teams for employment verification."
        ),
        version=2,
    ),
    # The voice consent of the start screen, its own tick, never ticked in
    # advance (owner, 2026-12-30): recorded by `assessment_consent.record_consent`
    # when the candidate ticks it, at the moment of that assessment's consent.
    ConsentItem(
        key="assessment_audio",
        stage=STAGE_ASSESSMENT,
        text=(
            "I agree to use my voice on these terms. If you speak, your browser "
            "changes your voice into text. Depending on your device, this happens "
            "on your computer or through the speech service of Google (Chrome) or "
            "Apple (Safari), under their terms. Vivekium receives and stores only "
            "the text."
        ),
        # 2: the owner's words for the separate voice tick (2026-12-30).
        # 3: the browser turns speech into text (owner, 2027-01-01). Version 2
        # was an agreement to another use of the voice, so it does not stand
        # for this one (`assessment_consent.voice_agreed`).
        version=3,
    ),
)

ITEMS_BY_KEY: dict[str, ConsentItem] = {item.key: item for item in CONSENT_ITEMS}

#: Items that were once asked and are no longer, with the date they retired.
#: A retired key is never offered and never recorded again (`record_items`
#: raises on it, the registration route answers 422), but the acts already
#: given under it stay readable: `candidate_consent_events` carries the
#: verbatim sentence, so `history_for` still answers what was agreed to.
#:
#: `cross_employer_evidence_reuse` (change request 23) authorised reusing
#: portable evidence to establish another employer's criteria. Nothing reuses
#: evidence any more: every item of every assessment is asked (Phase 3,
#: 2026-09-25), so asking for the consent would be asking permission for
#: something the product does not do.
#:
#: Four of the five Stage B items were asked one tick each before the
#: assessment and are replaced by the single agreement to the Terms (owner,
#: 2026-12-21). The fifth, contacting previous employers' HR teams, is its own
#: purpose: it moved to Privacy Consent, where the candidate accepts or rejects it.
RETIRED_KEYS: dict[str, str] = {
    "cross_employer_evidence_reuse": "2026-09-25",
    "job_scoped_assessment_data": "2026-12-21",
    "bgv_portability": "2026-12-21",
    "accuracy_declaration": "2026-12-21",
    "statutory_identifier_verification": "2026-12-21",
}

STAGE_A_KEYS: tuple[str, ...] = tuple(
    item.key for item in CONSENT_ITEMS if item.stage == STAGE_REGISTRATION
)
#: The registration items that BLOCK. `STAGE_A_KEYS` is what a screen shows;
#: this is what the profile gate refuses over, and the two are different sets
#: the moment an optional item exists. Deriving it rather than listing it
#: means an item added as optional cannot become mandatory by being forgotten
#: about here.
STAGE_A_REQUIRED_KEYS: tuple[str, ...] = tuple(
    item.key
    for item in CONSENT_ITEMS
    if item.stage == STAGE_REGISTRATION and item.required
)


async def record_items(
    session: AsyncSession,
    *,
    candidate_id: uuid.UUID,
    keys: list[str] | tuple[str, ...],
    source: str,
    now: datetime | None = None,
) -> int:
    """Record (or re-affirm) each named item, individually timestamped.

    TWO WRITES PER ITEM, AND ONE WRITER FOR BOTH. The standing row answers
    "does this stand, since when" and is upserted; the event row is appended
    and never touched again, carrying the version, the digest and the verbatim
    wording in force at this moment. Routing both through this one function is
    what keeps a history and its mirror from disagreeing, the same reason
    `apply_transition` is the only writer of `pipeline_status`.

    An unknown key RAISES rather than writing an unreadable row: the caller
    is code, not a candidate, so a bad key is a bug and silence would bury
    it. Returns how many items were recorded. `now` lets a caller stamp the
    act with the moment of the agreement it belongs to (`accepted_at`).
    """
    now = now or datetime.now(timezone.utc)
    written = 0
    for key in keys:
        if key not in ITEMS_BY_KEY:
            raise ValueError(f"unknown consent item key: {key!r}")
        item = ITEMS_BY_KEY[key]
        digest = text_digest(item)
        params = {
            "cid": str(candidate_id),
            "key": key,
            "stage": item.stage,
            "source": source,
            "version": item.version,
            "digest": digest,
            "now": now,
        }
        await session.execute(
            text(
                "INSERT INTO candidate_consents "
                "(id, candidate_id, item_key, stage, source, consented_at, "
                "item_version, text_sha256) "
                "VALUES (:id, :cid, :key, :stage, :source, :now, "
                ":version, :digest) "
                "ON CONFLICT (candidate_id, item_key) "
                "DO UPDATE SET consented_at = :now, source = :source, "
                "item_version = :version, text_sha256 = :digest"
            ),
            {"id": str(uuid.uuid4()), **params},
        )
        await session.execute(
            text(
                "INSERT INTO candidate_consent_events "
                "(id, candidate_id, item_key, stage, source, item_version, "
                "consent_text, text_sha256, recorded_at) "
                "VALUES (:id, :cid, :key, :stage, :source, :version, "
                ":body, :digest, :now)"
            ),
            {"id": str(uuid.uuid4()), "body": item.text, **params},
        )
        written += 1
    return written


async def items_for(
    session: AsyncSession, candidate_id: uuid.UUID
) -> list[dict[str, Any]]:
    """Every catalogue item with its consent stamp, or None when never given.

    ALWAYS the full catalogue, present or not, the compliance-slots pattern:
    an absent consent must render as "not given" rather than hide in a short
    list.

    `text` is the CURRENT wording and `consented_version` is what the
    candidate actually agreed to, so the two disagreeing is the whole signal:
    `wording_current` is False when an item has been re-worded since, which is
    a standing consent to words nobody is showing any more. A row written
    before migration 0117 carries no version, and reports None rather than a
    number invented to fill the column.
    """
    rows = {
        row[0]: (row[1], row[2])
        for row in (
            await session.execute(
                text(
                    "SELECT item_key, consented_at, item_version "
                    "FROM candidate_consents WHERE candidate_id = :cid"
                ),
                {"cid": str(candidate_id)},
            )
        ).all()
    }
    # The latest act per item says whether a consent with no standing row was
    # rejected or simply never asked.
    latest = {
        row[0]: (row[1], row[2])
        for row in (
            await session.execute(
                text(
                    "SELECT DISTINCT ON (item_key) item_key, decision, recorded_at "
                    "FROM candidate_consent_events WHERE candidate_id = :cid "
                    "ORDER BY item_key, recorded_at DESC, id DESC"
                ),
                {"cid": str(candidate_id)},
            )
        ).all()
    }
    payload: list[dict[str, Any]] = []
    for item in CONSENT_ITEMS:
        consented_at, consented_version = rows.get(item.key, (None, None))
        last_decision, decided_at = latest.get(item.key, (None, None))
        if consented_at is not None:
            decision, decided_at = DECISION_ACCEPTED, consented_at
        elif last_decision == DECISION_REJECTED:
            decision = DECISION_REJECTED
        else:
            decision, decided_at = None, None
        payload.append(
            {
                "key": item.key,
                "stage": item.stage,
                "text": item.text,
                "version": item.version,
                "required": item.required,
                "consented_at": consented_at,
                "consented_version": consented_version,
                "wording_current": consented_version == item.version,
                "decision": decision,
                "decided_at": decided_at,
            }
        )
    return payload


async def reject_item(
    session: AsyncSession,
    *,
    candidate_id: uuid.UUID,
    key: str,
    source: str,
) -> None:
    """Record that the candidate REJECTED one item (owner 2026-12-21).

    The standing row is removed, so every reader of `candidate_consents` (the
    profile gate, the BGV record, the Executive Profile) sees the consent no
    longer stands. The act is appended with `decision = rejected` and the
    wording in force, the same record an acceptance leaves.
    """
    if key not in ITEMS_BY_KEY:
        raise ValueError(f"unknown consent item key: {key!r}")
    item = ITEMS_BY_KEY[key]
    await session.execute(
        text(
            "DELETE FROM candidate_consents "
            "WHERE candidate_id = :cid AND item_key = :key"
        ),
        {"cid": str(candidate_id), "key": key},
    )
    await session.execute(
        text(
            "INSERT INTO candidate_consent_events "
            "(id, candidate_id, item_key, stage, source, item_version, "
            "consent_text, text_sha256, recorded_at, decision) "
            "VALUES (:id, :cid, :key, :stage, :source, :version, "
            ":body, :digest, :now, :decision)"
        ),
        {
            "id": str(uuid.uuid4()),
            "cid": str(candidate_id),
            "key": key,
            "stage": item.stage,
            "source": source,
            "version": item.version,
            "body": item.text,
            "digest": text_digest(item),
            "now": datetime.now(timezone.utc),
            "decision": DECISION_REJECTED,
        },
    )


async def history_for(
    session: AsyncSession, candidate_id: uuid.UUID
) -> list[dict[str, Any]]:
    """Every consent act this candidate has performed, newest first.

    The verbatim wording travels with each act. A candidate asking what they
    agreed to in March must be answered with March's sentence, and this is the
    only place that sentence still exists once the catalogue has moved on.
    """
    rows = (
        await session.execute(
            text(
                "SELECT item_key, stage, source, item_version, consent_text, "
                "text_sha256, recorded_at, decision FROM candidate_consent_events "
                "WHERE candidate_id = :cid ORDER BY recorded_at DESC, id"
            ),
            {"cid": str(candidate_id)},
        )
    ).all()
    return [
        {
            "key": row[0],
            "stage": row[1],
            "source": row[2],
            "version": row[3],
            "text": row[4],
            "text_sha256": row[5],
            "recorded_at": row[6],
            "decision": row[7],
        }
        for row in rows
    ]


async def stands(
    session: AsyncSession, candidate_id: uuid.UUID, key: str
) -> bool:
    """Whether the candidate's consent to `key` stands right now. A rejected
    consent has no standing row (`reject_item`), so it reads False here, which
    is what every reader acting on that purpose asks."""
    if key not in ITEMS_BY_KEY:
        raise ValueError(f"unknown consent item key: {key!r}")
    return (
        await session.execute(
            text(
                "SELECT 1 FROM candidate_consents "
                "WHERE candidate_id = :cid AND item_key = :key"
            ),
            {"cid": str(candidate_id), "key": key},
        )
    ).first() is not None


async def accepted_at(
    session: AsyncSession, candidate_id: uuid.UUID, key: str, at: datetime, *, version: int,
) -> bool:
    """Whether an acceptance of `key` in the words of `version` was recorded
    at exactly `at`, and the consent still stands. How a per-assessment act is told apart from the same
    item ticked for another job: `record_items(now=...)` stamps it with that
    assessment's consent moment."""
    if not await stands(session, candidate_id, key):
        return False
    return (
        await session.execute(
            text(
                "SELECT 1 FROM candidate_consent_events "
                "WHERE candidate_id = :cid AND item_key = :key "
                "AND decision = :accepted AND recorded_at = :at AND item_version = :version"
            ),
            {"cid": str(candidate_id), "key": key, "accepted": DECISION_ACCEPTED, "at": at,
             "version": version},
        )
    ).first() is not None


#: The consent that lets hiring teams see the candidate's photos, videos and
#: verification records, and the one that lets the platform contact previous
#: employers' HR teams. Named once for their readers.
MEDIA_AND_RECORDS_KEY = "media_and_records_access"
HR_CONTACT_KEY = "hr_contact_dpdp"
PROFILE_RETENTION_KEY = "profile_retention"
ASSESSMENT_AUDIO_KEY = "assessment_audio"


async def stage_a_missing(
    session: AsyncSession, candidate_id: uuid.UUID
) -> list[str]:
    """The REQUIRED Stage A keys this candidate has not consented to, asked of
    the TABLE rather than of any stamp on the candidate row.

    Empty means registration consent stands. This is what the profile gate
    reads, so a candidate who already consented through the outreach form or
    an application is never asked a second time, and an OPTIONAL registration
    item they declined never holds their profile open.
    """
    held = {
        row[0]
        for row in (
            await session.execute(
                text(
                    "SELECT item_key FROM candidate_consents "
                    "WHERE candidate_id = :cid AND item_key = ANY(:keys)"
                ),
                {"cid": str(candidate_id), "keys": list(STAGE_A_REQUIRED_KEYS)},
            )
        ).all()
    }
    return [key for key in STAGE_A_REQUIRED_KEYS if key not in held]
