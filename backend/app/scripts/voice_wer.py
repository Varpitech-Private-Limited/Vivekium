"""Word error rate of the recogniser on consented voice samples (Humalligence I3).

    python -m app.scripts.voice_wer --manifest samples.json

The manifest lists samples, each with the person's consent recorded:

    {"samples": [{"id": "s1", "consent": true, "consent_ref": "<where it is recorded>",
                  "reference": "<what was said, typed by a person>",
                  "hypothesis": "<what the recogniser wrote>"}]}

A sample without `consent: true` and a `consent_ref` REFUSES THE WHOLE RUN,
naming the ids: a measurement is never a reason to read a recording nobody
agreed to. The output carries ids and numbers only, never transcript text.

WER = (substitutions + deletions + insertions) / reference words, by word-level
Levenshtein distance after case folding and removing punctuation. The pooled
figure sums edits and reference words over all samples.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

_PUNCT = re.compile(r"[^\w\s']")


class ConsentRefused(ValueError):
    """A sample in the manifest has no recorded consent."""


def words(text: str) -> list[str]:
    return _PUNCT.sub(" ", text.casefold()).split()


def edit_distance(reference: Sequence[str], hypothesis: Sequence[str]) -> int:
    """Word-level Levenshtein: the fewest substitutions, deletions and insertions."""
    previous = list(range(len(hypothesis) + 1))
    for i, ref in enumerate(reference, start=1):
        current = [i]
        for j, hyp in enumerate(hypothesis, start=1):
            current.append(min(
                previous[j] + 1,                  # deletion
                current[j - 1] + 1,               # insertion
                previous[j - 1] + (ref != hyp),   # substitution or match
            ))
        previous = current
    return previous[-1]


def wer(reference: str, hypothesis: str) -> float:
    ref = words(reference)
    if not ref:
        raise ValueError("a reference with no words has no word error rate")
    return edit_distance(ref, words(hypothesis)) / len(ref)


def check_consent(samples: Sequence[Mapping[str, Any]]) -> None:
    missing = [str(s.get("id")) for s in samples if s.get("consent") is not True or not str(s.get("consent_ref") or "").strip()]
    if missing:
        raise ConsentRefused(f"no recorded consent for sample(s): {', '.join(missing)}; nothing was measured")


def report(manifest: Mapping[str, Any]) -> dict[str, Any]:
    samples = list(manifest.get("samples") or [])
    if not samples:
        raise ValueError("the manifest lists no samples")
    check_consent(samples)
    per: dict[str, float] = {}
    edits = total = 0
    for sample in samples:
        ref, hyp = words(str(sample["reference"])), words(str(sample["hypothesis"]))
        if not ref:
            raise ValueError(f"sample {sample['id']} has an empty reference")
        distance = edit_distance(ref, hyp)
        per[str(sample["id"])] = round(distance / len(ref), 4)
        edits += distance
        total += len(ref)
    return {"samples": len(samples), "pooled_wer": round(edits / total, 4), "per_sample": per}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(report(json.loads(args.manifest.read_text(encoding="utf-8"))), indent=1))
    except (ConsentRefused, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
