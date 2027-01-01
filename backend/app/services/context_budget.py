"""Prompt size: an estimate before the call, and one honest retry after a 400.

NOTHING IS EVER CUT MID SENTENCE
---------------------------------
Cutting the assembled string hands a model half a sentence, and a model handed
half a sentence completes it from its own priors, into text a grade is written
from. `compress_messages` removes WHOLE units: a whole message, a whole
sentence. When no whole unit can be removed it says so and the router stops.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

__all__ = [
    "OMISSION_MARKER",
    "Compression",
    "estimate_tokens",
    "sentences",
    "compress_messages",
]


#: Four serialized characters per token: the same conservative estimate
#: `agent_loop._estimated_tokens` already uses.
CHARS_PER_TOKEN = 4

#: What a compression pass aims to leave behind. Halving rather than trimming to
#: exactly the budget: a retry that comes back one sentence under the limit will
#: overflow again on the next token the model adds, and the whole point of the
#: retry is that it should not need a third.
COMPRESSION_KEEP_RATIO = 0.5

#: The sentence spliced in where units were removed. It is IN the prompt, and
#: that is the point: a model told that material was omitted behaves differently
#: from a model handed a gap it cannot see. No em dash, because this string can
#: reach a generated artifact.
#:
#: The full stop is OUTSIDE the bracket deliberately. `sentences` splits on a
#: terminator followed by whitespace, so a marker ending in `.]` would fuse with
#: whatever followed it and stop being a whole unit of its own, which would make
#: the marker the one thing in a compressed prompt that is not a whole sentence.
OMISSION_MARKER = (
    "[Some earlier context was omitted here to fit the model context window]."
)


@dataclass(frozen=True)
class Compression:
    """The result of compressing a message list for a retry.

    `compressed` False means nothing could be removed without cutting inside a
    sentence, which is the case where the router must NOT retry: an identical
    request reproduces the same overflow, and a shortened one would be a
    fabrication.
    """

    messages: list[dict[str, Any]]
    compressed: bool
    note: str


def estimate_tokens(text: str) -> int:
    """A conservative, vendor-independent token estimate.

    Deliberately not a tokenizer. A tokenizer would be exact for one vendor's
    encoding and would add a dependency to the one module that has to keep
    working when the vendor is unreachable; the ceilings here are budgets rather
    than hard API limits, so an estimate that never UNDER-counts by much is what
    they need.
    """
    if not text:
        return 0
    return max(1, -(-len(text) // CHARS_PER_TOKEN))


# ── Whole units ──────────────────────────────────────────────────────────────

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def sentences(text: str) -> list[str]:
    """Split into whole sentences, the smallest unit anything here may drop.

    A newline is a boundary too: several callers build a block as one bullet per
    line with no terminal punctuation, and treating that as a single unbreakable
    sentence would make every such block either fit whole or be refused whole.
    """
    parts: list[str] = []
    for line in str(text or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts.extend(
            piece.strip()
            for piece in _SENTENCE_BOUNDARY.split(stripped)
            if piece.strip()
        )
    return parts


# ── Compression for a context-overflow retry ─────────────────────────────────


def compress_messages(messages: Sequence[Mapping[str, Any]]) -> Compression:
    """Halve a message list by removing WHOLE units, for one overflow retry.

    Called by `llm_router` when the vendor answered `context_length_exceeded`,
    which is the one failure class whose recovery is to send LESS.

    Two granularities, one rule. Every system message survives verbatim, because
    the system prompt is the policy slot and dropping part of it would remove a
    rule rather than a fact. Then:

      * more than one conversation turn: drop WHOLE turns from the oldest end,
        which is where a transcript's least decision-relevant material sits;
      * exactly one turn: drop WHOLE SENTENCES from its MIDDLE, keeping the head
        and the tail. The instruction is at the head and the question is at the
        tail of every single-turn prompt this codebase builds, so trimming from
        either end would remove the part that says what to do.

    `compressed` is False when nothing whole can be removed. The router must
    then stop rather than retry: an identical request reproduces the same 400,
    and a request shortened past a sentence boundary is a fabrication.
    """
    system = [dict(m) for m in messages if m.get("role") == "system"]
    turns = [dict(m) for m in messages if m.get("role") != "system"]

    if len(turns) > 1:
        target = max(1, int(len(turns) * COMPRESSION_KEEP_RATIO))
        dropped = len(turns) - target
        if dropped <= 0:
            return Compression(
                messages=[dict(m) for m in messages],
                compressed=False,
                note="nothing could be dropped without cutting inside a turn",
            )
        kept = turns[-target:]
        marker = {"role": "user", "content": OMISSION_MARKER}
        return Compression(
            messages=system + [marker] + kept,
            compressed=True,
            note=(
                f"dropped the {dropped} oldest of {len(turns)} conversation "
                f"turns whole"
            ),
        )

    if len(turns) == 1:
        units = sentences(str(turns[0].get("content") or ""))
        if len(units) < 3:
            return Compression(
                messages=[dict(m) for m in messages],
                compressed=False,
                note=(
                    f"the only turn holds {len(units)} whole sentences, and "
                    f"removing one would leave nothing between the instruction "
                    f"and the question"
                ),
            )
        target = max(2, int(len(units) * COMPRESSION_KEEP_RATIO))
        head = max(1, target // 2)
        tail = target - head
        kept = units[:head] + [OMISSION_MARKER] + units[len(units) - tail :]
        return Compression(
            messages=system + [{"role": "user", "content": " ".join(kept)}],
            compressed=True,
            note=(
                f"kept the first {head} and last {tail} of {len(units)} whole "
                f"sentences and marked the omission"
            ),
        )

    return Compression(
        messages=[dict(m) for m in messages],
        compressed=False,
        note="there is no conversation turn to compress",
    )
