"""Demo bookings from Cal.com webhook events: one row per booking.

Cal.com promises no order, retry or replay behaviour, and a moved booking
arrives under a NEW uid that names the old one. So two rules decide:

* the uid chain first: an event for a uid the row has moved past never changes
  its state, whatever its clock says;
* then the envelope time: for the current uid, only a newer event applies.

An event that loses may still fill an answer the row does not have.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.demo_booking import (
    BOOKING_BOOKED,
    BOOKING_CANCELLED,
    BOOKING_ENDED,
    BOOKING_RESCHEDULED,
    DemoBooking,
)
from app.services import locks

logger = logging.getLogger(__name__)

MEETING_ENDED = "MEETING_ENDED"
#: Event -> the status it sets. MEETING_ENDED follows its own rule.
STATUS_FOR_EVENT = {
    "BOOKING_CREATED": BOOKING_BOOKED,
    "BOOKING_RESCHEDULED": BOOKING_RESCHEDULED,
    "BOOKING_CANCELLED": BOOKING_CANCELLED,
}
#: Column -> the identifier of its question in the Cal.com event type. Case
#: sensitive. Every other response is ignored.
ANSWER_SLUGS = {"company": "Company-Name", "consent": "Consent"}
#: The demo form's optional message is the last line(s) of the hidden notes
#: field, under this label (`demo-embed.tsx`). The rest of the notes is not kept.
NOTES_SLUG = "notes"
MESSAGE_MARKER = "\nMessage: "
MESSAGE_LIMIT = 500
#: Every column an event may fill when the row has none.
ANSWER_COLUMNS = (*ANSWER_SLUGS, "message")

_YES = {"true", "yes", "on", "1"}
_NO = {"false", "no", "off", "0"}


@dataclass(frozen=True)
class BookingEvent:
    """One event. The dictionaries hold only what the payload carried."""

    status: str
    uid: str
    old_uid: str | None
    at: datetime
    contact: dict[str, Any]
    answers: dict[str, Any]
    times: dict[str, datetime]
    meeting_url: str | None


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _text(value: object, limit: int) -> str | None:
    """Bounded text Postgres accepts (no NUL, no lone surrogate), or None."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    clean = str(value).replace("\x00", "").encode("utf-8", "ignore").decode().strip()
    return clean[:limit] or None


def _flag(value: object) -> bool | None:
    word = str(value).strip().lower()
    return True if word in _YES else False if word in _NO else None


def _time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _https(value: object) -> str | None:
    link = _text(value, 2001)
    if link is None or len(link) > 2000:
        return None
    try:
        parts = urlsplit(link)
    except ValueError:
        return None
    return link if parts.scheme == "https" and parts.hostname else None


def _present(**values: Any) -> dict[str, Any]:
    return {key: value for key, value in values.items() if value is not None}


def _message(notes: object) -> str | None:
    """The visitor's message out of the notes, bounded. Cut, and recorded, never refused."""
    if not isinstance(notes, str):
        return None
    message = _text(notes.replace("\r\n", "\n").partition(MESSAGE_MARKER)[2], len(notes))
    if message and len(message) > MESSAGE_LIMIT:
        logger.warning("cal_events.message_cut limit=%d", MESSAGE_LIMIT)
        return message[:MESSAGE_LIMIT]
    return message


def _answer(responses: dict[str, Any], slug: str) -> object:
    """Either {"label": ..., "value": ...} or the value itself."""
    answer = responses.get(slug)
    return answer.get("value") if isinstance(answer, dict) else answer


def parse(name: str, body: dict) -> BookingEvent | None:
    """The event, or None when it lacks a uid or its envelope time."""
    booking = _dict(body.get("payload"))
    uid, at = _text(booking.get("uid"), 255), _time(body.get("createdAt"))
    if uid is None or at is None:
        return None

    responses = _dict(booking.get("responses"))
    answers: dict[str, Any] = {}
    for column, slug in ANSWER_SLUGS.items():
        value = _answer(responses, slug)
        answers[column] = _flag(value) if column == "consent" else _text(value, 255)
    answers["message"] = _message(_answer(responses, NOTES_SLUG))

    attendees = booking.get("attendees")
    attendee = _dict(attendees[0]) if isinstance(attendees, list) and attendees else {}
    status = STATUS_FOR_EVENT[name]
    return BookingEvent(
        status=status,
        uid=uid,
        old_uid=(
            _text(booking.get("rescheduleUid"), 255) if status == BOOKING_RESCHEDULED else None
        ),
        at=at,
        contact=_present(
            name=_text(attendee.get("name"), 255), email=_text(attendee.get("email"), 320)
        ),
        answers=_present(**answers),
        times=_present(
            start_time=_time(booking.get("startTime")), end_time=_time(booking.get("endTime"))
        ),
        meeting_url=_https(_dict(booking.get("metadata")).get("videoCallUrl"))
        or _https(booking.get("location")),
    )


