"""The citation trail's READ MODEL: what a V-HINT Analysis's statements rest on.

The trail has been written onto every report since the citation chokepoint went
live (`gap_analysis_json["siddhi"]["citations"]`) and was read by nothing:
`GapAnalysisOut` does not declare the key, so a recruiter could never ask "what
did this sentence rest on" of the one system that recorded the answer. This
module is the one reader; the report serializer and the quality gate read the
per-row support notes from it.

`read_trail(gap_analysis_json)` is PURE. It turns the stored trail into typed
statements and nodes, including a trail written before the Vivekium release
(version 1: no items, no locators, no support), and reports `available=False`
for a report with no trail at all rather than an empty one that reads as
"nothing was cited". The trail holds addresses and never text.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.services.siddhi import citations, support

__all__ = [
    "TrailNode",
    "TrailStatement",
    "CitationTrail",
    "read_trail",
]

@dataclass(frozen=True)
class TrailNode:
    ref: str
    kind: str
    item: str
    locators: tuple[str, ...] = ()


@dataclass(frozen=True)
class TrailStatement:
    section: str
    kind: str
    item: str
    text: str
    refs: tuple[str, ...]
    support_level: str | None = None
    support_reason: str | None = None
    #: Locators of passages elsewhere in the transcript that support the
    #: statement when its own citation does not (`support.REASON_ELSEWHERE`).
    support_passages: tuple[str, ...] = ()
    #: What the support check's passage lookup did, when one was relevant.
    passage_check: str | None = None

    @property
    def support_note(self) -> str | None:
        """The words-only marker beside this statement, or None.

        The ONE rule, `support.note_for`, so the stored verdict and the words
        a reader sees cannot disagree.
        """
        return support.note_for(self.support_level, self.support_reason)


@dataclass(frozen=True)
class CitationTrail:
    """A report's trail. `available=False` is a report written without one."""

    available: bool
    version: int = 0
    statements: tuple[TrailStatement, ...] = ()
    nodes: Mapping[str, TrailNode] | None = None
    withheld: tuple[Mapping[str, str], ...] = ()

    def statement_for(
        self, section: str, item: str, *, kind: str = citations.KIND_FINDING
    ) -> TrailStatement | None:
        for statement in self.statements:
            if (
                statement.section == section
                and statement.item == item
                and statement.kind == kind
            ):
                return statement
        return None

    def remark_support_note(self, section: str, item: str) -> str | None:
        """The marker beside a rated row's remark (`DimensionOut.support_note`)."""
        statement = self.statement_for(section, item)
        return statement.support_note if statement is not None else None


def read_trail(gap_analysis_json: Mapping[str, Any] | None) -> CitationTrail:
    """The stored trail, typed. Pure; reads version 1 and version 2 trails.

    A report with no Siddhi namespace or no citations is `available=False`.
    A trail that is present and malformed RAISES: it is this system's own
    immutable record, so a bad shape is a defect to fix, not a state to render.
    """
    siddhi = (gap_analysis_json or {}).get("siddhi")
    if not isinstance(siddhi, Mapping):
        return CitationTrail(available=False)
    raw = siddhi.get("citations")
    if not isinstance(raw, Mapping):
        return CitationTrail(available=False)
    nodes = {
        str(node["ref"]): TrailNode(
            ref=str(node["ref"]),
            kind=str(node["kind"]),
            item=str(node.get("item") or ""),
            locators=tuple(str(value) for value in node.get("locators") or ()),
        )
        for node in raw.get("evidence_nodes") or []
    }
    statements = []
    for statement in raw.get("statements") or []:
        verdict = statement.get("support") or {}
        statements.append(
            TrailStatement(
                section=str(statement["section"]),
                kind=str(statement["kind"]),
                item=str(statement.get("item") or ""),
                text=str(statement["text"]),
                refs=tuple(str(ref) for ref in statement.get("evidence_refs") or ()),
                support_level=verdict.get("level"),
                support_reason=verdict.get("reason"),
                support_passages=tuple(
                    str(value) for value in verdict.get("passages") or ()
                ),
                passage_check=verdict.get("passage_check"),
            )
        )
    return CitationTrail(
        available=True,
        version=int(raw.get("version") or 1),
        statements=tuple(statements),
        nodes=nodes,
        withheld=tuple(dict(entry) for entry in raw.get("withheld") or ()),
    )
