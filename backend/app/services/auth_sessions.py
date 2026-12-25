"""Server-side browser sessions on the short-lived store (`core/kv.py`).

The item's expiry is the 30-minute idle deadline. JWT expiry limits a stolen
access token; the session record independently controls whether either cookie
can still authenticate. The store is required here: an unavailable session
store must never turn revocation into a fail-open check, so `KvUnavailable`
answers 503.

ONE ITEM PER SESSION, IN ITS OWNER'S PARTITION
----------------------------------------------
`pk` is `auth:session:<user id>` and `sk` the session id, so the owner check is
the key itself (another user's session is simply absent) and `revoke_all` is
one partition sweep. The value is JSON: the current refresh `jti`, the
`previous_jti` a racing tab may still present until `previous_until`, the
winner's token SEALED for that tab, and `idle_until`, the deadline the item's
expiry was set to.

NO REFRESH TOKEN IS STORED READABLE
-----------------------------------
A racing tab must be handed the token the winning tab was given, so the
record carries it, but sealed (Fernet) under a key derived from the PREVIOUS
token, which only a tab holding that token can present. Reading the store
gives nothing that refreshes a session. A record written before tokens were
sealed loses its readable token at its next rotation. `idle_until` is kept
in the value because a write that is NOT activity must leave the deadline
where it was, and the store sets an expiry only as "seconds from now".

ROTATION IS ONE COMPARE-AND-SET
-------------------------------
`rotate` reads the record, decides, and writes the new record only if the
stored value is still the one it read (`kv.compare_and_set`). Two tabs racing
with one refresh token: exactly one write wins; the loser re-reads, finds its
jti as `previous_jti` inside the grace window and is handed the winner's
token. A jti that is neither current nor graced (a replayed refresh token) is
refused, exactly as the Redis script refused it. A lost compare-and-set is
retried a bounded number of times and then answered 503, never guessed.

THE IDLE DEADLINE MOVES ONLY FOR A PERSON, NEVER FOR A TIMER
------------------------------------------------------------
Until the Vivekium release every authenticated request pushed the deadline
out, and so did every refresh. A tab left open on a page that polls (a job's
matching progress, the messages list, a timer) therefore kept its session
alive for ever, and "thirty minutes idle" meant "thirty minutes with the tab
closed". Worse, the poll's 401 after the fifteen-minute access expiry was
answered by a refresh that ALSO renewed, so even the access-token bound did not
bound it.

Now the caller says whether the request is activity. `validate(touch=True)` and
`rotate(touch=True)` renew; `touch=False` leaves the deadline where it was. The
request dependency decides from the `X-User-Activity` header, which the browser
sends only within a few seconds of a real pointer, key or touch event
(`frontend/lib/user-activity.ts`). The flag is REQUIRED on both functions, with
no default, so a new caller has to decide rather than inherit either answer.
`create` always sets the deadline: signing in is activity.
"""
import base64
import hashlib
import json
import secrets
import time
import uuid
from typing import Any, Callable

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.core import kv

IDLE_SECONDS = 30 * 60
ROTATION_GRACE_SECONDS = 15  # concurrent tabs may present the prior cookie

#: Bound on re-reads after a lost compare-and-set. Each loss means another
#: request for the SAME session wrote in between, so a handful is plenty.
_CAS_ATTEMPTS = 8

_Decide = Callable[[dict[str, Any], int], tuple[Any, "dict[str, Any] | None"]]


def _unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail="Session store unavailable")


def _pk(user_id: uuid.UUID | str) -> str:
    return f"auth:session:{user_id}"


def new_id() -> str:
    return secrets.token_urlsafe(24)


def _fernet(previous_token: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(previous_token.encode()).digest()))


def _seal(previous_token: str, token: str) -> str:
    return _fernet(previous_token).encrypt(token.encode()).decode()


def _unseal(previous_token: str, sealed: str) -> str | None:
    try:
        return _fernet(previous_token).decrypt(sealed.encode()).decode()
    except InvalidToken:
        return None


async def create(
    sid: str, user_id: uuid.UUID | str, refresh_jti: str,
    *, proof: dict | None = None,
) -> None:
    """Write a new session. `proof` is the Firebase identity that opened it
    (`login_context.proof_of`), or None when no Firebase identity did (a demo
    seat); the workspace switcher reads it through `proof`."""
    record = {
        "jti": refresh_jti, "sealed": "",
        "previous_jti": "", "previous_until": 0,
        "idle_until": int(time.time()) + IDLE_SECONDS,
        "proof": proof,
    }
    try:
        await kv.set(_pk(user_id), json.dumps(record), IDLE_SECONDS, sk=sid)
    except kv.KvUnavailable as exc:
        raise _unavailable() from exc