def _supersede(row: DemoBooking, *uids: str) -> None:
    known = {row.booking_uid, *row.superseded_uids}
    row.superseded_uids = [*row.superseded_uids, *(uid for uid in uids if uid not in known)]


def _fill(row: DemoBooking, answers: dict[str, Any]) -> None:
    for column, value in answers.items():
        if getattr(row, column) is None:
            setattr(row, column, value)


def _overwrite(row: DemoBooking, event: BookingEvent) -> None:
    for column, value in {**event.contact, **event.answers, **event.times}.items():
        setattr(row, column, value)
    row.meeting_url = event.meeting_url or row.meeting_url
    row.status, row.last_event_at = event.status, event.at
    row.outcome_by = row.outcome_at = None


async def _rows_for(session: AsyncSession, uids: list[str]) -> list[DemoBooking]:
    # shortcut: one lock for all bookings, split it if demos ever arrive in bulk.
    await locks.advisory_xact_lock(session, locks.DEMO_BOOKINGS, "all")
    return list(
        (
            await session.execute(
                select(DemoBooking)
                .where(
                    or_(
                        DemoBooking.booking_uid.in_(uids),
                        DemoBooking.superseded_uids.overlap(uids),
                    )
                )
                .with_for_update()
            )
        ).scalars()
    )


async def meeting_ended(session: AsyncSession, body: dict) -> str:
    """Flat payload. Moves a live booking to ended and touches nothing else."""
    uid = _text((_dict(body.get("payload")) or body).get("uid"), 255)
    if uid is None:
        return "incomplete"
    for row in await _rows_for(session, [uid]):
        if row.booking_uid == uid and row.status in (BOOKING_BOOKED, BOOKING_RESCHEDULED):
            row.status = BOOKING_ENDED
            return "stored"
    return "unmatched"


async def apply(session: AsyncSession, event: BookingEvent) -> str:
    """Record one booking event. Returns the outcome word for the log."""
    rows = await _rows_for(session, [uid for uid in (event.uid, event.old_uid) if uid])

    def holding(uid: str | None) -> DemoBooking | None:
        return next((r for r in rows if uid in (r.booking_uid, *r.superseded_uids)), None)

    row, prior = holding(event.uid), holding(event.old_uid)

    if row is None:
        if len(event.times) < 2 or (prior is None and len(event.contact) < 2):
            return "incomplete"
        if prior is None:
            session.add(
                DemoBooking(
                    booking_uid=event.uid,
                    superseded_uids=[event.old_uid] if event.old_uid else [],
                    status=event.status,
                    last_event_at=event.at,
                    meeting_url=event.meeting_url,
                    **event.contact,
                    **event.answers,
                    **event.times,
                )
            )
            return "stored"
        if prior.booking_uid != event.old_uid and event.at <= prior.last_event_at:
            # An older move off a uid this booking already left another way.
            _supersede(prior, event.uid)
            _fill(prior, event.answers)
            return "stale"
        moved_from, prior.booking_uid = prior.booking_uid, event.uid
        _supersede(prior, moved_from)
        prior.meeting_url = None  # the old meeting's link
        _overwrite(prior, event)
        return "stored"

    if event.old_uid:
        _supersede(row, event.old_uid)
    if prior is not None and prior is not row:
        # The missing link between two rows: `row` is the later part of the chain.
        _supersede(row, prior.booking_uid, *prior.superseded_uids)
        _fill(row, {column: getattr(prior, column) for column in ANSWER_COLUMNS})
        await session.delete(prior)

    if row.booking_uid != event.uid or event.at <= row.last_event_at:
        _fill(row, event.answers)
        return "stale"
    _overwrite(row, event)
    return "stored"
