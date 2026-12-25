"""Gap reports: where grades and "not assessed" fall unevenly (Humalligence T4).

    python -m app.scripts.gap_report [--json]

The grade-word and not-assessed distribution of interview answers split by
typed against spoken (`answer_json.input`), answer length band (word count,
computed in SQL so no answer text leaves the database) and recogniser
confidence band; and Yukti's scored against not-assessed split by full against
truncated resume (`yukti_provenance_json.resume_truncated`).

The recogniser's confidence is not stored today; that split reads
"not recorded" for every answer until a writer stores
`answer_json.recogniser_confidence`. Read only, through `platform_read`.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from sqlalchemy import text

NOT_ASSESSED = "Not assessed"
NOT_RECORDED = "not recorded"

ANSWER_SQL = """
SELECT a.ai_evaluation_json->>'grade_word' AS grade_word,
       coalesce(a.answer_json->>'input', 'unknown') AS input,
       coalesce(array_length(regexp_split_to_array(trim(
           coalesce(a.answer_json->>'main', '') || ' ' || coalesce(a.answer_json->>'extra', '')), '\\s+'), 1), 0)
           AS words,
       CASE WHEN jsonb_typeof(a.answer_json->'recogniser_confidence') = 'number'
            THEN (a.answer_json->>'recogniser_confidence')::float END AS confidence
FROM assessment_answers a
WHERE a.question_type = 'interview' AND a.ai_evaluation_json IS NOT NULL
"""

RESUME_SQL = """
SELECT yukti_status AS status,
       coalesce((yukti_provenance_json->>'resume_truncated')::boolean, false) AS truncated
FROM job_candidate_links
WHERE yukti_status IN ('scored', 'not_assessed')
"""


def length_band(words: int) -> str:
    return "short" if words < 40 else "medium" if words < 120 else "long"


def confidence_band(value: float | None) -> str:
    if value is None:
        return NOT_RECORDED
    return "high" if value >= 0.9 else "medium" if value >= 0.7 else "low"


def modality(value: str) -> str:
    return {"voice": "spoken", "typed": "typed", "mixed": "mixed"}.get(value, "unknown")


ANSWER_SPLITS: dict[str, Callable[[Mapping[str, Any]], str]] = {
    "modality": lambda r: modality(str(r["input"])),
    "length_band": lambda r: length_band(int(r["words"] or 0)),
    "recogniser_confidence": lambda r: confidence_band(r.get("confidence")),
}


def _distribution(words: list[str]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for word in words:
        counts[word] = counts.get(word, 0) + 1
    return {"n": len(words), "words": dict(sorted(counts.items())),
            "not_assessed_rate": round(counts.get(NOT_ASSESSED, 0) / len(words), 4)}


def answer_gaps(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for split, key in ANSWER_SPLITS.items():
        groups: dict[str, list[str]] = {}
        for row in rows:
            groups.setdefault(key(row), []).append(row.get("grade_word") or NOT_ASSESSED)
        out[split] = {value: _distribution(words) for value, words in sorted(groups.items())}
    return out


def resume_gaps(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[str]] = {}
    for row in rows:
        groups.setdefault("truncated" if row["truncated"] else "full", []).append(str(row["status"]))
    return {
        value: {"n": len(s), "not_assessed_rate": round(s.count("not_assessed") / len(s), 4)}
        for value, s in sorted(groups.items())
    }


async def load(session: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    answers = [dict(r._mapping) for r in (await session.execute(text(ANSWER_SQL))).all()]
    resumes = [dict(r._mapping) for r in (await session.execute(text(RESUME_SQL))).all()]
    return answers, resumes


async def _main(args: argparse.Namespace) -> int:
    from app.scripts.platform_read import platform_read

    async with platform_read("gap_report", "grade distributions by modality, length, confidence and resume cut") as session:
        answers, resumes = await load(session)
    report = {"answers": answer_gaps(answers), "resumes": resume_gaps(resumes)}
    print(json.dumps(report, indent=None if args.json else 1, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", action="store_true", help="one line")
    return asyncio.run(_main(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