async def _update(sid: str, user_id: uuid.UUID | str, decide: _Decide) -> Any:
    """Read the record, let `decide` answer, and write its new record atomically.

    `decide(record, now)` returns `(answer, new_record)`; a `new_record` of None,
    or one equal to the record read, writes nothing. A missing session answers None. The write is a
    compare-and-set against the exact value read, so a concurrent writer makes
    this call re-read and decide again rather than overwrite.
    """
    pk = _pk(user_id)
    try:
        for _ in range(_CAS_ATTEMPTS):
            raw = await kv.get(pk, sk=sid)
            if raw is None:
                return None
            now = int(time.time())
            record = json.loads(raw)
            answer, new_record = decide(record, now)
            if new_record is None or new_record == record:
                return answer  # nothing to write, e.g. a second touch in one second
            ttl = int(new_record["idle_until"]) - now
            if ttl <= 0:
                return None  # the deadline passed between the read and now
            if await kv.compare_and_set(pk, raw, json.dumps(new_record), ttl, sk=sid):
                return answer
    except kv.KvUnavailable as exc:
        raise _unavailable() from exc
    raise _unavailable()


def _renewed(record: dict[str, Any], now: int) -> dict[str, Any]:
    return {**record, "idle_until": now + IDLE_SECONDS}


async def validate(sid: str, user_id: uuid.UUID | str, *, touch: bool) -> bool:
    """True while the session exists and belongs to `user_id`.

    `touch=True` (a request carrying real user activity) also pushes the idle
    deadline out by `IDLE_SECONDS`; `touch=False` is a pure read.
    """
    def decide(record: dict[str, Any], now: int) -> tuple[bool, dict[str, Any] | None]:
        return True, (_renewed(record, now) if touch else None)

    return bool(await _update(sid, user_id, decide))


async def rotate(
    sid: str, user_id: uuid.UUID | str, old_jti: str,
    new_jti: str, new_token: str, *, old_token: str, touch: bool,
) -> str | None:
    """Atomically rotate, returning the winner's token to racing tabs.

    `old_token` is the refresh token presented (its jti is `old_jti`); the
    winner's token is sealed under it, and a racing tab unseals it with the
    same token. None when the session is gone or `old_jti` is neither the
    current jti nor the previous one inside the grace window: a replayed
    refresh token.

    A refresh is usually a poll's 401 being repaired, not a person doing
    anything, so it renews the idle deadline only when `touch` says the
    refresh was triggered by real activity.
    """
    def decide(record: dict[str, Any], now: int) -> tuple[str | None, dict[str, Any] | None]:
        if record["jti"] == old_jti:
            rotated = {
                key: value for key, value in record.items() if key != "token"
            }  # a record from before sealing loses its readable token here
            rotated.update({
                "previous_jti": old_jti,
                "previous_until": now + ROTATION_GRACE_SECONDS,
                "jti": new_jti, "sealed": _seal(old_token, new_token),
            })
            return new_token, (_renewed(rotated, now) if touch else rotated)
        if record["previous_jti"] == old_jti and int(record["previous_until"]) >= now:
            winner = _unseal(old_token, record.get("sealed") or "")
            if winner is None:
                return None, None
            return winner, (_renewed(record, now) if touch else None)
        return None, None

    return await _update(sid, user_id, decide)


async def record(sid: str, user_id: uuid.UUID | str) -> dict[str, Any] | None:
    """The live session record, or None when the session has ended.

    Its `proof` is the identity the session was opened with; it is None for a
    session no Firebase identity opened, and absent from one written before
    proofs were recorded. Either may switch to no other account.
    """
    try:
        raw = await kv.get(_pk(user_id), sk=sid)
    except kv.KvUnavailable as exc:
        raise _unavailable() from exc
    return None if raw is None else json.loads(raw)


def _revoked_pk(user_id: uuid.UUID | str) -> str:
    return f"auth:revoked:{user_id}"


async def revoked_after(user_id: uuid.UUID | str) -> int | None:
    """When every session of this user was last revoked (epoch seconds), while
    that still matters: a workspace-chooser token issued at or before it is
    refused, because the sign-in that minted it has been revoked too."""
    try:
        raw = await kv.get(_revoked_pk(user_id))
    except kv.KvUnavailable as exc:
        raise _unavailable() from exc
    return None if raw is None else int(raw)


async def revoke(sid: str, user_id: uuid.UUID | str) -> None:
    try:
        await kv.delete(_pk(user_id), sk=sid)
    except kv.KvUnavailable as exc:
        raise _unavailable() from exc


#: How long a revocation mark is kept: longer than any context token lives
#: (`login_context.CONTEXT_TOKEN_TTL_MINUTES`, five minutes).
REVOKED_MARK_SECONDS = 10 * 60


async def revoke_all(user_id: uuid.UUID | str) -> None:
    """End every session of this user, and every workspace-chooser token that
    could still open one (`revoked_after`). The mark is written first, so a
    failure part way leaves nothing usable."""
    try:
        await kv.set(_revoked_pk(user_id), str(int(time.time())), REVOKED_MARK_SECONDS)
        await kv.delete_prefix(_pk(user_id), "")
    except kv.KvUnavailable as exc:
        raise _unavailable() from exc
