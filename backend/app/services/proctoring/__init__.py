"""Conversation notes: the candidate's browser reports, the server notes, the
report states facts (docs/spec/conversation-notes.md; owner, 2026-12-28).

Package map, in pipeline order:

    config.py      every threshold, read once from Settings; the client subset
    catalog.py     the noted facts and who may send each
    gate.py        may this conversation proceed (a consented session)
    state.py       the shared state on `core/kv.py`: the merge window, the
                   once-per-session markers, the page that last heartbeated
    ingestion.py   batch ingestion, the heartbeat, a second device
    behaviour.py   whether a whole answer appeared at once
    phrasing.py    the sentences the employer and the candidate read
    report.py      the notes and the V-HINT Analysis join

A note never warns the candidate, never ends the conversation and never
changes a grade.

Nothing in this package is imported by any scorer, by the Tatva matrix, by
Miti, by the dashboard or by any ranking query (principle P3), and
`tests/test_proctoring_scoring_isolation.py` asserts the import graph says so.
"""
